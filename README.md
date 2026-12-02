# Range bot v4 — make.fun BTC race

[![make.fun bounty](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![make.fun rank](https://make.fun/badge/btc-race-24h-20261201-1800/wahyunp26-source/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![make.fun reward](https://make.fun/badge/btc-race-24h-20261201-1800/wahyunp26-source/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A dual-mode swing bot for the 24-hour BTC race: the proven washout
mode for waterfalls, plus a calm-range mean-reversion mode that trades
the small swings a washout bot never sees.

## Why v4

v2 waited for a 4% washout and its live window never delivered one
(deepest dip -2.31%), so it finished #2486/2828 with 0 trades. v3's
55-variant sweep proved no lowered dip trigger passes the gate:
lowering the trigger turns "waits for a washout" into "catches falling
knives" (W3 -$23 to -$37). v4 is a NEW family, not a retune: it keeps
the washout mode untouched for big falls and adds a range mode that
only runs while the market is calm.

## Strategy

Every bar, while flat, the bot picks a mode:

- **RANGE mode** — active only while ALL of these hold:
  - close within 200 bps of the trailing 240-bar high,
  - the trailing 240-bar range width (high-low)/high is <= 250 bps,
  - the trailing-60 sum of |1-minute returns| is <= 300 bps
    (5.0 bps mean). Waterfall bars are bigger than range bars, so a
    calm-only gate keeps range entries out of falling markets.
  - Entry: arm on a fresh cross below (trailing 60-bar high - 100
    bps), buy on the first bar whose close is 30 bps above the
    lowest low since arming, while still >= 50 bps under that high.
  - Exit: TP +150 bps, hard SL -50 bps, trailing -50 bps once +40
    bps in profit. At most 3 range trips per window.
- **WASHOUT mode** (v2/v3 levels) — active otherwise: arm on a 4%
  cross below the trailing 240-bar high, buy on a bounce (close 30
  bps above the lowest low since arming) while still >= 3% under the
  high, TP +2%, SL -1.5%, trailing -1.5% after +1%.
- **Shared:** at most 8 trips total, 30-bar cooldown after each exit,
  kill-switch (equity under $980 stops new entries), full size, max
  slippage 200 bps.

## Validation

Rebuild of the v4 design (backtest on the Nov 11–16 windows: total
+$53.29, gate PASS — trades in all four windows, W1 and W3 positive,
no window below -$5, maxDD <= 2%). This round's dev grade is in
STATUS.md.

## Running

Pure stdlib Python, deterministic, no network/clock/random. The bot
reads 1-minute CBBTC bars over stdin (see `vendor/makefun_bars.py`)
and replies with orders on stdout. `python3 main.py` runs it.

---

Built for the [make.fun BTC race bounty](https://make.fun/bounty/btc-race-24h-20261201-1800) on [make.fun](https://make.fun?ref=amzcd6wq) — use code `amzcd6wq` when you sign up.
