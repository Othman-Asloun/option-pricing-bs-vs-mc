import numpy as np
import pytest

from optionpricing import bs_call, bs_price, bs_put

# Reference values (Hull, standard textbook case): S=K=100, r=5%, sigma=20%, T=1
S, K, T, R, SIG = 100.0, 100.0, 1.0, 0.05, 0.20


def test_known_reference_values():
    assert bs_call(S, K, T, R, SIG) == pytest.approx(10.450584, abs=1e-6)
    assert bs_put(S, K, T, R, SIG) == pytest.approx(5.573526, abs=1e-6)


@pytest.mark.parametrize("q", [0.0, 0.03])
@pytest.mark.parametrize("K_", [70.0, 100.0, 140.0])
def test_put_call_parity(K_, q):
    # C - P = S e^{-qT} - K e^{-rT}
    lhs = bs_call(S, K_, T, R, SIG, q) - bs_put(S, K_, T, R, SIG, q)
    rhs = S * np.exp(-q * T) - K_ * np.exp(-R * T)
    assert lhs == pytest.approx(rhs, abs=1e-10)


def test_no_arbitrage_bounds():
    c = bs_call(S, K, T, R, SIG)
    assert max(S - K * np.exp(-R * T), 0.0) <= c <= S


def test_deep_itm_otm_limits():
    assert bs_call(S, 1.0, T, R, SIG) == pytest.approx(S - np.exp(-R * T), abs=1e-8)
    assert bs_call(S, 1e4, T, R, SIG) == pytest.approx(0.0, abs=1e-12)


def test_call_increasing_in_sigma_and_vectorised():
    sigmas = np.linspace(0.05, 0.8, 20)
    prices = bs_call(S, K, T, R, sigmas)
    assert prices.shape == sigmas.shape
    assert np.all(np.diff(prices) > 0)


def test_dispatch_and_validation():
    assert bs_price("call", S, K, T, R, SIG) == bs_call(S, K, T, R, SIG)
    with pytest.raises(ValueError):
        bs_price("straddle", S, K, T, R, SIG)
    with pytest.raises(ValueError):
        bs_call(S, K, 0.0, R, SIG)
    with pytest.raises(ValueError):
        bs_call(-1.0, K, T, R, SIG)
