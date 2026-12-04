"""Monthly walk-forward testing: fit on the past, predict the next month."""
import numpy as np
import pandas as pd


def splits(target_end: pd.Series, train_start, test_start, test_end):
    """Yield (training dates, test dates) for each month.

    A training row must have its target known by the last trading day before
    the month starts. `target_end` is the day each row's target becomes known.
    """
    idx = target_end.index
    known = target_end.notna()
    test = idx[(idx >= pd.Timestamp(test_start)) & known & (target_end <= pd.Timestamp(test_end))]
    for _, days in test.groupby(test.to_period("M")).items():
        month_start = days[0].to_period("M").start_time
        cutoff = idx[idx < month_start][-1]
        train = idx[(idx >= pd.Timestamp(train_start)) & known & (target_end <= cutoff)]
        yield train, pd.DatetimeIndex(days), cutoff


def run(models: dict, target_end: pd.Series, train_start, test_start, test_end) -> pd.DataFrame:
    """models maps a name to f(train, test, cutoff) -> predictions for the test dates."""
    parts = []
    for train, test, cutoff in splits(target_end, train_start, test_start, test_end):
        assert target_end.loc[train].max() <= cutoff < test[0]
        parts.append(pd.DataFrame({k: np.asarray(f(train, test, cutoff)) for k, f in models.items()}, index=test))
    return pd.concat(parts)
