"""Black-Scholes closed-form prices for European options.

Model (risk-neutral measure Q), underlying paying a continuous dividend yield q:

    dS_t = (r - q) S_t dt + sigma S_t dW_t

so that, at maturity,

    S_T = S_0 * exp( (r - q - sigma^2 / 2) T + sigma * sqrt(T) * Z ),   Z ~ N(0, 1).

Closed form:

    d1 = [ ln(S/K) + (r - q + sigma^2 / 2) T ] / (sigma sqrt(T))
    d2 = d1 - sigma sqrt(T)

    Call = S e^{-qT} N(d1) - K e^{-rT} N(d2)
    Put  = K e^{-rT} N(-d2) - S e^{-qT} N(-d1)

where N is the standard normal CDF.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import norm

ArrayLike = float | np.ndarray


def _d1_d2(
    S: ArrayLike, K: ArrayLike, T: ArrayLike, r: ArrayLike, sigma: ArrayLike, q: ArrayLike
) -> tuple[np.ndarray, np.ndarray]:
    S, K, T, r, sigma, q = (np.asarray(x, dtype=float) for x in (S, K, T, r, sigma, q))
    if np.any(S <= 0) or np.any(K <= 0):
        raise ValueError("S and K must be strictly positive.")
    if np.any(T <= 0) or np.any(sigma <= 0):
        raise ValueError("T and sigma must be strictly positive.")
    vol_sqrt_t = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / vol_sqrt_t
    return d1, d1 - vol_sqrt_t


def bs_call(
    S: ArrayLike, K: ArrayLike, T: ArrayLike, r: ArrayLike, sigma: ArrayLike, q: ArrayLike = 0.0
) -> ArrayLike:
    """Price of a European call. Vectorised over all arguments (NumPy broadcasting)."""
    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    disc_q, disc_r = np.exp(-np.asarray(q) * T), np.exp(-np.asarray(r) * T)
    price = S * disc_q * norm.cdf(d1) - K * disc_r * norm.cdf(d2)
    return float(price) if np.ndim(price) == 0 else price


def bs_put(
    S: ArrayLike, K: ArrayLike, T: ArrayLike, r: ArrayLike, sigma: ArrayLike, q: ArrayLike = 0.0
) -> ArrayLike:
    """Price of a European put. Vectorised over all arguments (NumPy broadcasting)."""
    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    disc_q, disc_r = np.exp(-np.asarray(q) * T), np.exp(-np.asarray(r) * T)
    price = K * disc_r * norm.cdf(-d2) - S * disc_q * norm.cdf(-d1)
    return float(price) if np.ndim(price) == 0 else price


def bs_price(
    kind: str,
    S: ArrayLike,
    K: ArrayLike,
    T: ArrayLike,
    r: ArrayLike,
    sigma: ArrayLike,
    q: ArrayLike = 0.0,
) -> ArrayLike:
    """Dispatch on ``kind`` in {"call", "put"}."""
    if kind == "call":
        return bs_call(S, K, T, r, sigma, q)
    if kind == "put":
        return bs_put(S, K, T, r, sigma, q)
    raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
