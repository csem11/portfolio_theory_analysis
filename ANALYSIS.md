# Portfolio Construction & Efficient Frontier Analysis

*Having spent time at an organization managing individual accounts at scale — and grinding through the CFA curriculum — I've seen firsthand how much the finance industry obsesses over portfolio construction, and had the risk-return tradeoff drilled into me more times than I can count. That, combined with the growing "just buy the S&P 500" school of thought, made me curious to do a proper sanity check: how much does diversification actually matter, and is there any real benefit to the more sophisticated optimization approaches? This project is that baseline.*

*Yes...I leveraged AI to help write this code. However, the project design and analytical approach are my own (you can tell from the simplicity). The implementation uses standard libraries and portfolio theory concepts I work with regularly, informed by both academic study and professional exposure to quantitative finance.*

---

## Executive Summary

This project tests whether mean-variance portfolio optimization actually works in practice. Using S&P 500 stock data, portfolios were built and optimized on 2019–2021 data, then evaluated on 2022–2023 — a deliberately different market environment. The short answer: optimization looks great in training and falls apart in testing, and simply splitting your money equally across stocks is surprisingly hard to beat.

---

## Key Findings

- **Diversification benefits cap around 25–30 stocks.** Adding more holdings beyond that point produces diminishing returns — the covariance structure stops changing meaningfully and equal-weight portfolios become harder to improve upon.
- **Optimization wins in training but struggles in testing.** Portfolios that looked optimal in training performed no better than simple rules once the market environment changed.
- **Simple rules are competitive.** Equal-weight (just divide money evenly) was the most consistent strategy in the test period. Not because it's theoretically better, but because it doesn't rely on estimates that go stale.
- **The market changed dramatically between windows.** The S&P 500 went from +20.3% return / 12.3% volatility (2019–2021) to +1.9% return / 19.5% volatility (2022–2023). Strategies built for one environment didn't travel well to the other.

---

## Business Problem

The Markowitz framework promises to find the best possible mix of stocks for a given level of risk. The catch is that it requires forecasts of future returns and how stocks move together — and those forecasts are based on historical data that may not reflect what's coming next.

This analysis asks two practical questions:
1. How many stocks do you actually need before adding more doesn't help?
2. Does optimization reliably beat just splitting money equally, once you're out of the training period?

---

## Methodology

### Data & Setup

S&P 500 daily price data was used to build random portfolios at five different sizes: 10, 15, 20, 25, and 30 holdings. For each size, 80 independent random portfolios were tested — enough to average out the luck of any one particular group of stocks.

### Train/Test Split

| Window | Period | Market |
|--------|--------|--------|
| Train | Jan 2019 – Dec 2021 | Bull market, low volatility |
| Test | Jan 2022 – Dec 2023 | Rate hikes, elevated volatility |

Portfolios were built using only the training data, then frozen and measured on the test period.

### Three Strategies

| Strategy | What it does |
|----------|-------------|
| Equal-weight (1/N) | Splits money evenly across all stocks — no math required |
| Random-weight | Random allocation that still sums to 100% |
| Max-Sharpe | Finds the weights that gave the best return-per-unit-of-risk in training |

---

## Diversification Analysis

The main finding here is clean: **diversification benefits plateau.** Going from 10 to 20 stocks reduces portfolio volatility meaningfully. Going from 20 to 30 still helps, but less so — and by 25–30 holdings, all three strategies are clustered together on the risk-return chart.

This shows up clearly in training. As N increases, the gap between equal-weight and optimized portfolios shrinks. By N=30, the optimizer has less room to do anything meaningfully different from just splitting money evenly — the stocks are diversified enough that concentrated bets don't move the needle much.

In testing, all strategies performed worse across the board and the differences between them compressed further. The main takeaway isn't that optimization failed catastrophically — it's that it stopped adding reliable value.

---

## Efficient Frontier

The efficient frontier maps out every possible risk-return combination for a given set of stocks, with the optimized portfolios sitting on the upper edge.

In training, this looks exactly as theory predicts: the frontier curves nicely above the cloud of random portfolios, and the max-Sharpe portfolio sits at the highest point. The min-variance portfolio (lowest risk) anchors the left end of the curve.

In testing, the frontier collapses. The same weights applied to the 2022–2023 data no longer sit above the random cloud — they're mixed in with it or below it. The max-Sharpe portfolio in particular drifts significantly, since it was concentrated in the 2019–2021 winners that underperformed in the rate-hike environment.

The min-variance portfolio held up better than max-Sharpe. Since it focuses on minimizing how stocks move together (rather than chasing past returns), it was less exposed to the return estimates going wrong.
