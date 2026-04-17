# Portfolio Construction Analysis

A Python implementation of Modern Portfolio Theory (MPT) that constructs and evaluates the mean–variance efficient frontier using S&P 500 constituent data. Two Jupyter notebooks explore portfolio optimization stability across market regimes and holdings counts.

## Quick Start

```bash
git clone <repo-url>
cd portfolio_theory_analysis
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cd analysis
jupyter notebook
```

## Project Structure

```
portfolio_theory_analysis/
├── analysis/
│   ├── efficient_frontier.ipynb       # Frontier construction + in/out-of-sample comparison
│   └── diversification_analysis.ipynb # Holdings-count sweep (N=10–30, 80 universes each)
├── data/
│   ├── sp500_daily/                   # Per-ticker daily OHLCV + return CSVs
│   ├── sp500_index_daily.csv          # S&P 500 index daily returns (benchmark)
│   ├── sp500_constituents.csv         # S&P 500 constituent list
│   └── ticker_inventory.json          # Tickers with confirmed price data on disk
├── models.py                           # Stock and Portfolio classes + optimization engine
├── scripts/                            # Data ingestion utilities
└── requirements.txt
```

## Installation

Python 3.10+ is required.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Efficient Frontier (`analysis/efficient_frontier.ipynb`)

Constructs the mean–variance frontier for a randomly sampled 30-stock universe, then evaluates it in- and out-of-sample. Produces two figures:

1. **Side-by-side panels** — random-weight and equal-weight portfolio clouds with the frontier curve, shown for both the train window (2019–2021) and the test window (2022–2023).
2. **Train/test overlay** — the same frontier and strategy means on one chart, directly showing out-of-sample drift.

Key configuration lives in the third cell (`N_STOCKS`, `N_RANDOM_WEIGHTS`, `FRONTIER_GAMMA`, date windows). Change `N_STOCKS` or `RNG_SEED` to explore different universes.

### Diversification Analysis (`analysis/diversification_analysis.ipynb`)

Sweeps N ∈ {10, 15, 20, 25, 30} with 80 random universes per N, comparing three strategies: equal-weight, random-weight, and max-Sharpe. The key output is the **success rate chart** — the fraction of universes where optimization beats simple rules out-of-sample, as a function of holdings count.

The simulation loop is compute-heavy (~1–3 minutes). Set `N_UNIVERSES = 20` for a quick exploratory run.

## Core Abstraction: `models.py`

The `Portfolio` class handles all heavy lifting:

```python
from models import Portfolio

# Equal-weight by default
p = Portfolio(["AAPL", "MSFT", "GOOGL"])

# Compute annualized metrics over any date window
vol  = p.get_portfolio_volatility("2019-01-01", "2021-12-31")
ret  = p.get_expected_annualized_return("2019-01-01", "2021-12-31")

# Optimize: "max_sharpe" | "min_variance" | "max_quadratic_utility"
result = p.optimize(
    train_start="2019-01-01", train_end="2021-12-31",
    test_start="2022-01-01",  test_end="2023-12-31",
    objective="max_sharpe",
)
# result contains: weights, tickers, train/test return + volatility
```

The optimizer uses `scipy.optimize.minimize` (SLSQP) with long-only constraints and full investment (weights sum to 1).

## Dependencies

| Package | Purpose |
|---------|---------|
| `numpy` | Array operations, covariance matrices |
| `pandas` | Time-series loading and date-range alignment |
| `scipy` | SLSQP constrained portfolio optimizer |
| `matplotlib` | All charts |
| `seaborn` | Box plots in diversification analysis |
| `yfinance` | Price data download (scripts only) |

## Contributing

This is a personal analysis project. Feel free to fork and adapt for your own ticker universe or date windows.
