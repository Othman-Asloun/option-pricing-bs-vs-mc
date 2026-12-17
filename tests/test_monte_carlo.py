import numpy as np
import pytest

from optionpricing import (
    bs_price,
    mc_price,
    mc_price_antithetic,
    mc_price_control_variate,
    payoff,
    simulate_terminal_prices,
)

PARAMS = {"S0": 100.0, "K": 100.0, "T": 1.0, "r": 0.05, "sigma": 0.2}


def exact_price(kind):
    p = PARAMS
    return bs_price(kind, p["S0"], p["K"], p["T"], p["r"], p["sigma"])
ESTIMATORS = [mc_price, mc_price_antithetic, mc_price_control_variate]


def test_payoff_values():
    S_T = np.array([85.0, 100.0, 120.0])
    assert payoff("call", S_T, 100).tolist() == [0.0, 0.0, 20.0]
    assert payoff("put", S_T, 100).tolist() == [15.0, 0.0, 0.0]
    with pytest.raises(ValueError):
        payoff("straddle", S_T, 100)


def test_simulated_mean_matches_risk_neutral_forward():
    # E^Q[S_T] = S0 e^{rT}: checks the -sigma^2/2 correction. Tolerance = 5 standard errors.
    S_T = simulate_terminal_prices(100, 1, 0.05, 0.2, 1_000_000, seed=0)
    se = S_T.std(ddof=1) / np.sqrt(len(S_T))
    assert abs(S_T.mean() - 100 * np.exp(0.05)) < 5 * se
    assert S_T.min() > 0


@pytest.mark.parametrize("estimator", ESTIMATORS)
@pytest.mark.parametrize("kind", ["call", "put"])
def test_bs_price_inside_confidence_interval(estimator, kind):
    # With a fixed seed this is deterministic; 4 standard errors keeps it robust.
    price, se, _ = estimator(kind, n=400_000, seed=123, **PARAMS)
    exact = exact_price(kind)
    assert abs(price - exact) < 4 * se


@pytest.mark.parametrize("estimator", ESTIMATORS)
def test_reproducible_with_seed(estimator):
    a = estimator("call", n=10_000, seed=7, **PARAMS)
    b = estimator("call", n=10_000, seed=7, **PARAMS)
    assert a == b


@pytest.mark.parametrize("estimator", ESTIMATORS)
def test_standard_error_scales_as_inverse_sqrt_n(estimator):
    _, se_small, _ = estimator("call", n=10_000, seed=1, **PARAMS)
    _, se_big, _ = estimator("call", n=1_000_000, seed=1, **PARAMS)
    assert se_small / se_big == pytest.approx(10.0, rel=0.15)  # sqrt(100)


def test_variance_reduction_ranking():
    n = 500_000
    se = {e.__name__: e("call", n=n, seed=5, **PARAMS)[1] for e in ESTIMATORS}
    assert se["mc_price_antithetic"] < se["mc_price"]
    assert se["mc_price_control_variate"] < se["mc_price_antithetic"]


def test_ci_contains_exact_price_at_nominal_rate():
    # Coverage of the 95% CI over 200 independent runs should be close to 95%.
    exact = exact_price("call")
    hits = 0
    for seed in range(200):
        _, _, (lo, hi) = mc_price("call", n=20_000, seed=seed, **PARAMS)
        hits += lo <= exact <= hi
    assert 0.90 <= hits / 200 <= 0.99