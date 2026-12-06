"""Path-dependent volatility model (Guyon and Lekeufack, 2023), our own code.

    volatility = b0 + b1 * R1 + b2 * sqrt(R2)

R1 is a weighted sum of past daily returns and R2 of past squared returns.
Main kernel (TSPL): K(tau) = (tau + delta)^(-alpha) / Z.
Robustness check (two exponentials): K(tau) = ((1 - theta) lam0 exp(-lam0 tau) + theta lam1 exp(-lam1 tau)) / Z.
tau is in years and Z makes the weights times dt add up to 1.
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


# Two-exponential kernel: (lam0, lam1, theta) per kernel, rates per year.
EXP2_LOWER = np.array([0.1, 0.1, 0.0, 0.1, 0.1, 0.0])
EXP2_UPPER = np.array([2000.0, 2000.0, 1.0, 2000.0, 2000.0, 1.0])
EXP2_STARTS = [
    (60.0, 10.0, 0.3, 20.0, 3.0, 0.5),
    (200.0, 20.0, 0.4, 60.0, 5.0, 0.6),
    (30.0, 3.0, 0.2, 10.0, 1.0, 0.3),
    (500.0, 40.0, 0.5, 150.0, 10.0, 0.7),
]


def exp2_weights(lam0: float, lam1: float, theta: float, lags: int = LAGS) -> np.ndarray:
    """Two-exponential weights for lags 0, 1, 2, ... Their sum times dt is 1."""
    tau = np.arange(lags) * DT
    w = (1 - theta) * lam0 * np.exp(-lam0 * tau) + theta * lam1 * np.exp(-lam1 * tau)
    return w / (w.sum() * DT)


def canonical_exp2(theta) -> np.ndarray:
    """Order each kernel as (fast, slow, weight on slow). Swapping the two terms gives the same weights."""
    t = np.array(theta, dtype=float)
    for i in (0, 3):
        if t[i] < t[i + 1]:
            t[i], t[i + 1], t[i + 2] = t[i + 1], t[i], 1 - t[i + 2]
    return t


KERNELS = {
    "tspl": dict(weights=kernel_weights, size=2, lower=LOWER, upper=UPPER, starts=STARTS,
                 names=["alpha1", "delta1", "alpha2", "delta2"]),
    "exp2": dict(weights=exp2_weights, size=3, lower=EXP2_LOWER, upper=EXP2_UPPER, starts=EXP2_STARTS,
                 names=["lam0_1", "lam1_1", "theta_1", "lam0_2", "lam1_2", "theta_2"]),
}


def return_matrix(close: pd.Series, lags: int = LAGS) -> pd.DataFrame:
    """Row t holds the returns of day t, t-1, t-2, ... so it never looks ahead."""
    r = close.pct_change(fill_method=None).to_numpy()[1:]
    if len(r) < lags:
        raise ValueError(f"need at least {lags} returns, got {len(r)}")
    windows = np.lib.stride_tricks.sliding_window_view(r, lags)[:, ::-1]
    return pd.DataFrame(windows, index=close.index[lags:])


def features(x: np.ndarray, x2: np.ndarray, theta, kernel: str = "tspl") -> tuple[np.ndarray, np.ndarray]:
    """R1 and sqrt(R2) for each row. theta = (alpha1, delta1, alpha2, delta2) for TSPL,
    (lam0_1, lam1_1, theta_1, lam0_2, lam1_2, theta_2) for two exponentials."""
    spec = KERNELS[kernel]
    n, lags = spec["size"], x.shape[1]
    w1, w2 = spec["weights"](*theta[:n], lags), spec["weights"](*theta[n:], lags)
    return x @ w1, np.sqrt(x2 @ w2)


def _betas(r1, sigma, y):
    design = np.column_stack([np.ones(len(y)), r1, sigma])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    return beta, design @ beta


@dataclass
class PDVFit:
    beta: np.ndarray
    theta: np.ndarray
    sse: float
    kernel: str = "tspl"

    def predict(self, x: pd.DataFrame) -> pd.Series:
        values = x.to_numpy()
        r1, sigma = features(values, values**2, self.theta, self.kernel)
        b0, b1, b2 = self.beta
        return pd.Series(b0 + b1 * r1 + b2 * sigma, index=x.index)

    def params(self) -> dict:
        names = ["beta0", "beta1", "beta2"] + KERNELS[self.kernel]["names"]
        return dict(zip(names, np.concatenate([self.beta, self.theta])))


def fit(x: pd.DataFrame, y: pd.Series, starts=None, kernel: str = "tspl") -> PDVFit:
    """Least squares on all parameters (7 for TSPL, 9 for two exponentials).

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
    spec = KERNELS[kernel]
    starts = spec["starts"] if starts is None else starts

    def residuals(theta):
        r1, sigma = features(values, squares, theta, kernel)
        return _betas(r1, sigma, target)[1] - target

    best = None
    for start in starts:
        sol = least_squares(residuals, start, bounds=(spec["lower"], spec["upper"]), method="trf",
                            x_scale=np.array(start, dtype=float))
        if best is None or sol.cost < best.cost:
            best = sol
    theta = canonical_exp2(best.x) if kernel == "exp2" else best.x
    r1, sigma = features(values, squares, theta, kernel)
    beta, fitted = _betas(r1, sigma, target)
    return PDVFit(beta=beta, theta=theta, sse=float(((fitted - target) ** 2).sum()), kernel=kernel)
