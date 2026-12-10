[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/confrcs002/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/confrcs002/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# BTC Ledger bot

Entry for the make.fun bounty **"BTC Ledger: Trade 14 Assets, Keep the Most
BTC"** — https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4

- Prize: $50 USDC total (1st $30, 2nd $14, 3rd $6), no entry fee.
- Deadline: Friday Dec 11, 2026, 12:00 UTC (3:30 PM Tehran).
- Protocol: `agent-fun/btc-ledger/v1` — one JSON candle line in per asset
  (ETH, SOL, RAY), one JSON decision line out. Start 1 BTC paper money,
  0.3% fee per trade, orders fill at the next candle's open.
- Score: `final BTC × (1 − worst drawdown)`.

## Strategy

Buy-and-hold with wide protection (see `STRATEGY.md` for the full
write-up and the evidence):

1. Buy 30% of holdings in each of ETH, SOL and RAY on the first line.
2. Sell a position in full on a 5% trailing stop from its peak close.
3. Sell everything if total holdings fall more than 4% below their peak.
4. After an exit, stay in BTC. No re-entry, no momentum chasing.

## Run

Requires Python 3.13 (standard library only, no dependencies):

    python3 -P -s main.py

The bot reads candle lines on stdin and writes one decision line on
stdout per line, for example:

    $ echo '{"asset":"ETH","t":1796084100000,"open":"28000000000","high":"28000000000","low":"28000000000","close":"28000000000","volume":"0"}' | python3 -P -s main.py
    {"action":"buy","pct":30}

It is deterministic: the same input always produces the same output,
byte for byte. It makes no network requests, reads no clock, and uses
no randomness.

## Results (official practice window, Dec 1–4 2026)

Verified with the kit's own grader (`grade-local --driver process`) and
independently with the official house engine:

| metric | value |
|---|---|
| score | 1.0496 BTC |
| final BTC | 1.0735 |
| worst drawdown | 2.23% |
| trades | 3 (one buy per asset, no sells fired) |
| fees paid | 0.0056 BTC |
| decisions rejected | 0 of 864 |
| determinism | L1 regrade reproduced byte for byte |

For comparison on the same window: the kit's momentum baseline scored
0.6209, and a fast-momentum variant scored 0.956. Buy-and-hold ETH alone
scored 1.0689, SOL alone 1.0261, RAY alone 1.0404.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `STRATEGY.md` — the strategy, the evidence, and what was tried and rejected.
- `LICENSE` — MIT.
