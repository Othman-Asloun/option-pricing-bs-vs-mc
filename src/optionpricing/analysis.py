"""Reusable analysis helpers shared by the scripts and the web app."""

from __future__ import annotations

import numpy as np
from scipy.stats import lognorm

from optionpricing.black_scholes import bs_price
from optionpricing.monte_carlo import mc_price, mc_price_antithetic, mc_price_control_variate

METHODS = {
    "standard": mc_price,
    "antithetic": mc_price_antithetic,
    "control": mc_price_control_variate,
}

METHOD_LABELS = {
    "standard": "Standard",
    "antithetic": "Antithetic",
    "control": "Control variate",
}


def terminal_density(x: np.ndarray, S0: float, T: float, r: float, sigma: float) -> np.ndarray:
    """Risk-neutral density of S_T (log-normal): ln S_T ~ N(ln S0 + (r - sigma^2/2) T, sigma^2 T)."""
    mu = np.log(S0) + (r - 0.5 * sigma**2) * T
    return lognorm.pdf(x, s=sigma * np.sqrt(T), scale=np.exp(mu))


def convergence_rmse(
    kind: str, S0: float, K: float, T: float, r: float, sigma: float,
    ns: np.ndarray, reps: int = 30, seed0: int = 0,
) -> dict[str, dict[str, np.ndarray | float]]:
    """RMSE of each estimator vs Black-Scholes for each N, with the fitted log-log slope."""
    exact = bs_price(kind, S0, K, T, r, sigma)
    out = {}
    for j, (name, fn) in enumerate(METHODS.items()):
        rmse = []
        for i, n in enumerate(ns):
            errs = [
                fn(kind, S0, K, T, r, sigma, int(n), seed=seed0 + 100_000 * j + 1000 * i + s)[0]
                - exact
                for s in range(reps)
            ]
            rmse.append(np.sqrt(np.mean(np.square(errs))))
        rmse = np.array(rmse)
        out[name] = {"rmse": rmse, "slope": float(np.polyfit(np.log(ns), np.log(rmse), 1)[0])}
    return out
