"""Monte Carlo pricing of European options under Black-Scholes dynamics.

All estimators price under the risk-neutral measure Q, with exact simulation of

    S_T = S0 * exp( (r - sigma^2 / 2) T + sigma sqrt(T) Z ),   Z ~ N(0, 1)

and return ``(price, standard_error, (ci_low, ci_high))`` with a 95% confidence interval.
Three estimators of the same quantity e^{-rT} E^Q[payoff] are provided:

* ``mc_price``                  plain Monte Carlo;
* ``mc_price_antithetic``       antithetic variates (Z, -Z);
* ``mc_price_control_variate``  control variate Y = e^{-rT} S_T, with known mean S0.
"""

from __future__ import annotations

import numpy as np

Result = tuple[float, float, tuple[float, float]]
Z_95 = 1.96


def payoff(kind: str, S_T: np.ndarray, K: float) -> np.ndarray:
    """Payoff at maturity: max(S_T - K, 0) for a call, max(K - S_T, 0) for a put."""
    if kind == "call":
        return np.maximum(S_T - K, 0.0)
    if kind == "put":
        return np.maximum(K - S_T, 0.0)
    raise ValueError("kind must be 'call' or 'put'")


def simulate_terminal_prices(
    S0: float, T: float, r: float, sigma: float, n: int, seed: int | None = None
) -> np.ndarray:
    """Draw n terminal prices S_T under the risk-neutral measure."""
    rng = np.random.default_rng(seed)
    Z = rng.standard_normal(n)
    return S0 * np.exp((r - 0.5 * sigma**2) * T + sigma * np.sqrt(T) * Z)


def _summarise(samples: np.ndarray) -> Result:
    """Mean, standard error and 95% CI of i.i.d. samples."""
    price = float(samples.mean())
    se = float(samples.std(ddof=1) / np.sqrt(len(samples)))
    return price, se, (price - Z_95 * se, price + Z_95 * se)


def mc_price(
    kind: str, S0: float, K: float, T: float, r: float, sigma: float, n: int,
    seed: int | None = None,
) -> Result:
    """Plain Monte Carlo estimator with n draws."""
    S_T = simulate_terminal_prices(S0, T, r, sigma, n, seed)
    return _summarise(np.exp(-r * T) * payoff(kind, S_T, K))


def mc_price_antithetic(
    kind: str, S0: float, K: float, T: float, r: float, sigma: float, n: int,
    seed: int | None = None,
) -> Result:
    """Antithetic variates. ``n`` is the total number of payoffs evaluated (n // 2 pairs).

    The two members of a pair are correlated, so the standard error is computed on
    pair averages, which are the i.i.d. units.
    """
    rng = np.random.default_rng(seed)
    Z = rng.standard_normal(n // 2)
    drift = (r - 0.5 * sigma**2) * T
    vol = sigma * np.sqrt(T)
    S_plus = S0 * np.exp(drift + vol * Z)
    S_minus = S0 * np.exp(drift - vol * Z)
    pairs = np.exp(-r * T) * 0.5 * (payoff(kind, S_plus, K) + payoff(kind, S_minus, K))
    return _summarise(pairs)


def mc_price_control_variate(
    kind: str, S0: float, K: float, T: float, r: float, sigma: float, n: int,
    seed: int | None = None,
) -> Result:
    """Control variate Y = e^{-rT} S_T, whose expectation under Q is exactly S0.

    X_adj = X - beta (Y - S0), beta = Cov(X, Y) / Var(Y). The variance is divided by
    1 / (1 - rho^2), rho = Corr(X, Y). beta is estimated on the same sample (O(1/n) bias).
    """
    S_T = simulate_terminal_prices(S0, T, r, sigma, n, seed)
    X = np.exp(-r * T) * payoff(kind, S_T, K)
    Y = np.exp(-r * T) * S_T
    beta = np.cov(X, Y)[0, 1] / np.var(Y, ddof=1)
    return _summarise(X - beta * (Y - S0))
