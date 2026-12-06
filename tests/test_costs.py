import pandas as pd
import pytest

from pdv_india.costs import exercise_stt, lot_size, rate, read_costs, trade_cost

C = read_costs()


def test_no_overlapping_rates_on_any_day():
    for d in pd.date_range("2020-01-01", "2026-08-31", freq="7D"):
        for item, inst, side in C[["item", "applies_to", "side"]].drop_duplicates().itertuples(index=False):
            rate(C, d, item, inst, side)  # raises if two rows overlap


def test_option_stt_changes_on_the_right_days():
    assert rate(C, "2023-03-31", "stt", "option", "sell") == 0.0005
    assert rate(C, "2023-04-01", "stt", "option", "sell") == 0.000625
    assert rate(C, "2024-10-01", "stt", "option", "sell") == 0.001
    assert rate(C, "2026-04-01", "stt", "option", "sell") == 0.0015
    assert rate(C, "2026-04-01", "stt", "option", "buy") == 0.0


def test_sell_100_point_option_in_2025():
    c = trade_cost(C, "2025-06-10", "option", "sell", 100.0, 75, lot=75, lots_per_order=1)
    assert c["stt"] == pytest.approx(0.001 * 7500)
    assert c["stamp"] == 0.0  # stamp duty is paid by the buyer
    assert c["brokerage"] == pytest.approx(20.0)
    assert c["gst"] == pytest.approx(0.18 * (20 + 0.0003503 * 7500 + 0.000001 * 7500))
    assert c["total"] == pytest.approx(sum(v for k, v in c.items() if k != "total"))


def test_buyer_pays_stamp_not_stt():
    c = trade_cost(C, "2025-06-10", "option", "buy", 100.0, 75, lot=75, lots_per_order=1)
    assert c["stt"] == 0.0 and c["stamp"] == pytest.approx(0.00003 * 7500)


def test_exercise_stt():
    assert exercise_stt(C, "2025-06-10", 40.0, 75) == pytest.approx(0.00125 * 40 * 75)


@pytest.mark.parametrize("expiry,monthly,lot", [
    ("2020-03-26", True, 75), ("2021-07-22", False, 75), ("2021-07-29", True, 50), ("2024-04-25", True, 50),
    ("2024-05-02", False, 25), ("2024-12-19", False, 25), ("2025-01-02", False, 75), ("2025-01-30", True, 25),
    ("2025-02-27", True, 75), ("2025-12-23", False, 75), ("2025-12-30", True, 75), ("2026-01-06", False, 65),
    ("2026-01-27", True, 65)])
def test_lot_sizes_at_each_change(expiry, monthly, lot):
    assert lot_size(expiry, monthly) == lot


def test_brokerage_spread_over_lots_per_order():
    C = read_costs()
    one = trade_cost(C, "2024-06-10", "option", "sell", 100.0, 25, lot=25, lots_per_order=1)
    ten = trade_cost(C, "2024-06-10", "option", "sell", 100.0, 25, lot=25, lots_per_order=10)
    assert one["brokerage"] == pytest.approx(20.0)
    assert ten["brokerage"] == pytest.approx(2.0)
    assert ten["stt"] == one["stt"]  # percentage costs do not depend on order size
    assert trade_cost(C, "2024-06-10", "option", "sell", 100.0, 25, lot=25)["brokerage"] == ten["brokerage"]


def test_hedge_is_one_order_whatever_its_size():
    C = read_costs()
    small = trade_cost(C, "2025-06-10", "future", "sell", 25000.0, 0.1, lot=75, lots_per_order=10, one_order=True)
    big = trade_cost(C, "2025-06-10", "future", "sell", 25000.0, 0.9, lot=75, lots_per_order=10, one_order=True)
    assert small["brokerage"] == big["brokerage"] == pytest.approx(20.0 / 750)
    assert big["stt"] == pytest.approx(9 * small["stt"])
