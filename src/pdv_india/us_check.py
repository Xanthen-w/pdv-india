"""Check our model against the paper's US VIX results: uv run python -m pdv_india.us_check

Same dates as the paper: train 2000 to 2018, test 2019 to 15 May 2022.
"""
import pandas as pd

from . import config
from .metrics import r2, rmse
from .model import fit, return_matrix

PAPER = {"train_r2": 0.946, "test_r2": 0.855, "train_rmse": 0.020, "test_rmse": 0.035}
PAPER_PARAMS = {"beta0": 0.057, "beta1": -0.095, "beta2": 0.82, "alpha1": 1.06, "delta1": 0.020, "alpha2": 1.60, "delta2": 0.052}


def load_us() -> tuple[pd.Series, pd.Series]:
    us = config.RAW / "us"
    spx = pd.read_csv(us / "sp500_index.csv.gz", index_col=0, parse_dates=True).iloc[:, 0]
    raw = pd.read_csv(us / "vix_history.csv")
    vix = pd.Series(raw["CLOSE"].to_numpy() / 100, index=pd.to_datetime(raw["DATE"], format="%m/%d/%Y"))
    return spx.loc["1995":"2022-05-15"], vix


def run() -> dict:
    spx, vix = load_us()
    x = return_matrix(spx)
    y = vix.reindex(x.index)
    missing = y.index[y.isna()]
    x, y = x.drop(missing), y.drop(missing)
    train, test = slice("2000-01-01", "2018-12-31"), slice("2019-01-01", "2022-05-15")
    model = fit(x.loc[train], y.loc[train])
    p_train, p_test = model.predict(x.loc[train]), model.predict(x.loc[test])
    yesterday = y.shift(1)
    return {
        "scores": {
            "train_r2": r2(y.loc[train], p_train), "test_r2": r2(y.loc[test], p_test),
            "train_rmse": rmse(y.loc[train], p_train), "test_rmse": rmse(y.loc[test], p_test),
        },
        "same_as_yesterday": {"test_r2": r2(y.loc[test], yesterday.loc[test]), "test_rmse": rmse(y.loc[test], yesterday.loc[test])},
        "params": model.params(), "days": (len(p_train), len(p_test)),
        "missing": [d.date().isoformat() for d in missing if d >= pd.Timestamp("2000")],
        "test_pred": p_test, "sse": model.sse,
    }


if __name__ == "__main__":
    out = run()
    print("days in train, test:", out["days"], "| S&P days without VIX since 2000:", out["missing"])
    for k, v in out["scores"].items():
        print(f"{k:11s} ours {v:.4f}   paper {PAPER[k]:.3f}")
    for k, v in out["params"].items():
        print(f"{k:11s} ours {v:8.4f}   paper {PAPER_PARAMS[k]}")
    print("same as yesterday:", {k: round(v, 4) for k, v in out["same_as_yesterday"].items()})
