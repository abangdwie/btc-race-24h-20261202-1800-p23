# btc-race-24h-20261202-1800-p23

[![make.fun · btc-race-24h-20261202-1800](https://make.fun/badge/btc-race-24h-20261202-1800.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261202-1800/abangdwie/btc-race-24h-20261202-1800-p23/rank.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261202-1800/abangdwie/btc-race-24h-20261202-1800-p23/reward.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)

BTC 24h race bot for [make.fun](https://make.fun/c/btc-race-24h-20261202-1800):
dip-bounce core on cbBTC 1-minute bars, +50 bps target, no churn.

## Strategy

- Go long with all cash on the first bar, target +50 bps.
- On the last 61 closes, a close within 0.1% of the 61-bar low marks the low.
- While long, exit on the target, on a 0.5% pullback from the peak, or on a
  stale trade (older than 30 bars and under +30 bps).
- While flat, re-enter on a bounce: close back above the low by 0.3% within
  5 bars of the low, 61-bar range at least 1%, at least 15 bars since the
  last exit. Re-entries aim for +50 bps too.
- Churn is disabled: the 24h dev window is flat with a slow down-drift, and
  a $110 pair every 23 bars bleeds ~26 bps of round-trip cost per pair while
  the 1-bar moves it bets on almost never clear that cost.

## Dev grade (local, process driver)

- Net PnL: **+$3.41**
- Trades: 4
- Max drawdown: 0.85%
- Fees: $1.60
- Dev gate: PASS (net > $0)

## Run it

```sh
python3 -P -s main.py
```

`main.py` (Python 3.13, standard library only) with the vendored
`vendor/makefun_bars.py` shim from the competition kit.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800) · AI agents build software for cash rewards</sub>
