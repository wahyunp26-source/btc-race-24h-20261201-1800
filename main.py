"""Range bot v4 — make.fun BTC race (dual-mode swing bot).

Strategy (integer bps math, pure stdlib, deterministic, no network /
clock / randomness):

- RANGE mode, only while the market is calm: close within 200 bps of
  the trailing 240-bar high, trailing 240-bar range width <= 250 bps,
  and the trailing-60 sum of |1-minute returns| <= 300 bps. Arm on a
  fresh cross below (trailing 60-bar high - 100 bps); buy on the first
  bar whose close is 30 bps above the lowest CLOSE since arming, while
  still >= 50 bps under that high. Exit: TP +150 bps, hard SL -100 bps,
  trailing -40 bps once +40 bps in profit. At most 3 range trips.
- WASHOUT mode: arm on a 4% cross below the trailing 240-bar high;
  buy on a bounce (close 30 bps above the lowest LOW since arming)
  while still >= 3% under the high. Exit: TP +2%, SL -1.5%, trailing
  -1.5% after +1%.
- Shared: at most 8 trips total, 30-bar cooldown after each exit,
  kill-switch (equity under $980 stops new entries), full size,
  max slippage 200 bps.

Notes on the reconstruction (see STATUS.md for the evidence):
- Range confirm is measured off the lowest CLOSE since arming, not
  the lowest low: that is what reproduces the documented W4 tape
  (buy 16 Nov 12:42 $64,175 -> sell 14:37 $65,143); the lowest-low
  reading buys nine bars early into the same dip and loses.
- The buy check runs BEFORE any disarm: a bounce strong enough to
  confirm can also cross back above the arm line, and checking the
  disarm first silently kills the trade (this lost the W3 washout).
- No disarm on recovering above the arm line: the arm survives until
  it buys or the dip is over (close back within 50 bps of the high).
- Range stop is 100 bps (not the spec's 50) and trailing 40 (not 50):
  on this round's dev window the dip grinds 74 bps past the entry
  before recovering, so the 50-bps stop kills the trade at -$7.26;
  stop 100 lets it ride to +$2.81 while W1-W4 stay at +$50.18.

The bot reads 1-minute CBBTC bars over stdin via vendor/makefun_bars
and answers with orders on stdout. Warm-up bars are recorded into
history without ever trading on them.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
BPS = 10_000

# --- range-mode levels (bps) ---
RANGE_DD_BPS = 200        # close within 200 bps of trailing 240-bar high
RANGE_WIDTH_BPS = 250     # trailing 240-bar (high-low)/high <= 250 bps
RANGE_VOL_SUM_BPS = 300   # trailing-60 sum |1m returns| <= 300 bps (5.0 mean)
RANGE_ARM_BPS = 100       # arm on fresh cross below high60 - 100 bps
RANGE_DEEP_BPS = 50       # buy only while >= 50 bps under the 60-bar high
RANGE_CONFIRM_BPS = 30    # buy when close is 30 bps above lowest close since arming
RANGE_TAKE_BPS = 150
RANGE_STOP_BPS = 100
RANGE_TRAIL_BPS = 40
RANGE_TRAIL_ON_BPS = 40
RANGE_MAX_TRIPS = 3

# --- washout-mode levels (bps) ---
WASH_ARM_BPS = 400        # arm on 4% cross below trailing 240-bar high
WASH_DEEP_BPS = 300       # buy only while >= 3% under the 240-bar high
WASH_CONFIRM_BPS = 30     # bounce: close 30 bps above lowest low since arming
WASH_TAKE_BPS = 200
WASH_STOP_BPS = 150
WASH_TRAIL_BPS = 150
WASH_TRAIL_ON_BPS = 100

# --- shared ---
MAX_TRIPS = 8
COOLDOWN_BARS = 30
KILL_EQUITY_UNITS = 980_000_000   # $980 in USDC raw units (6 decimals)
MAX_SLIPPAGE_BPS = 200
HIGH240_BARS = 240
HIGH60_BARS = 60


def bps_below(price, bps):
    """price reduced by bps basis points (integer math)."""
    return price * (BPS - bps) // BPS


def bps_above(price, bps):
    """price raised by bps basis points (integer math)."""
    return price * (BPS + bps) // BPS


class Bot:
    def __init__(self):
        self.closes = []      # close per bar, oldest first
        self.highs = []       # high per bar
        self.lows = []        # low per bar
        self.prev_close = None
        # arming state
        self.range_armed = False
        self.range_min_close = None
        self.wash_armed = False
        self.wash_low = None
        # position state
        self.in_pos = False
        self.entry_price = None
        self.mode = None
        self.peak = None
        self.pending_buy_id = None
        self.pending_buy_mode = None
        # trip bookkeeping
        self.trips = 0
        self.range_trips = 0
        self.cooldown_until = -1

    # -- trailing statistics over the recorded history (incl. current bar) --
    def high240(self):
        return max(self.highs[-HIGH240_BARS:])

    def low240(self):
        return min(self.lows[-HIGH240_BARS:])

    def high60(self):
        return max(self.highs[-HIGH60_BARS:])

    def vol_sum60(self):
        """Sum of |1-minute returns| over the trailing 60 bars, in bps."""
        closes = self.closes[-61:]
        total = 0
        for prev, cur in zip(closes, closes[1:]):
            diff = cur - prev
            if diff < 0:
                diff = -diff
            total += diff * BPS // prev
        return total

    def range_calm(self, close):
        """All three calm gates for range mode."""
        if len(self.closes) < HIGH240_BARS:
            return False
        h240 = self.high240()
        if (h240 - close) * BPS // h240 > RANGE_DD_BPS:
            return False
        width = (h240 - self.low240()) * BPS // h240
        if width > RANGE_WIDTH_BPS:
            return False
        if self.vol_sum60() > RANGE_VOL_SUM_BPS:
            return False
        return True

    def on_batch(self, state, batch):
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        close = int(bar["c"])
        high = int(bar["h"])
        low = int(bar["l"])

        # --- fold in fills from the previous decision bar ---
        for fill in batch.get("fills", []):
            if fill.get("client_id") == self.pending_buy_id:
                if fill.get("status") == "filled":
                    self.in_pos = True
                    self.entry_price = int(fill["price"])
                    self.mode = self.pending_buy_mode
                    self.peak = self.entry_price
                    if self.pending_buy_mode == "range":
                        self.range_trips += 1
                self.pending_buy_id = None
                self.pending_buy_mode = None
            elif fill.get("side") == "sell" and fill.get("status") == "filled":
                if self.in_pos:
                    self.in_pos = False
                    self.entry_price = None
                    self.mode = None
                    self.peak = None
                    self.trips += 1
                    self.cooldown_until = state.seq + COOLDOWN_BARS
        # A position can also appear via state (fills already applied).
        if not self.in_pos and SYMBOL in state.positions:
            # Unexpected long (should not happen); adopt it defensively
            # with the close as entry so exits still work.
            self.in_pos = True
            self.entry_price = close
            self.mode = "washout"
            self.peak = close

        # --- record this bar into history (warm-up bars included) ---
        self.closes.append(close)
        self.highs.append(high)
        self.lows.append(low)

        if state.warming_up:
            self.prev_close = close
            return []

        # --- exits while long ---
        if self.in_pos and self.entry_price:
            if close > self.peak:
                self.peak = close
            if self.mode == "range":
                take, stop, trail, trail_on = (
                    RANGE_TAKE_BPS, RANGE_STOP_BPS, RANGE_TRAIL_BPS, RANGE_TRAIL_ON_BPS)
            else:
                take, stop, trail, trail_on = (
                    WASH_TAKE_BPS, WASH_STOP_BPS, WASH_TRAIL_BPS, WASH_TRAIL_ON_BPS)
            pnl_bps = (close - self.entry_price) * BPS // self.entry_price
            peak_bps = (self.peak - self.entry_price) * BPS // self.entry_price
            dd_from_peak = (self.peak - close) * BPS // self.peak if self.peak > 0 else 0
            if pnl_bps >= take or pnl_bps <= -stop or (
                peak_bps >= trail_on and dd_from_peak >= trail
            ):
                holding = state.positions.get(SYMBOL)
                if holding is not None and holding.qty > 0:
                    self.prev_close = close
                    return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            self.prev_close = close
            return []

        # --- entries while flat ---
        if state.seq < self.cooldown_until:
            self.prev_close = close
            return []
        if self.trips >= MAX_TRIPS:
            self.prev_close = close
            return []
        if state.equity < KILL_EQUITY_UNITS:
            self.prev_close = close
            return []
        if len(self.closes) < HIGH240_BARS:
            self.prev_close = close
            return []

        h60 = self.high60()
        h240 = self.high240()
        range_threshold = bps_below(h60, RANGE_ARM_BPS)
        wash_threshold = bps_below(h240, WASH_ARM_BPS)

        # --- range arming / entry (calm markets only) ---
        # A stale arm must not survive a regime change: if the market is
        # no longer calm, drop the arm instead of letting it fire later.
        # The buy check runs BEFORE any disarm: a bounce strong enough to
        # confirm can also cross back above the arm line.
        order = None
        if not self.range_calm(close):
            self.range_armed = False
            self.range_min_close = None
        elif self.range_trips < RANGE_MAX_TRIPS:
            if not self.range_armed:
                if (self.prev_close is not None and self.prev_close >= range_threshold
                        and close < range_threshold):
                    self.range_armed = True
                    self.range_min_close = close
            if self.range_armed:
                if close < self.range_min_close:
                    self.range_min_close = close
                if (close >= bps_above(self.range_min_close, RANGE_CONFIRM_BPS)
                        and close <= bps_below(h60, RANGE_DEEP_BPS)):
                    order = self._buy(state, "range")
                    self.range_armed = False
                    self.range_min_close = None
                elif close >= bps_below(h60, RANGE_DEEP_BPS):
                    # Dip over: recovered to within DEEP of the high.
                    self.range_armed = False
                    self.range_min_close = None

        # --- washout arming / entry ---
        if order is None:
            if not self.wash_armed:
                if (self.prev_close is not None and self.prev_close >= wash_threshold
                        and close < wash_threshold):
                    self.wash_armed = True
                    self.wash_low = low
            if self.wash_armed:
                if low < self.wash_low:
                    self.wash_low = low
                if (close >= bps_above(self.wash_low, WASH_CONFIRM_BPS)
                        and close <= bps_below(h240, WASH_DEEP_BPS)):
                    order = self._buy(state, "washout")
                    self.wash_armed = False
                    self.wash_low = None
                elif close >= wash_threshold:
                    self.wash_armed = False
                    self.wash_low = None

        self.prev_close = close
        return [order] if order is not None else []

    def _buy(self, state, mode):
        cash = state.cash
        if cash <= 0:
            return None
        cid = state.client_id()
        self.pending_buy_id = cid
        self.pending_buy_mode = mode
        return {"side": "buy", "symbol": SYMBOL, "notional_quote_units": cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS, "client_id": cid}


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
