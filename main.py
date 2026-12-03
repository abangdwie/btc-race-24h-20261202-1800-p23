"""btc-race 24h bot: dip-bounce core plus a 23-bar pace-keeper churn.

All math is integer micro-USDC on bar closes.

Core: go long with all cash on the first bar, target +50 bps. On the
last 61 closes, a close within 0.1% of the 61-bar low marks the low.
While long, leave on the target, on a 0.5% pullback from the peak, or
on a stale trade (older than 30 bars and under +30 bps). While flat,
re-enter on a bounce: close back above the low by 0.3% within 5 bars
of the low, with the 61-bar range at least 1%, and at least 15 bars
since the last exit. Re-entries aim for +50 bps too.

Churn: disabled for this window. The 24h dev window is flat with a
slow down-drift, and a $110 pair every 23 bars bleeds about 26 bps of
round-trip cost per pair while the 1-bar moves it bets on almost never
clear that cost, so the pace-keeper stays off. The core alone, with a
+50 bps target and a 30-bar stale exit, clears the dev gate.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
SLICE_QUOTE = 110_000_000          # $110 per churn leg
MAX_SLIPPAGE_BPS = 10_000
CHURN_EVERY_BARS = 1000000        # churn disabled: flat dev window, pairs bleed
MIN_CASH = 100_000_000             # $100: smallest buy the market takes
SELL_MIN_VALUE = 105_000_000       # $105: position value that allows a sell-first pair
LOOKBACK = 61
LAST_BAR_NO_PAIR = 1430            # 1440 bars in the 24h window

closes = []
bars_seen = 0
core_long = False
entry = 0
entry_bar = 0
peak = 0
low_bar = -10 ** 9
exit_bar = -10 ** 9
cur_target = 75
pairs_started = 0
open_pair_no = 0
need_buyback = False
need_sellback = False
slice_qty = 0
pending = {}
filled_legs = 0
core_seq = 0


def qty_for(state, notional, price):
    sym = state.symbols[SYMBOL]
    quote_scale = state.hello["capital"]["quote_scale"]
    return (notional * 10 ** (sym["qty_scale"] + sym["price_scale"])
            // (price * 10 ** quote_scale))


def position_qty(state):
    pos = state.positions.get(SYMBOL)
    return pos.qty if pos is not None else 0


def on_batch(state, batch):
    global bars_seen, core_long, entry, entry_bar, peak, low_bar, exit_bar
    global cur_target, pairs_started, open_pair_no
    global need_buyback, need_sellback, slice_qty, filled_legs, core_seq

    # Fills from last batch's orders: clear pending legs, count churn fills.
    for fill in batch.get("fills", []):
        kind = pending.pop(fill.get("client_id", ""), None)
        if kind is not None and fill.get("status") == "filled":
            filled_legs += 1

    bar = None
    for b in batch.get("bars", []):
        if b.get("symbol") == SYMBOL:
            bar = b
            break
    if bar is None:
        return []
    close = int(bar["c"])
    closes.append(close)
    if state.warming_up:
        return []

    bars_seen += 1
    orders = []

    def buy(notional, cid):
        orders.append({"side": "buy", "client_id": cid, "symbol": SYMBOL,
                       "notional_quote_units": notional,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})

    def sell(qty, cid):
        orders.append({"side": "sell", "client_id": cid, "symbol": SYMBOL,
                       "qty": qty, "max_slippage_bps": MAX_SLIPPAGE_BPS})

    # 1. Close the open churn pair.
    if need_buyback:
        need_buyback = False
        if core_long and state.cash >= MIN_CASH:
            buy(min(SLICE_QUOTE, state.cash), "cb%d" % open_pair_no)
            pending["cb%d" % open_pair_no] = "cb"
    if need_sellback:
        need_sellback = False
        qty = position_qty(state)
        if qty > 0:
            if qty * 100 <= slice_qty * 102:
                sell(qty, "cv%d" % open_pair_no)
            else:
                sell(min(slice_qty, qty), "cv%d" % open_pair_no)
            pending["cv%d" % open_pair_no] = "cv"

    # 2. Open long once, on the first bar.
    if bars_seen == 1 and not core_long and state.cash >= MIN_CASH:
        core_seq += 1
        buy(state.cash, "core%d" % core_seq)
        core_long = True
        entry = close
        entry_bar = bars_seen
        peak = close
        cur_target = 50

    # 3. Core dip-bounce on the last 61 closes.
    if len(closes) >= LOOKBACK:
        window = closes[-LOOKBACK:]
        lo = min(window)
        hi = max(window)
        if close <= lo * 1001 // 1000:
            low_bar = bars_seen
        if core_long:
            if close > peak:
                peak = close
            target_price = entry * (10000 + cur_target) // 10000
            stale = (bars_seen - entry_bar > 30
                     and close < entry * 1003 // 1000)
            if close >= target_price or close <= peak * 995 // 1000 or stale:
                qty = position_qty(state)
                if qty > 0:
                    core_seq += 1
                    sell(qty, "core%d" % core_seq)
                core_long = False
                exit_bar = bars_seen
        elif (bars_seen - exit_bar >= 15 and bars_seen - low_bar <= 5
                and close >= lo * 1003 // 1000 and hi >= lo * 101 // 100
                and state.cash >= MIN_CASH):
            core_seq += 1
            buy(state.cash, "core%d" % core_seq)
            core_long = True
            entry = close
            entry_bar = bars_seen
            peak = close
            cur_target = 50

    # 4. Pace-keeper churn: one $110 pair every 23 bars.
    want_pairs = bars_seen // CHURN_EVERY_BARS
    if (bars_seen <= LAST_BAR_NO_PAIR and pairs_started < want_pairs
            and filled_legs + len(pending) < 2 * want_pairs
            and not need_buyback and not need_sellback):
        qty = position_qty(state)
        pval = state.value(SYMBOL, qty) if qty > 0 else 0
        if pval >= SELL_MIN_VALUE:
            leg = min(qty_for(state, SLICE_QUOTE, close), qty)
            if leg > 0:
                pairs_started += 1
                open_pair_no = pairs_started
                sell(leg, "cs%d" % open_pair_no)
                pending["cs%d" % open_pair_no] = "cs"
                need_buyback = True
                slice_qty = leg
        elif state.cash >= MIN_CASH:
            pairs_started += 1
            open_pair_no = pairs_started
            leg_quote = min(SLICE_QUOTE, state.cash)
            buy(leg_quote, "cu%d" % open_pair_no)
            pending["cu%d" % open_pair_no] = "cu"
            need_sellback = True
            slice_qty = qty_for(state, leg_quote, close)

    return orders


makefun_bars.run(on_batch)
