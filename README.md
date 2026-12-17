# Option Pricing: Black-Scholes vs Monte Carlo

[![CI](https://github.com/Othman-Asloun/option-pricing-bs-vs-mc/actions/workflows/ci.yml/badge.svg)](https://github.com/Othman-Asloun/option-pricing-bs-vs-mc/actions/workflows/ci.yml)

Pricing of European options by **closed-form formula** (Black-Scholes) and by **Monte Carlo
simulation**, with a quantitative study of the convergence and of the gap to the analytical
price, and three variance-reduction schemes.

**Live demo:** https://pricing-lab-asloun.fly.dev (the first visit after a quiet period takes a few seconds: the machine sleeps when idle)

Stack: Python · NumPy · SciPy · FastAPI · vanilla HTML/CSS/JS (SVG charts) · pytest · ruff · GitHub Actions

## Interactive app

A FastAPI service computes the prices; a dependency-free HTML/CSS/JS front end (hand-written SVG
charts, light and dark themes, responsive) lets you change any parameter and watch the price, the
confidence interval, the distribution, the variance reduction and the convergence update live.

```bash
pip install -e ".[app]"
uvicorn optionpricing.api:app --reload      # then open http://localhost:8000
```

Interactive API docs (OpenAPI) are served at `/docs`. Input is validated (bounds on N, σ, T, ...) so
no request can exhaust the server.

## The problem

Under the risk-neutral measure Q, the price of a European option is the discounted expected payoff:

```
Price = e^{-rT} · E^Q[ payoff(S_T) ],     call: max(S_T - K, 0)     put: max(K - S_T, 0)
S_T   = S_0 · exp( (r - σ²/2) T + σ √T Z ),   Z ~ N(0, 1)
```

Black-Scholes evaluates this expectation exactly; Monte Carlo estimates it by averaging
simulated payoffs. Since the exact answer is known here, the Monte Carlo error can be measured
precisely, which is the standard way to validate a numerical pricer before using it on products
that have no closed form.

## Key results

Call, S₀ = K = 100, T = 1, r = 5 %, σ = 20 %. Exact Black-Scholes price: **10.450584**.

### 1. Convergence follows the 1/√N law

![convergence](reports/figures/convergence.png)

Measured log-log slopes (100 independent runs per N): **−0.499** (standard), **−0.500**
(antithetic), **−0.501** (control variate). Theory: −0.5. Dividing the error by 10 costs 100×
more simulations, which motivates variance reduction.

### 2. Variance reduction at equal cost (N = 10⁶ payoffs)

| Estimator | Price | Std. error | Variance gain |
|---|---|---|---|
| Plain Monte Carlo | 10.4532 | 0.0147 | 1× |
| Antithetic variates | 10.4565 | 0.0104 | 2.0× |
| Control variate (S_T) | 10.4506 | 0.0056 | **6.9×** |

The control-variate gain matches theory, 1 / (1 − ρ²) with ρ = 0.924 the correlation between
the call payoff and S_T, to four digits (6.878 measured vs 6.878 predicted).

### 3. Agreement across 54 configurations

Strikes {80, 100, 120} × maturities {0.25, 1, 3} × volatilities {10, 20, 40 %}, calls and puts
([full table](reports/robustness_table.md)). On the 51 non-degenerate cases the standardised gap
z = (MC − BS) / SE has mean +0.01 and standard deviation 0.92 (expected 0 and 1), and the 95 %
confidence interval contains the exact price in 96 % of cases (expected 95 %).

![price vs spot](reports/figures/price_vs_spot.png)

**Limitation, documented rather than hidden.** 3 cases are flagged *degenerate*: a put worth
≈ 2·10⁻⁶ (payoff non-zero on a handful of paths) and deep in-the-money calls almost linear in
S_T, where the control variate is nearly perfect. In both, the *price* is accurate (relative
bias ~10⁻⁹) but the empirical standard error is unreliable, which inflates z-scores. A rare-event
technique (importance sampling) would be the proper treatment.

## Project layout

```
src/optionpricing/
  black_scholes.py   closed-form call/put (vectorised, dividend yield q)
  monte_carlo.py     plain, antithetic and control-variate estimators
  analysis.py        convergence study and density helpers
  api.py             FastAPI service + static front end
web/
  index.html         page
  assets/styles.css  design system (dark/light themes)
  assets/charts.js   dependency-free SVG chart library
  assets/app.js      state, API client, rendering
tests/               40 tests: pricing, estimators, HTTP API
scripts/             convergence study and robustness grid (generate reports/)
reports/             generated figures and tables
.github/workflows/   CI: ruff + pytest on Python 3.10 and 3.12
```

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app,reports]"
pytest -q
python scripts/convergence.py
python scripts/robustness.py
uvicorn optionpricing.api:app --reload
```

### With Docker

```bash
docker compose up --build        # then open http://localhost:8000
# older / Homebrew installs expose Compose as a standalone binary: docker-compose up --build
```

The image is built from the [Dockerfile](Dockerfile): slim Python 3.12, non-root user, health
check on `/api/health`. CI builds it and probes the running container on every push.

```python
from optionpricing import bs_call, mc_price_control_variate

bs_call(100, 100, 1.0, 0.05, 0.2)                                   # 10.4506
price, se, ci = mc_price_control_variate("call", 100, 100, 1.0, 0.05, 0.2, n=1_000_000, seed=42)
```

## Design choices

- **Exact simulation of S_T** (no time discretisation): the terminal law is known, so there is no
  discretisation bias and the only error is statistical.
- **Every estimator returns (price, standard error, 95 % CI)**: a Monte Carlo price without its
  error is not usable.
- **Fixed seeds**: all figures and tests are reproducible.
- **Standard error on i.i.d. units**: for antithetic variates the unit is the pair average, since
  the two members of a pair are correlated.

## Possible extensions

Greeks (pathwise / likelihood ratio), quasi-Monte Carlo (Sobol), path-dependent payoffs (Asian,
barrier) where no closed form exists, stochastic volatility (Heston), importance sampling for
deep out-of-the-money options.
