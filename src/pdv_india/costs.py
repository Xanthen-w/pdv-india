"""Trading costs and lot sizes, read from reference/costs.csv and reference/lot_sizes.csv.

All costs are in rupees for one unit of the index (one index point = Rs 1).
Brokerage is a flat amount per order, so it is spread over the units in one order:
lot size x lots per order. Main result: 10 lots per order (approved 5 Dec 2026); check: 1.
"""
import pandas as pd

from . import config

COSTS = config.ROOT / "reference" / "costs.csv"
LOTS = config.ROOT / "reference" / "lot_sizes.csv"
LOTS_PER_ORDER = 10        # main result
LOTS_PER_ORDER_CHECK = 1   # small retail trader, worst case


def read_costs() -> pd.DataFrame:
    c = pd.read_csv(COSTS, parse_dates=["start", "end"])
    c["end"] = c["end"].fillna(pd.Timestamp("2100-01-01"))
    return c


def lot_size(expiry, monthly: bool, lots: pd.DataFrame | None = None) -> int:
    lots = pd.read_csv(LOTS, parse_dates=["first_expiry"]) if lots is None else lots
    kind = "monthly" if monthly else "weekly"
    ok = lots[(lots["first_expiry"] <= pd.Timestamp(expiry)) & lots["contracts"].isin(["all", kind])]
    if ok.empty:
        raise ValueError(f"no lot size for expiry {expiry}")
    return int(ok.sort_values("first_expiry")["lot"].iloc[-1])


def rate(costs: pd.DataFrame, date, item: str, applies_to: str, side: str) -> float:
    d = pd.Timestamp(date)
    rows = costs[(costs["item"] == item) & costs["applies_to"].isin([applies_to, "all"]) & costs["side"].isin([side, "both"])
                 & (costs["start"] <= d) & (costs["end"] >= d)]
    if len(rows) > 1:
        raise ValueError(f"overlapping rates for {item} {applies_to} {side} on {d.date()}")
    return float(rows["rate"].iloc[0]) if len(rows) else 0.0


def trade_cost(costs: pd.DataFrame, date, instrument: str, side: str, price: float, units: float, lot: int,
               lots_per_order: int = LOTS_PER_ORDER, one_order: bool = False) -> dict:
    """Costs of buying or selling `units` of an option ('option') or future ('future') at `price`.

    For an option, price is the premium; for a future, the futures price. Spread is not included.
    Brokerage: an order holds lot x lots_per_order units of the position. With one_order=True the
    whole trade is one order whatever its size (the daily hedge of a 10-lot straddle), so it pays
    the brokerage share of one position unit even when `units` is a fraction.
    """
    value = abs(units) * price
    r = lambda item: rate(costs, date, item, instrument, side)
    out = {
        "stt": r("stt") * value,
        "exchange": r("exchange") * value,
        "sebi": r("sebi") * value,
        "stamp": r("stamp") * value,
        "brokerage": r("brokerage") * (1.0 if one_order else abs(units)) / (lot * lots_per_order),
    }
    out["gst"] = rate(costs, date, "gst", instrument, side) * (out["brokerage"] + out["exchange"] + out["sebi"])
    out["total"] = sum(out.values())
    return out


def exercise_stt(costs: pd.DataFrame, date, intrinsic: float, units: float) -> float:
    """STT paid by the holder when an in-the-money option is exercised at expiry."""
    return rate(costs, date, "stt", "option_exercise", "buy") * intrinsic * abs(units)
