"""HTTP API and static web app.

Run:  uvicorn optionpricing.api:app --reload      then open http://localhost:8000

Endpoints (all JSON, POST except /api/health):
    /api/price         price of one option with the selected estimator
    /api/variance      the three estimators side by side at equal cost
    /api/distribution  simulated vs theoretical distribution of S_T
    /api/payoff        payoff and Black-Scholes value as functions of the spot
    /api/convergence   RMSE vs N for the three estimators, with log-log slopes
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from optionpricing import __version__
from optionpricing.analysis import METHOD_LABELS, METHODS, convergence_rmse, terminal_density
from optionpricing.black_scholes import bs_price
from optionpricing.monte_carlo import payoff, simulate_terminal_prices

MAX_N = 2_000_000
WEB_DIR = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))

app = FastAPI(title="Pricing Lab API", version=__version__)


class OptionParams(BaseModel):
    kind: Literal["call", "put"] = "call"
    S0: float = Field(100.0, gt=0, le=10_000, description="Spot price")
    K: float = Field(100.0, gt=0, le=10_000, description="Strike")
    T: float = Field(1.0, gt=0, le=10, description="Maturity in years")
    r: float = Field(0.05, ge=-0.05, le=0.5, description="Risk-free rate (decimal)")
    sigma: float = Field(0.2, ge=0.01, le=2.0, description="Volatility (decimal)")

    def args(self) -> tuple[float, float, float, float, float]:
        return self.S0, self.K, self.T, self.r, self.sigma


class SimParams(OptionParams):
    n: int = Field(100_000, ge=100, le=MAX_N, description="Number of simulations")
    method: Literal["standard", "antithetic", "control"] = "control"
    seed: int = Field(42, ge=0, le=1_000_000)


class ConvergenceParams(OptionParams):
    reps: int = Field(30, ge=5, le=60)
    seed: int = Field(0, ge=0, le=1_000_000)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/api/price")
def price(p: SimParams) -> dict:
    exact = float(bs_price(p.kind, *p.args()))
    est, se, (lo, hi) = METHODS[p.method](p.kind, *p.args(), p.n, seed=p.seed)
    return {
        "method": p.method,
        "label": METHOD_LABELS[p.method],
        "n": p.n,
        "exact": exact,
        "price": est,
        "se": se,
        "ci": [lo, hi],
        "gap": est - exact,
        "gap_in_se": (est - exact) / se if se > 0 else 0.0,
        "inside": bool(lo <= exact <= hi),
    }


@app.post("/api/variance")
def variance(p: SimParams) -> dict:
    exact = float(bs_price(p.kind, *p.args()))
    rows = []
    for key, fn in METHODS.items():
        est, se, _ = fn(p.kind, *p.args(), p.n, seed=p.seed)
        rows.append({"method": key, "label": METHOD_LABELS[key], "price": est, "se": se,
                     "error": abs(est - exact)})
    base = rows[0]["se"]
    for row in rows:
        row["gain"] = (base / row["se"]) ** 2 if row["se"] > 0 else 1.0
    return {"n": p.n, "exact": exact, "rows": rows}


@app.post("/api/distribution")
def distribution(p: SimParams) -> dict:
    S_T = simulate_terminal_prices(*_sim_args(p), min(p.n, 200_000), seed=p.seed)
    hi = float(np.quantile(S_T, 0.995))
    lo = float(S_T.min())
    counts, edges = np.histogram(S_T[S_T <= hi], bins=60, range=(lo, hi), density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    grid = np.linspace(lo, hi, 200)
    return {
        "hist": {"x": centers.tolist(), "y": counts.tolist(), "width": float(edges[1] - edges[0])},
        "density": {"x": grid.tolist(), "y": terminal_density(grid, *_sim_args(p)).tolist()},
        "strike": p.K,
        "forward": p.S0 * float(np.exp(p.r * p.T)),
        "sample_mean": float(S_T.mean()),
    }


@app.post("/api/payoff")
def payoff_curve(p: OptionParams) -> dict:
    spots = np.linspace(0.5 * p.K, 1.5 * p.K, 120)
    return {
        "spots": spots.tolist(),
        "payoff": payoff(p.kind, spots, p.K).tolist(),
        "value": np.asarray(bs_price(p.kind, spots, p.K, p.T, p.r, p.sigma)).tolist(),
        "spot": p.S0,
        "price": float(bs_price(p.kind, *p.args())),
    }


@app.post("/api/convergence")
def convergence(p: ConvergenceParams) -> dict:
    ns = np.logspace(2, 5, 7).astype(int)
    res = convergence_rmse(p.kind, *p.args(), ns=ns, reps=p.reps, seed0=p.seed)
    return {
        "ns": ns.tolist(),
        "series": [
            {"method": key, "label": METHOD_LABELS[key], "rmse": res[key]["rmse"].tolist(),
             "slope": res[key]["slope"]}
            for key in METHODS
        ],
        "reps": p.reps,
    }


def _sim_args(p: OptionParams) -> tuple[float, float, float, float]:
    return p.S0, p.T, p.r, p.sigma


# --------------------------------------------------------------------- static web app
if WEB_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")
