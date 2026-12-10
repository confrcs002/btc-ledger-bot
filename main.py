# BTC Ledger bot — make.fun entry
# Bounty: "BTC Ledger: Trade 3 Assets, Keep the Most BTC"
# (slug u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4, $50, 3 places)
#
# Protocol: agent-fun/btc-ledger/v1. One JSON candle line on stdin per asset
# (ETH, SOL, RAY, in that order, per 15-minute step), one JSON decision line
# on stdout per line. Prices are integer strings in pBTC per whole unit.
#   in:  {"asset":"ETH","t":<close ms>,"open":"..","high":"..","low":"..","close":"..","volume":"0"}
#   out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}  (N: 20..100)
# Start: 1 BTC paper money. Fee 0.3% per trade. Orders fill at the next
# candle's open. Score = final BTC x (1 - worst drawdown).
#
# Strategy (full write-up in STRATEGY.md): buy-and-hold with wide protection.
#   * Core: buy 30% of total holdings in each asset (ETH, SOL, RAY) on the
#     very first line — 90% invested, 10% BTC reserve.
#   * Protection: a 5% trailing stop per asset (from the position's peak
#     close) and a 4% portfolio brake (sell everything while total holdings
#     are >4% below their peak). Once stopped out, stay in BTC — re-entry
#     was tested and lost more than it gained (it re-bought into crashes).
#   * No new buys in the last 24 steps (fills would have no time to pay),
#     and nothing on the last step (orders there never fill).
# Why this shape: on the official practice window (Dec 1-4 2026) the pairs
# chopped sideways for 2.5 days and the whole +9% move came in the last
# 12 hours. A fast-momentum bot (12/32 EMA, 2h momentum) churned 14 round
# trips, paid 1.25% in fees and scored 0.956 — worse than doing nothing.
# Buy-and-hold scored 1.0496 with the same 30% sizing. 15-minute momentum
# is noise at this horizon, so the bot does not chase it at all.
#
# No network, no clock, no randomness — every decision is exact integer
# arithmetic, so two runs are byte-identical.
#
# Python 3.13, standard library only. Run:  python3 -P -s main.py

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
FEE_NUM = 9970  # 0.3% fee: afterFee(x) = x * 9970 // 10000
FEE_DEN = 10000
START_PBTC = 10 ** 12
UNIVERSE = ("ETH", "SOL", "RAY")

# --- Strategy parameters (round numbers, chosen for robustness, not fitted) ---
CORE_PCT = 30           # percent of total holdings bought in each asset at the first line
STOP_BPS = 500          # trailing stop: sell if close < peak * (1 - 5%)
BRAKE_SELL_BPS = 400    # portfolio brake: sell everything if equity >4% below its peak
NO_BUY_LAST_STEPS = 24  # no new buys in the last 24 steps (fills would not pay)
LAST_STEP = 287         # 288 steps, 0-based; orders on the last step never fill

HOLD = {"action": "hold"}


def after_fee(x):
    return x * FEE_NUM // FEE_DEN


class AssetState:
    __slots__ = ("qty", "peak_close", "pending", "bars")

    def __init__(self):
        self.qty = 0              # position, in 10^-12 units
        self.peak_close = 0       # highest close since entry (trailing stop)
        self.pending = None       # None or {"side","amount","t"} amount=spend or qty
        self.bars = 0             # lines seen for this asset


class Bot:
    def __init__(self):
        self.balance = START_PBTC
        self.assets = {a: AssetState() for a in UNIVERSE}
        self.latest = {}          # asset -> latest close (int pBTC)
        self.equity_peak = START_PBTC
        self.t0 = None            # close time of the first line seen

    def equity(self):
        e = self.balance
        for a in UNIVERSE:
            q = self.assets[a].qty
            if q > 0:
                e += q * self.latest[a] // PBTC
        return e

    def pending_buy_spend(self, exclude=None):
        s = 0
        for a in UNIVERSE:
            if a == exclude:
                continue
            p = self.assets[a].pending
            if p is not None and p["side"] == "buy":
                s += p["amount"]
        return s

    def apply_pending(self, asset, t, open_):
        """Apply (or reject) the asset's pending order, which fills at this
        line's open when this is the very next step after it was decided."""
        st = self.assets[asset]
        p = st.pending
        if p is None:
            return
        if t == p["t"] + STEP_MS:
            if p["side"] == "buy":
                q = after_fee(p["amount"]) * PBTC // open_
                if q > 0:
                    self.balance -= p["amount"]
                    st.qty += q
                    st.peak_close = open_
            else:  # sell
                gross = p["amount"] * open_ // PBTC
                self.balance += after_fee(gross)
                st.qty -= p["amount"]
                if st.qty <= 0:
                    st.qty = 0
            st.pending = None
        elif t > p["t"] + STEP_MS:
            # No candle at the next step: the order was rejected (no_candle).
            st.pending = None

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if asset not in self.assets or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        open_, close = int(open_), int(close)
        if open_ <= 0 or close <= 0:
            return HOLD

        if self.t0 is None:
            self.t0 = t
        step = (t - self.t0) // STEP_MS
        st = self.assets[asset]
        st.bars += 1

        # 1. The pending order for this asset fills at this line's open.
        self.apply_pending(asset, t, open_)
        # 2. This line's close is the asset's latest mark.
        self.latest[asset] = close
        if st.qty > 0 and close > st.peak_close:
            st.peak_close = close
        # 3. Total holdings E and the equity peak (the brake's reference).
        e = self.equity()
        if e > self.equity_peak:
            self.equity_peak = e

        if step >= LAST_STEP:
            return HOLD  # orders decided on the last step never fill

        # --- Sells (checked first: protecting the score beats entering) ---
        if st.qty > 0 and st.pending is None:
            # Trailing stop: 5% below the position's peak close.
            if close * 10000 < st.peak_close * (10000 - STOP_BPS):
                st.pending = {"side": "sell", "amount": st.qty, "t": t}
                return {"action": "sell", "pct": 100}
            # Portfolio brake: equity >4% below its peak — liquidate everything.
            if e * 10000 < self.equity_peak * (10000 - BRAKE_SELL_BPS):
                st.pending = {"side": "sell", "amount": st.qty, "t": t}
                return {"action": "sell", "pct": 100}

        # --- Buys: the core position, only on the very first line per asset ---
        if st.bars == 1 and st.qty == 0 and st.pending is None:
            if step < LAST_STEP - NO_BUY_LAST_STEPS:
                spend = e * CORE_PCT // 100
                if spend > 0 and spend <= self.balance - self.pending_buy_spend(exclude=asset):
                    st.pending = {"side": "buy", "amount": spend, "t": t}
                    return {"action": "buy", "pct": CORE_PCT}

        return HOLD


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
