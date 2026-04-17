from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from scipy.optimize import minimize


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
TICKER_INVENTORY_PATH = DATA_DIR / "ticker_inventory.json"
PRICE_DATA_DIR = DATA_DIR / "sp500_daily"


def _load_ticker_inventory() -> set[str]:
    if not TICKER_INVENTORY_PATH.is_file():
        raise FileNotFoundError(
            f"Ticker inventory not found at {TICKER_INVENTORY_PATH}."
        )

    payload = json.loads(TICKER_INVENTORY_PATH.read_text(encoding="utf-8"))
    return {str(ticker).strip().upper() for ticker in payload.get("tickers", [])}


def _normalize_ticker(ticker: str) -> str:
    normalized = str(ticker).strip().upper()
    if not normalized:
        raise ValueError("Ticker must be a non-empty string.")
    return normalized


class Stock:
    def __init__(self, ticker: str) -> None:
        self.ticker = _normalize_ticker(ticker)
        self._valid_tickers = _load_ticker_inventory()
        if self.ticker not in self._valid_tickers:
            raise ValueError(f"{self.ticker} is not present in the ticker inventory.")

        self.price_data = self._load_price_data()
        self.returns = self._load_returns()

    def _load_price_data(self) -> pd.DataFrame:
        path = PRICE_DATA_DIR / f"{self.ticker}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"Price data not found for ticker {self.ticker}: {path}")

        price_data = pd.read_csv(path, index_col="Date", parse_dates=["Date"])
        # Normalize to calendar date index for simpler date-based analysis/slicing.
        price_data.index = (
            pd.to_datetime(price_data.index, utc=True).tz_convert(None).normalize()
        )
        price_data.sort_index(inplace=True)
        return price_data

    def _load_returns(self) -> pd.Series:
        if "Return" in self.price_data.columns:
            return self.price_data["Return"].dropna().rename("returns")
        return self.price_data["Close"].pct_change().dropna().rename("returns")

    def volatility(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
        window_days: int = 252,
    ) -> float:
        """Calculate volatility over specified period."""
        returns_subset = self._filter_returns(start_date, end_date)
        return float(returns_subset.std() * np.sqrt(window_days))

    def _filter_returns(
        self,
        start_date: str | pd.Timestamp | None,
        end_date: str | pd.Timestamp | None,
    ) -> pd.Series:
        """Helper method for optional date filtering on returns."""
        returns_subset = self.returns
        index_tz = returns_subset.index.tz

        def _align_to_index_tz(value: str | pd.Timestamp) -> pd.Timestamp:
            timestamp = pd.to_datetime(value)
            if index_tz is None:
                if timestamp.tzinfo is not None:
                    return timestamp.tz_localize(None)
                return timestamp

            if timestamp.tzinfo is None:
                return timestamp.tz_localize(index_tz)
            return timestamp.tz_convert(index_tz)

        if start_date is not None:
            returns_subset = returns_subset.loc[_align_to_index_tz(start_date) :]
        if end_date is not None:
            returns_subset = returns_subset.loc[: _align_to_index_tz(end_date)]
        return returns_subset

    def get_return_series(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        """Return stock returns over an optional date range."""
        return self._filter_returns(start_date, end_date)


class Portfolio:
    def __init__(self, tickers: list[str], weights: list[float] | None = None) -> None:
        if not tickers:
            raise ValueError("Portfolio requires at least one ticker.")

        self.tickers = [_normalize_ticker(ticker) for ticker in tickers]
        self._valid_tickers = _load_ticker_inventory()
        invalid_tickers = [
            ticker for ticker in self.tickers if ticker not in self._valid_tickers
        ]
        if invalid_tickers:
            invalid_str = ", ".join(invalid_tickers)
            raise ValueError(f"Invalid ticker(s) in portfolio: {invalid_str}")

        self.weights = self._normalize_weights(weights)
        self.stocks = [Stock(ticker) for ticker in self.tickers]

    def _normalize_weights(self, weights: list[float] | None) -> list[float]:
        if weights is None:
            equal_weight = 1.0 / len(self.tickers)
            return [equal_weight] * len(self.tickers)

        if len(weights) != len(self.tickers):
            raise ValueError("Weights must have the same length as tickers.")

        normalized_weights = [float(weight) for weight in weights]
        total_weight = sum(normalized_weights)
        if total_weight == 0:
            raise ValueError("Weights must sum to a non-zero value.")

        return [weight / total_weight for weight in normalized_weights]

    def _aligned_returns_frame(
        self,
        start_date: str | pd.Timestamp | None,
        end_date: str | pd.Timestamp | None,
    ) -> pd.DataFrame:
        """Daily returns matrix (columns = tickers) with inner-joined dates."""
        returns_df = pd.concat(
            [
                stock.get_return_series(start_date=start_date, end_date=end_date).rename(
                    stock.ticker
                )
                for stock in self.stocks
            ],
            axis=1,
            join="inner",
        ).dropna()
        if returns_df.empty:
            raise ValueError("No overlapping return data among stocks in the given period.")
        return returns_df

    def get_portfolio_returns(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
    ) -> pd.Series:
        """Compute daily portfolio weighted returns indexed by date."""
        returns_df = self._aligned_returns_frame(start_date, end_date)
        w = pd.Series(self.weights, index=[stock.ticker for stock in self.stocks])
        portfolio_returns = returns_df @ w
        portfolio_returns.name = "PortfolioReturn"
        return portfolio_returns

    def get_portfolio_variance(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
    ) -> float:
        """Compute variance of daily portfolio returns over selected period."""
        returns_df = self._aligned_returns_frame(start_date, end_date)
        w = pd.Series(self.weights, index=[stock.ticker for stock in self.stocks])
        cov_matrix = returns_df.cov()
        return float(w @ cov_matrix @ w)

    def get_portfolio_volatility(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
        window_days: int = 252,
    ) -> float:
        """Compute annualized volatility from daily portfolio return variance."""
        var = self.get_portfolio_variance(start_date=start_date, end_date=end_date)
        return float(np.sqrt(var) * np.sqrt(window_days))

    def get_expected_annualized_return(
        self,
        start_date: str | pd.Timestamp | None = None,
        end_date: str | pd.Timestamp | None = None,
        window_days: int = 252,
    ) -> float:
        """Annualized expected return from mean daily portfolio return."""
        portfolio_returns = self.get_portfolio_returns(
            start_date=start_date, end_date=end_date
        )
        return float(portfolio_returns.mean() * window_days)

    def optimize(
        self,
        train_start: str | pd.Timestamp,
        train_end: str | pd.Timestamp,
        test_start: str | pd.Timestamp,
        test_end: str | pd.Timestamp,
        *,
        objective: Literal["max_sharpe", "min_variance", "max_quadratic_utility"] = "max_sharpe",
        risk_aversion: float = 1.0,
        risk_free_rate_annual: float = 0.0,
        window_days: int = 252,
    ) -> dict[str, object]:
        """
        Mean–variance weights from this universe using the train window; metrics
        on train and test.

        Estimates μ and Σ from overlapping daily returns on ``train_start``–
        ``train_end``, then optimizes long-only weights (sum to 1):

        - ``max_sharpe``: maximize (annual excess return) / (annual volatility).
        - ``min_variance``: minimize annualized variance (minimum-variance).
        - ``max_quadratic_utility``: maximize ``w'μ - (risk_aversion/2) w'Σ w``.

        Returns a dict with optimal ``weights``, ``tickers``, train/test metrics,
        ``optimized_portfolio`` (a new ``Portfolio`` with those weights), and
        SciPy ``optimization_message`` / ``optimization_success``.
        """
        if risk_aversion <= 0 and objective == "max_quadratic_utility":
            raise ValueError("risk_aversion must be positive for max_quadratic_utility.")

        train_df = self._aligned_returns_frame(train_start, train_end)
        mu_daily = train_df.mean().to_numpy(dtype=float)
        cov_daily = train_df.cov().to_numpy(dtype=float)
        n = len(self.tickers)
        mu_ann = mu_daily * window_days
        cov_ann = cov_daily * window_days

        bounds = tuple((0.0, 1.0) for _ in range(n))
        cons = {"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)}
        w0 = np.full(n, 1.0 / n, dtype=float)

        if objective == "min_variance":

            def obj(w: np.ndarray) -> float:
                return float(w @ cov_ann @ w)

            res = minimize(
                obj,
                w0,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
                options={"maxiter": 500, "ftol": 1e-12},
            )
        elif objective == "max_sharpe":

            def neg_sharpe(w: np.ndarray) -> float:
                excess = float(w @ mu_ann - risk_free_rate_annual)
                vol = float(np.sqrt(max(w @ cov_ann @ w, 1e-18)))
                return -excess / vol

            res = minimize(
                neg_sharpe,
                w0,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
                options={"maxiter": 500, "ftol": 1e-12},
            )
        elif objective == "max_quadratic_utility":

            def neg_utility(w: np.ndarray) -> float:
                ret = float(w @ mu_ann)
                risk = float(w @ cov_ann @ w)
                return -float(ret - 0.5 * risk_aversion * risk)

            res = minimize(
                neg_utility,
                w0,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
                options={"maxiter": 500, "ftol": 1e-12},
            )
        else:
            raise ValueError(f"Unknown objective: {objective!r}")

        if not res.success:
            raise RuntimeError(
                f"Portfolio optimization did not converge: {res.message} "
                f"(objective={objective!r})."
            )

        weights = [float(x) for x in res.x]
        optimized_portfolio = Portfolio(self.tickers, weights=weights)

        return {
            "tickers": list(self.tickers),
            "weights": weights,
            "objective": objective,
            "optimized_portfolio": optimized_portfolio,
            "train_expected_return": optimized_portfolio.get_expected_annualized_return(
                train_start, train_end, window_days=window_days
            ),
            "train_volatility": optimized_portfolio.get_portfolio_volatility(
                train_start, train_end, window_days=window_days
            ),
            "test_expected_return": optimized_portfolio.get_expected_annualized_return(
                test_start, test_end, window_days=window_days
            ),
            "test_volatility": optimized_portfolio.get_portfolio_volatility(
                test_start, test_end, window_days=window_days
            ),
            "optimization_message": res.message,
            "optimization_success": bool(res.success),
        }
   