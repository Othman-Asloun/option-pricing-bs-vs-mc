import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from optionpricing.api import app

client = TestClient(app)
BASE = {"kind": "call", "S0": 100, "K": 100, "T": 1, "r": 0.05, "sigma": 0.2}


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


@pytest.mark.parametrize("method", ["standard", "antithetic", "control"])
def test_price_matches_black_scholes(method):
    body = client.post("/api/price", json={**BASE, "n": 400_000, "method": method, "seed": 1}).json()
    assert body["exact"] == pytest.approx(10.450584, abs=1e-5)
    assert abs(body["gap_in_se"]) < 4
    assert body["ci"][0] < body["price"] < body["ci"][1]


def test_variance_ranking_and_gains():
    rows = client.post("/api/variance", json={**BASE, "n": 200_000, "seed": 3}).json()["rows"]
    se = {r["method"]: r["se"] for r in rows}
    assert se["control"] < se["antithetic"] < se["standard"]
    assert rows[0]["gain"] == pytest.approx(1.0)


def test_distribution_matches_theory():
    body = client.post("/api/distribution", json={**BASE, "n": 200_000}).json()
    assert len(body["hist"]["x"]) == 60
    assert body["sample_mean"] == pytest.approx(body["forward"], rel=0.01)


def test_payoff_curve_is_above_intrinsic_value():
    body = client.post("/api/payoff", json=BASE).json()
    assert all(v >= p - 1e-9 for v, p in zip(body["value"], body["payoff"], strict=True))


def test_convergence_slopes_close_to_minus_half():
    body = client.post("/api/convergence", json={**BASE, "reps": 20}).json()
    for s in body["series"]:
        assert -0.65 < s["slope"] < -0.35


@pytest.mark.parametrize(
    "override",
    [{"sigma": -1}, {"T": 0}, {"n": 10**9}, {"kind": "straddle"}, {"S0": -5}],
)
def test_invalid_input_is_rejected(override):
    assert client.post("/api/price", json={**BASE, **override}).status_code == 422
