"""Convergence study: RMSE of three Monte Carlo estimators vs Black-Scholes, as N grows.

For each N, the estimator is run on `REPS` independent seeds; the RMSE of
(price_MC - price_BS) is plotted on log-log axes. A 1/sqrt(N) rate is a straight line of
slope -1/2. Run from the project root:  python scripts/convergence.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from optionpricing import bs_call, mc_price, mc_price_antithetic, mc_price_control_variate

S0, K, T, R, SIGMA = 100.0, 100.0, 1.0, 0.05, 0.2
REPS = 100
NS = np.logspace(2, 6, 9).astype(int)
METHODS = {
    "Standard Monte Carlo": (mc_price, "#4c78a8"),
    "Antithetic variates": (mc_price_antithetic, "#f58518"),
    "Control variate": (mc_price_control_variate, "#54a24b"),
}

exact = bs_call(S0, K, T, R, SIGMA)
fig, ax = plt.subplots(figsize=(8, 5.5))
print(f"Exact Black-Scholes price: {exact:.6f}\n")
print(f"{'method':28s} {'slope':>8s} {'RMSE @ N=1e6':>14s}")

for j, (name, (fn, color)) in enumerate(METHODS.items()):
    rmse = []
    for i, n in enumerate(NS):
        errs = [
            fn("call", S0, K, T, R, SIGMA, int(n), seed=100_000 * j + 1000 * i + s)[0] - exact
            for s in range(REPS)
        ]
        rmse.append(np.sqrt(np.mean(np.square(errs))))
    rmse = np.array(rmse)
    slope = np.polyfit(np.log(NS), np.log(rmse), 1)[0]
    print(f"{name:28s} {slope:8.3f} {rmse[-1]:14.2e}")
    ax.loglog(NS, rmse, "o-", color=color, lw=2, label=f"{name} (slope {slope:.2f})")

ref = rmse_ref = None
ax.loglog(NS, 10 * 1.0 / np.sqrt(NS) * 1.5, "k--", lw=1, alpha=0.6, label="reference ∝ 1/√N")
ax.set_xlabel("Number of simulations N")
ax.set_ylabel("RMSE vs Black-Scholes")
ax.set_title("Monte Carlo convergence: European call (S₀=K=100, T=1, r=5%, σ=20%)")
ax.grid(True, which="both", alpha=0.25)
ax.legend()
out = Path("reports/figures/convergence.png")
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out, dpi=200, bbox_inches="tight")
print(f"\nfigure: {out}")
