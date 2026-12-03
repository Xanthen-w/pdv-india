"""Forecast scores."""
import numpy as np


def rmse(y, pred) -> float:
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(pred)) ** 2)))


def r2(y, pred) -> float:
    y, pred = np.asarray(y), np.asarray(pred)
    return float(1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())
