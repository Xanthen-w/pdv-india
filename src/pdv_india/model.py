"""Path-dependent volatility model (Guyon and Lekeufack, 2023), our own code.

    volatility = b0 + b1 * R1 + b2 * sqrt(R2)

R1 is a weighted sum of past daily returns and R2 of past squared returns.
The weights are K(tau) = (tau + delta)^(-alpha) / Z, with tau in years and Z
chosen so that the weights times dt add up to 1.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

DT = 1 / 252
LAGS = 1000

# Search limits for alpha and delta (delta in years).
LOWER = np.array([0.05, DT / 100, 0.05, DT / 100])
UPPER = np.array([12.0, 1.0, 12.0, 1.0])
STARTS = [
    (1.1, 0.02, 1.6, 0.05),
    (2.5, 0.08, 2.0, 0.08),
    (4.0, 0.13, 1.9, 0.03),
    (1.0, 0.01, 1.2, 0.01),
]


def kernel_weights(alpha: float, delta: float, lags: int = LAGS) -> np.ndarray:
    """Weights for lags 0 (today), 1, 2, ... Their sum times dt is 1."""
    tau = np.arange(lags) * DT
    # Work with logs so that a large alpha cannot overflow.
    logw = -alpha * (np.log(tau + delta) - np.log(delta))
    w = np.exp(logw)
    return w / (w.sum() * DT)


def return_matrix(close: pd.Series, lags: int = LAGS) -> pd.DataFrame:
    """Row t holds the returns of day t, t-1, t-2, ... so it never looks ahead."""
    r = close.pct_change(fill_method=None).to_numpy()[1:]
    if len(r) < lags:
        raise ValueError(f"need at least {lags} returns, got {len(r)}")
    windows = np.lib.stride_tricks.sliding_window_view(r, lags)[:, ::-1]
    return pd.DataFrame(windows, index=close.index[lags:])


def features(x: np.ndarray, x2: np.ndarray, theta) -> tuple[np.ndarray, np.ndarray]:
    """R1 and sqrt(R2) for each row. theta = (alpha1, delta1, alpha2, delta2)."""
    a1, d1, a2, d2 = theta
    lags = x.shape[1]
    return x @ kernel_weights(a1, d1, lags), np.sqrt(x2 @ kernel_weights(a2, d2, lags))


def _betas(r1, sigma, y):
    design = np.column_stack([np.ones(len(y)), r1, sigma])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    return beta, design @ beta


@dataclass
class PDVFit:
    beta: np.ndarray
    theta: np.ndarray
    sse: float

    def predict(self, x: pd.DataFrame) -> pd.Series:
        values = x.to_numpy()
        r1, sigma = features(values, values**2, self.theta)
        b0, b1, b2 = self.beta
        return pd.Series(b0 + b1 * r1 + b2 * sigma, index=x.index)

    def params(self) -> dict:
        names = ["beta0", "beta1", "beta2", "alpha1", "delta1", "alpha2", "delta2"]
        return dict(zip(names, np.concatenate([self.beta, self.theta])))


def fit(x: pd.DataFrame, y: pd.Series, starts=STARTS) -> PDVFit:
    """Least squares on all 7 parameters.

    For any choice of (alpha, delta) the best betas come straight from a linear
    regression, so we only search over 4 numbers. The answer is the same as
    searching over all 7, but the search is steadier. Several starting points
    guard against stopping at a poor local answer.
    """
    if not x.index.equals(y.index):
        raise ValueError("x and y must have the same dates")
    values, target = np.ascontiguousarray(x.to_numpy()), y.to_numpy()
    if not (np.isfinite(values).all() and np.isfinite(target).all()):
        raise ValueError("x and y must not contain missing values")
    squares = values**2

    def residuals(theta):
        r1, sigma = features(values, squares, theta)
        return _betas(r1, sigma, target)[1] - target

    best = None
    for start in starts:
        sol = least_squares(residuals, start, bounds=(LOWER, UPPER), method="trf", x_scale=np.array(start))
        if best is None or sol.cost < best.cost:
            best = sol
    r1, sigma = features(values, squares, best.x)
    beta, fitted = _betas(r1, sigma, target)
    return PDVFit(beta=beta, theta=best.x, sse=float(((fitted - target) ** 2).sum()))
