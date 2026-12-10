"""Monthly expiry rule."""
import pandas as pd

from pdv_india.expiry import monthly_expiries

CAL = pd.bdate_range("2023-01-01", "2026-07-31")
HOLIDAYS = pd.to_datetime(["2023-06-29", "2025-05-01", "2026-03-31"])
CAL = CAL[~CAL.isin(HOLIDAYS)]


def counts(d: dict) -> pd.Series:
    return pd.Series(list(d.values()), index=pd.to_datetime(list(d)))


def test_thursday_then_tuesday():
    c = counts({"2025-08-28": 100, "2025-08-21": 100, "2025-09-30": 100, "2025-09-23": 100})
    assert list(monthly_expiries(c, CAL)) == list(pd.to_datetime(["2025-08-28", "2025-09-30"]))


def test_holiday_moves_back_and_stray_labels_are_ignored():
    # 31 Mar 2026 is a holiday: the monthly is 30 Mar; a stray long-dated "31 Mar" label with little data is not it
    c = counts({"2026-03-24": 200, "2026-03-26": 3, "2026-03-30": 300, "2026-03-31": 5})
    assert list(monthly_expiries(c, CAL)) == [pd.Timestamp("2026-03-30")]


def test_a_weekly_moved_by_a_holiday_is_not_the_monthly():
    # 1 May 2025 holiday moved that week's expiry to Wed 30 Apr; the April monthly is Thu 24 Apr
    c = counts({"2025-04-24": 300, "2025-04-30": 250})
    assert list(monthly_expiries(c, CAL)) == [pd.Timestamp("2025-04-24")]


def test_label_kept_when_the_contract_traded_under_the_holiday_date():
    # Jun 2023 traded as 29 Jun (a holiday) for its whole life; relabelled 28 Jun only on expiry day
    c = counts({"2023-06-29": 5000, "2023-06-28": 157})
    assert list(monthly_expiries(c, CAL)) == [pd.Timestamp("2023-06-29")]
