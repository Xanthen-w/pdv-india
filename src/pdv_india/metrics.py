"""Forecast scores and the Diebold-Mariano test."""
import numpy as np
from scipy import stats


def rmse(y, pred) -> float:
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(pred)) ** 2)))


def r2(y, pred) -> float:
    y, pred = np.asarray(y), np.asarray(pred)
    return float(1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def r2_vs(y, pred, benchmark) -> float:
    """R2 against another forecast, such as the training average."""
    y, pred, benchmark = map(np.asarray, (y, pred, benchmark))
    return float(1 - ((y - pred) ** 2).sum() / ((y - benchmark) ** 2).sum())


def qlike_loss(var, pred_var) -> np.ndarray:
    ratio = np.asarray(var) / np.asarray(pred_var)
    return ratio - np.log(ratio) - 1


def newey_west_variance(d: np.ndarray, lags: int) -> float:
    """Variance of the average of d, allowing for overlap between days."""
    d = np.asarray(d) - np.mean(d)
    n = len(d)
    total = d @ d / n
    for k in range(1, min(lags, n - 1) + 1):
        total += 2 * (1 - k / (lags + 1)) * (d[k:] @ d[:-k]) / n
    return total / n


def diebold_mariano(loss_a, loss_b, lags: int, h: int = 1) -> tuple[float, float]:
    """t-statistic and two-sided p-value. Negative means model a had lower loss."""
    d = np.asarray(loss_a) - np.asarray(loss_b)
    n = len(d)
    stat = d.mean() / np.sqrt(newey_west_variance(d, lags))
    stat *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)  # small-sample correction
    return float(stat), float(2 * stats.t.sf(abs(stat), n - 1))


def clark_west(y, pred_small, pred_large, lags: int) -> tuple[float, float]:
    """One-sided test that the larger model adds something. Small p means it does."""
    y, a, b = map(np.asarray, (y, pred_small, pred_large))
    f = (y - a) ** 2 - ((y - b) ** 2 - (a - b) ** 2)
    stat = f.mean() / np.sqrt(newey_west_variance(f, lags))
    return float(stat), float(stats.norm.sf(stat))


def ols_hac(y, x, lags: int) -> tuple[np.ndarray, np.ndarray]:
    """Least squares with a constant first, and Newey-West covariance of the coefficients."""
    y = np.asarray(y, dtype=float)
    z = np.column_stack([np.ones(len(y)), np.asarray(x, dtype=float)])
    beta, *_ = np.linalg.lstsq(z, y, rcond=None)
    u = z * (y - z @ beta)[:, None]
    meat = u.T @ u
    for k in range(1, min(lags, len(y) - 1) + 1):
        g = u[k:].T @ u[:-k]
        meat += (1 - k / (lags + 1)) * (g + g.T)
    bread = np.linalg.inv(z.T @ z)
    return beta, bread @ meat @ bread


def wald_p(beta, cov, r) -> float:
    """p-value for the single restriction r @ beta = 0."""
    r = np.asarray(r, dtype=float)
    t = (r @ beta) / np.sqrt(r @ cov @ r)
    return float(2 * stats.norm.sf(abs(t)))
