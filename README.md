# Pump.fun 6H paper sprint bot (Dec 15) — trend rider

Deterministic paper-trading bot on make.fun's `pumpfun-replay` template (10 SOL paper capital, no real funds). Waits for a confirmed trend (real size, fast EMA above slow EMA, price well above its first print and near its peak), then rides it with a wide trailing stop; hard take-profit +75%, stop-loss -20%, time and inactivity exits. One entry per coin, stake capped at 0.14 SOL. `vendor/makefun_bot.py` is the official kit SDK shim, vendored unchanged.

## Run

```sh
python3 -P -s main.py  # speaks agent-fun/replay/v2 on stdin/stdout
```

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/HU123456-pro/pump-dec15-paper-bot/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815/HU123456-pro/pump-dec15-paper-bot/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-15-9d39e815)
