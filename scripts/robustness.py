"""Robustness grid: does MC (control variate) agree with Black-Scholes across parameters?

z = (price_MC - price_BS) / SE should behave like a standard normal: |z| < 3 almost always.
Run from the project root:  python scripts/robustness.py
"""

import itertools
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from optionpricing import bs_price, mc_price_control_variate

S0, R, N = 100.0, 0.03, 1_000_000
STRIKES = [80.0, 100.0, 120.0]
MATURITIES = [0.25, 1.0, 3.0]
SIGMAS = [0.1, 0.2, 0.4]

rows = []
for i, (kind, K, T, sigma) in enumerate(itertools.product(["call", "put"], STRIKES, MATURITIES, SIGMAS)):
    exact = bs_price(kind, S0, K, T, R, sigma)
    price, se, (lo, hi) = mc_price_control_variate(kind, S0, K, T, R, sigma, N, seed=i)
    # Degenerate: price ~ 0 (payoff non-zero on a handful of paths) or SE ~ 0 relative to the
    # price (payoff almost linear in S_T). The empirical SE is unreliable there, not the price.
    degenerate = exact < 1e-4 or se / exact < 1e-5
    rows.append((kind, K, T, sigma, exact, price, se, (price - exact) / se, lo <= exact <= hi, degenerate))

valid = [row for row in rows if not row[9]]
z = np.array([row[7] for row in valid])
inside = np.mean([row[8] for row in valid])
print(f"{len(rows)} cases, {len(rows) - len(valid)} degenerate (excluded from statistics)")
print(f"{len(valid)} valid cases | max |z| = {np.abs(z).max():.2f} | mean z = {z.mean():+.2f} | "
      f"std of z = {z.std():.2f} (expected 1) | BS inside 95% CI: {inside:.0%} (expected ~95%)")

md = ["| type | K | T | σ | BS | MC | SE | z | CI contains BS |", "|---|---|---|---|---|---|---|---|---|"]
for kind, K, T, sigma, exact, price, se, zi, ok, degen in rows:
    flag = "degenerate" if degen else ("yes" if ok else "no")
    md.append(f"| {kind} | {K:.0f} | {T} | {sigma} | {exact:.4f} | {price:.4f} | {se:.4f} | {zi:+.2f} | {flag} |")
Path("reports").mkdir(exist_ok=True)
Path("reports/robustness_table.md").write_text("\n".join(md) + "\n")

# Figure 1: BS curve vs MC points with 95% CI as a function of the spot (+ residuals panel)
spots = np.linspace(70, 130, 13)
fine = np.linspace(70, 130, 200)
mc = [mc_price_control_variate("call", s, 100.0, 1.0, R, 0.2, 200_000, seed=int(s)) for s in spots]
bs_at_spots = bs_price("call", spots, 100.0, 1.0, R, 0.2)
fig, (ax, ax2) = plt.subplots(2, 1, figsize=(8, 6.5), sharex=True, height_ratios=[3, 1.4])
ax.plot(fine, bs_price("call", fine, 100.0, 1.0, R, 0.2), color="#4c78a8", lw=2, label="Black-Scholes (exact)")
ax.plot(spots, [m[0] for m in mc], "o", color="#f58518", label="Monte Carlo (control variate)")
ax.set_ylabel("Call price")
ax.set_title("European call (K=100, T=1, σ=20%): closed form vs simulation")
ax.grid(True, alpha=0.25)
ax.legend()
resid = np.array([m[0] for m in mc]) - bs_at_spots
ax2.axhline(0, color="#4c78a8", lw=1.5)
ax2.errorbar(spots, resid, yerr=[1.96 * m[1] for m in mc], fmt="o", color="#f58518", capsize=3)
ax2.set_xlabel("Spot price S₀")
ax2.set_ylabel("MC − BS\n(95% CI)")
ax2.grid(True, alpha=0.25)
fig.savefig("reports/figures/price_vs_spot.png", dpi=200, bbox_inches="tight")

# Figure 2: z-scores should look like N(0, 1)
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.hist(z, bins=14, density=True, color="#54a24b", alpha=0.8, label="observed z-scores")
xs = np.linspace(-4, 4, 200)
ax.plot(xs, np.exp(-xs**2 / 2) / np.sqrt(2 * np.pi), "k--", label="theoretical N(0, 1)")
ax.set_xlabel("z = (MC − BS) / SE")
ax.set_title(f"Standardised gap over {len(valid)} non-degenerate configurations")
ax.legend()
fig.savefig("reports/figures/zscores.png", dpi=200, bbox_inches="tight")
print("figures and table written to reports/")
