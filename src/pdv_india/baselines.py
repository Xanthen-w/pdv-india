"""Rival models: HAR and GARCH(1,1)."""
import numpy as np
import pandas as pd
from arch import arch_model


def har_inputs(var: pd.Series) -> pd.DataFrame:
    """Daily, weekly and monthly volatility, known at the close of each day."""
    return pd.DataFrame({f"v{n}": np.sqrt(var.rolling(n).mean() * 252) for n in (1, 5, 22)})


def ols_predict(x_train, y_train, x_test) -> np.ndarray:
    a = np.column_stack([np.ones(len(x_train)), x_train])
    beta, *_ = np.linalg.lstsq(a, np.asarray(y_train), rcond=None)
    return np.column_stack([np.ones(len(x_test)), x_test]) @ beta


def fit_garch(returns: pd.Series) -> dict:
    res = arch_model(returns * 100, mean="Constant", vol="GARCH", p=1, q=1, dist="normal").fit(disp="off", show_warning=False)
    if res.convergence_flag != 0:
        raise RuntimeError("GARCH did not converge")
    p = res.params
    return {"mu": p["mu"], "omega": p["omega"], "alpha": p["alpha[1]"], "beta": p["beta[1]"], "start": float(returns.var() * 1e4)}


def garch_next_variance(returns: pd.Series, p: dict) -> pd.Series:
    """Forecast of tomorrow's variance made at the close of each day (daily units)."""
    e2 = (returns.to_numpy() * 100 - p["mu"]) ** 2
    out, s2 = np.empty(len(e2)), p["start"]
    for i, e in enumerate(e2):
        s2 = p["omega"] + p["alpha"] * e + p["beta"] * s2
        out[i] = s2
    return pd.Series(out / 1e4, index=returns.index)


def garch_average_variance(next_var: pd.Series, p: dict, h: int) -> pd.Series:
    """Average forecast variance over the next h days, yearly."""
    k = p["alpha"] + p["beta"]
    n = np.arange(h)
    if k < 1:
        long_run = p["omega"] / (1 - k) / 1e4
        avg = long_run + (next_var - long_run) * (k**n).mean()
    else:
        avg = next_var + p["omega"] / 1e4 * n.mean()
    return avg * 252
