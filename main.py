"""Trend-rider paper bot for the Dec 15 pump.fun 6h sprint.

The patient counterpart to a sniper: wait until a coin has real size, a
sustained uptrend (fast EMA above slow EMA, price well above its first print
and near its peak), then ride it with a wide trailing stop instead of a
fixed take-profit, so the rare multi-x runner is not clipped early. Bigger
stake, wider stop, longer hold; inactivity still forces an exit. One entry
per coin, deterministic, paper money only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

STAKE = 140_000_000           # 0.14 SOL max per coin (1% reserve cap usually binds)
MAX_ADDS = 1                  # one entry per coin (dev replay: pyramiding hurt)
MAX_TOTAL = 300_000_000       # 0.50 SOL max cost per coin
ADD_RATIO = 1.12              # only add while the trend position is winning
MIN_BUY = 11_000_000          # above the 0.01 SOL round-trip floor
MAX_AGE = 9000                # slots since creation (~1 h): trend needs time to form
MIN_REAL = 4_000_000_000      # real SOL reserve: only coins with real size
MIN_TRADES = 25
MIN_BUY_SHARE = 0.60
MIN_MOMENTUM = 1.45           # price vs first price
NEAR_PEAK = 0.95
TAKE_PROFIT = 1.75            # hard cap; the trailing stop usually fires first
STOP_LOSS = 0.80
TRAIL_ARM = 1.30
TRAIL_GIVEBACK = 0.82         # ride: give back up to 18% from the peak ratio
MAX_HOLD = 6000               # slots (~40 min)
MAX_IDLE = 1800
BUY_SLIP = 1500
SELL_SLIP = 2000
EMA_FAST = 0.25
EMA_SLOW = 0.05

track = {}        # mint -> dict(born, first, peak, buy_vol, sell_vol, trades, last_trade, ema_f, ema_s)
buy_count = {}
last_buy = {}
holding = {}      # mint -> dict(since, peak_ratio)
entries = 0
origin_slot = None


def mid(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def fresh(slot, p):
    return dict(born=slot, first=p, peak=p, buy_vol=0, sell_vol=0, trades=0,
                last_trade=slot, ema_f=p, ema_s=p)


def on_batch(state, batch):
    global entries, origin_slot
    slot = batch["slot"]
    if origin_slot is None:
        origin_slot = slot
    moved = []
    for e in batch["events"]:
        mint = e["mint"]
        curve = state.curves.get(mint)
        if e["event"] == "CreateEvent":
            track[mint] = fresh(slot, mid(curve))
        elif e["event"] == "TradeEvent":
            t = track.get(mint)
            if t is None:
                t = track[mint] = fresh(slot, mid(curve))
            vol = int(e["quote_amount"])
            t["buy_vol" if e["is_buy"] else "sell_vol"] += vol
            t["trades"] += 1
            t["last_trade"] = slot
            p = mid(curve)
            t["peak"] = max(t["peak"], p)
            t["ema_f"] += EMA_FAST * (p - t["ema_f"])
            t["ema_s"] += EMA_SLOW * (p - t["ema_s"])
            moved.append(mint)

    busy = {p.order["mint"] for p in state.pending.values()}
    orders = []

    # exits: wide ladder, sells before buys
    for mint, pos in list(state.positions.items()):
        h = holding.setdefault(mint, dict(since=slot, peak_ratio=1.0))
        curve = state.curves.get(mint)
        if mint in busy or curve is None or curve.complete:
            continue
        ratio = pos.token_amount * mid(curve) / pos.cost_lamports if pos.cost_lamports else 0.0
        h["peak_ratio"] = max(h["peak_ratio"], ratio)
        idle = slot - track.get(mint, {}).get("last_trade", slot)
        trend_broken = track.get(mint, {}).get("ema_f", 1) < track.get(mint, {}).get("ema_s", 0) \
            and ratio < 1.05
        if (ratio >= TAKE_PROFIT or ratio <= STOP_LOSS or trend_broken
                or (h["peak_ratio"] >= TRAIL_ARM and ratio <= h["peak_ratio"] * TRAIL_GIVEBACK)
                or slot - h["since"] >= MAX_HOLD or idle >= MAX_IDLE):
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": pos.token_amount,
                           "max_slippage_bps": SELL_SLIP})
            busy.add(mint)
    for mint in list(holding):
        if mint not in state.positions and mint not in busy:
            del holding[mint]

    # entries: confirmed trend only. Late in the window, if the 20-coin
    # guardrail is at risk, halve the size/momentum bars (never the buy floor).
    elapsed = slot - origin_slot
    relax = 0.5 if ((elapsed > 30000 and entries < 16)
                    or (elapsed > 15000 and entries < 8)) else 1.0
    room = state.hello["caps"]["max_open_positions"] - state.committed_position_count()
    free = state.free_cash_lamports()
    tx = state.tx_fee_lamports()
    ranked = []
    for mint in dict.fromkeys(moved):
        n = buy_count.get(mint, 0)
        if n >= MAX_ADDS or mint in busy:
            continue
        if n:
            pos = state.positions.get(mint)
            curve0 = state.curves.get(mint)
            if (pos is None or curve0 is None or pos.cost_lamports >= MAX_TOTAL
                    or slot - last_buy.get(mint, 0) < 100
                    or pos.token_amount * mid(curve0) / pos.cost_lamports < ADD_RATIO):
                continue
        t = track[mint]
        curve = state.curves.get(mint)
        if curve is None or curve.complete or not t["first"]:
            continue
        if slot - t["born"] > MAX_AGE or t["trades"] < MIN_TRADES * relax:
            continue
        if curve.real_quote_reserves < max(1_050_000_000, MIN_REAL * relax):
            continue
        total = t["buy_vol"] + t["sell_vol"]
        if not total or t["buy_vol"] / total < MIN_BUY_SHARE:
            continue
        p = mid(curve)
        momentum = p / t["first"]
        if momentum < 1 + (MIN_MOMENTUM - 1) * relax or p < t["peak"] * NEAR_PEAK:
            continue
        if t["ema_f"] <= t["ema_s"]:
            continue
        ranked.append((momentum, mint))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    for _, mint in ranked:
        if len(orders) >= state.hello["caps"]["max_orders_per_batch"]:
            break
        is_new = mint not in state.positions
        if is_new and room <= 0:
            continue
        spent = state.positions[mint].cost_lamports if not is_new else 0
        amount = min(state.max_buy_lamports(mint), STAKE, MAX_TOTAL - spent)
        if amount < MIN_BUY or free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint, "quote_lamports": amount,
                       "max_slippage_bps": BUY_SLIP})
        if buy_count.get(mint, 0) == 0:
            entries += 1
        buy_count[mint] = buy_count.get(mint, 0) + 1
        last_buy[mint] = slot
        if is_new:
            room -= 1
        free -= amount + tx
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
