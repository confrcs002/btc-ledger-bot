# Strategy — BTC Ledger bot

## The bounty in one paragraph

"BTC Ledger: Trade 14 Assets, Keep the Most BTC" is a paper-trading
competition on three Solana DEX pairs quoted against BTC (ETH, SOL, RAY —
the "14 assets" in the title is wrong; only these three are actually
traded). Each entry starts with 1 BTC of paper money and receives 288
15-minute candles (3 days). Every trade costs 0.3%, fills at the next
candle's open, and must be 20–100% of total holdings. The score is

    score = final BTC × (1 − worst drawdown)

so a 2% drawdown costs exactly as much as a 2% loss of final BTC. The
bot must be deterministic (two runs, byte-identical decisions) and answer
one decision per candle line, in order, with no network.

## What this bot does

Buy-and-hold with wide protection. That is the whole strategy:

1. **Core entry.** On the very first line for each asset, buy 30% of total
   holdings. ETH 30% + SOL 30% + RAY 30% = 90% invested, 10% BTC reserve.
   Equal weight across the three assets — no asset is favored, because
   there is no evidence in the practice data to favor one (their practice
   buy-and-hold scores were ETH 1.0689, RAY 1.0404, SOL 1.0261, all close).
2. **Trailing stop, 5%.** Each position is sold in full if its close falls
   5% below the highest close since entry. This is the per-asset crash
   protection.
3. **Portfolio brake, 4%.** If total holdings fall more than 4% below
   their peak, every position is liquidated as its line arrives. This is
   the market-wide crash protection; it fired in the synthetic crash and
   downtrend tests and capped the damage there.
4. **After an exit, stay in BTC.** No re-entry. See "what was tried and
   rejected" below.
5. **No new buys in the last 24 steps, nothing on the last step** — an
   order decided on the last step can never fill, and a late fill has no
   time to pay for its 0.3% fee.

The bot keeps an exact shadow ledger of its own balance and positions,
mirroring the house engine (including the 0.3% fee on both sides), so it
never orders more BTC than it actually has free.

## Why this shape — the evidence

The official practice window (Dec 1–4 2026, the only real market data
available) is the reason for the design. The three pairs chopped sideways
for two and a half days — ETH/BTC moved 0.0279 → 0.0279 over the first
240 bars — and the entire +9% move happened in the last 12 hours.

- A fast-momentum bot (EMA 12/32, buy on +0.6% over 2h, 5% trailing stop,
  2% buy-brake) made **14 round trips, paid 1.25% in fees, and scored
  0.956** — worse than doing nothing. Worse still, its 2% buy-brake
  locked it out of the final rally entirely. Fifteen-minute momentum is
  noise at this horizon.
- Plain buy-and-hold (30% each) scored **1.0496** on the same window,
  with a 2.23% drawdown and 0.56% in fees. Being invested beat timing.
- The kit's own momentum baseline scored 0.6209.

So the bot does not chase momentum at all. It buys once, holds through
the chop, and only sells on real damage (5% per asset, 4% portfolio).

## What was tried and rejected

All variants were scored with the official house engine
(`sim/btc-ledger/ledger.ts` from the kit) on the practice window, three
24-hour slices of it, and six seeded synthetic regimes (uptrend,
downtrend, flat, crash, whipsaw, spike), three seeds each — 28 windows
per variant. The headline numbers are for the submitted bot:

| window | score | final BTC | worst drawdown | trades |
|---|---|---|---|---|
| practice (Dec 1–4, real) | 1.0496 | 1.0735 | 2.23% | 3 |
| practice slice, last 24h | 1.0670 | 1.0864 | 1.78% | 3 |
| synthetic uptrend (mean) | 1.0811 | 1.1061 | 2.27% | 3–4 |
| synthetic downtrend (mean) | 0.9295 | 0.9693 | 4.12% | 6 |
| synthetic crash (mean) | 0.9592 | 0.9966 | 3.77% | 6 |
| synthetic flat (mean) | 0.9745 | 1.0028 | 2.82% | 4 |
| synthetic whipsaw (mean) | 0.9583 | 0.9998 | 4.15% | 6 |
| synthetic spike (mean) | 1.0046 | 1.0417 | 3.57% | 6 |

(Means over seeds 1–3; the practice window is a single real sample.)

Rejected, with the reason each time:

- **Fast momentum (EMA 12/32, 2h momentum):** 0.956 on practice. Churn.
- **Slow trend-only entry (no core buy, enter on EMA 48/96 + 6h
  momentum):** 1.0441 on practice, but 0.873 in the synthetic crash —
  it entered on false recoveries and got stopped repeatedly.
- **Staged entry (15–20% at step 0 + more at step 48):** worse
  everywhere; also, buys below 20% are rejected by the engine as
  malformed (the minimum trade is 20% of holdings) — a 15% variant
  silently traded nothing on most windows.
- **Tighter stops (4% stop / 3.5% brake):** better worst case in
  synthetic downtrends (0.945 vs 0.935) but fired once on the real
  practice chop and cost 2.1% there (1.0285 vs 1.0496). The real window
  outranks the synthetic ones.
- **Wider stops (10% stop / 8% brake):** worse in every bad regime
  (downtrend 0.880, crash 0.888).
- **Re-entry after an exit (slow EMA trend + 6h momentum):** helped in
  exactly one regime (spike, +1%) and hurt in crash (−2.7%) and flat
  (−1.7%), because it re-bought into falling markets. Removed.
- **Dip-buying / mean reversion:** lost money in early testing; the
  score's drawdown term punishes catching a falling knife twice.

## Risks, stated plainly

- The final window (Dec 11–14) is a different three days. The only real
  sample is one window; the synthetic regimes are a model, not data.
- In a sustained downtrend the bot scores ~0.93 (it exits on the stops
  and sits in BTC); in a flat market ~0.97–0.99 (fees + small chop);
  in an uptrend ~1.05–1.11. The expected value depends on a regime
  nobody can know in advance.
- With 13,601 entries and 3 paid places, the honest odds are very long
  regardless of strategy. This bot aims to be in the top few percent on
  a favorable window, not to guarantee a prize.
- The 10% BTC reserve is deliberate: it is the only cash available if a
  position is stopped out early and the market turns — the bot does not
  re-enter, so the reserve simply stays in BTC.

## Reproducing the numbers

The backtest harness (not part of this repo) replays the bot against the
official engine and the kit's practice dataset:

    node run.mjs --bot main.py --window practice        # score 1.0496
    node run.mjs --bot main.py --window synth:crash     # synthetic regime
    node run.mjs --bot main.py --window practice --twice # determinism

The kit's own grader agrees to the last pBTC:

    node cli/makefun.mjs grade-local --kit <kit> --bot <this repo> --driver process
    # score 1049588782700 pBTC, final 1073512942340 pBTC,
    # worst drawdown 22285 ppm, 3 trades, 0 of 864 decisions rejected,
    # L1 regrade reproduced byte for byte
