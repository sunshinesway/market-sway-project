# 000 — Market Sway: project spec

| | |
|---|---|
| **Status** | Approved (2026-12-09) |
| **Owner** | Cheyenne Swasey (CS) |
| **Last updated** | 2026-12-09 |

This is the top-level spec. It sets purpose, scope, vocabulary and the rules every
feature must follow. Feature specs (`001-…`, `002-…`) add detail and must not
contradict it; if one needs to, this file changes first.

Each rule has an ID (`R-…`) so tests can point back to it, e.g.
`# Spec: R-HOLD-1`.

---

## 1. Purpose

A portfolio performance and risk tracker, built as a portfolio project for
**fintech roles: backend first, also full-stack and data engineering.**

It should show what fintech teams care about:

- **Correct money math:** exact decimals, clearly defined formulas, results checked against hand-computed examples.
- **Trustworthy data:** an auditable transaction history, a repeatable price pipeline, and an as-of date on every number.
- **A clean API** with documentation, and a usable React + TypeScript dashboard.

## 2. Users

- **v1:** a single user.
- **Later:** multiple users, each with a login.
- **R-USER-1:** Every portfolio belongs to a user from v1 onward. v1 has one
  seeded user, so multi-user support later means adding logins, not
  restructuring data.

## 3. Questions the product answers

1. **Contribution:** how much did each holding add to or take from the portfolio's return over a chosen period?
2. **Risk:** how risky is the whole portfolio, and how risky is each holding?
3. *(Post-v1)* **Target-mix drift:** the user sets target allocations or limits (e.g. 60/40, no single stock above 20%); the app shows the drift and the trades that would restore the targets. It is rule-based and **never** gives investment advice.

## 4. Scope

| v1 | Post-v1 (planned) | Out of scope |
|---|---|---|
| Stocks and ETFs, USD only | Target-mix drift (early) | Multiple currencies |
| Transactions imported from CSV | Automatic import from an aggregator (Plaid Investments or SnapTrade, to evaluate) | Crypto |
| Cash balance tracking | Stock splits | Tax lots and cost basis |
| Return, contribution and risk metrics | Fees and commissions | Intraday or real-time prices |
| API with docs; React + TypeScript dashboard | Options and bonds (bond benchmarks) | |
| Public read-only demo with made-up data | Logins and multiple users | |
| | Remaining risk measures (e.g. max drawdown) | |
| | Data-quality review: accept or reject warnings | |

**Known v1 limitations** (document in the README):
- A stock split makes a holding look like it crashed, because prices are split-adjusted and transaction quantities aren't.
- Fees aren't recorded.

## 5. Vocabulary

| Term | Meaning |
|---|---|
| **Instrument** | A tradable security (stock or ETF), identified by a case-insensitive symbol. |
| **Transaction** | One dated event in a portfolio: `buy`, `sell`, `dividend`, `deposit`, `withdrawal`. |
| **Position / holding** | The quantity of one instrument held on a date. |
| **Cash balance** | The portfolio's uninvested cash on a date. |
| **Portfolio value** | Sum of position values plus the cash balance (R-VAL-2). |
| **External cash flow** | Money entering or leaving the portfolio: deposits and withdrawals only. |
| **Trading day** | A day the market published a closing price. |
| **Close** | The day's closing price, adjusted for splits but **not** for dividends. Used for valuation. |
| **Adjusted close** | Close also adjusted for dividends. Stored for reference; not used for valuation. |
| **As-of date** | The date a number is valid for: the latest price date used to compute it. |
| **Benchmark** | The instrument a holding or portfolio is compared against (R-BENCH). |
| **TWR** | Time-weighted return: how the *investments* performed, independent of deposit and withdrawal timing. |
| **MWR** | Money-weighted return (IRR): how the *investor* did, including the timing of their deposits and withdrawals. |
| **Contribution** | One holding's share of the portfolio's return over a period. |
| **Volatility** | Annualized standard deviation of daily returns. |
| **Beta** | Sensitivity of a return series to its benchmark's returns. |
| **Risk contribution** | One holding's share of the portfolio's total volatility. |

## 6. Rules

Formulas for contribution and the risk measures belong to the metrics feature
spec. The rules here are the ones every feature depends on.

### Holdings
- **R-HOLD-1:** A position on date *D* = sum of `buy` quantities − sum of `sell` quantities with `txn_date ≤ D`. The order transactions arrive in has no effect.
- **R-HOLD-2:** A position with quantity 0 is excluded from *current* holdings, but kept in history, so it still counts in any period when it was held.
- **R-HOLD-3:** `dividend`, `deposit` and `withdrawal` never change quantities.

### Cash
- **R-CASH-1:** Cash on date *D* = deposits − withdrawals − buy amounts + sell amounts + dividend amounts, over transactions with `txn_date ≤ D`.
- **R-CASH-2:** Reinvested dividends are a `dividend` followed by an ordinary `buy`; no special type.
- **R-CASH-3:** Negative cash is allowed, never rejected. It is reported as a **data-quality warning** (most likely a missing deposit), with the date it first went negative.

### Prices and valuation
- **R-PRICE-1:** The price of an instrument on date *D* is its most recent `close` on or before *D*, for that instrument only.
- **R-PRICE-2:** `close` stores the split-adjusted, dividend-unadjusted close; `adjusted_close` stores the dividend-adjusted close. *(Change from current ingestion, which stores the adjusted close in `close`. Existing prices must be re-imported.)*
- **R-PRICE-3:** Prices are imported from each instrument's first transaction date onward. Benchmarks are imported from the earliest transaction date of any portfolio.
- **R-VAL-1:** Position value = quantity × price (R-PRICE-1).
- **R-VAL-2:** Portfolio value = sum of position values + cash balance.

### Returns
- **R-RET-1:** Only deposits and withdrawals are external cash flows. Buys, sells and dividends move value *inside* the portfolio.
- **R-RET-2:** TWR links daily returns, `r_t = (V_t − F_t) / V_{t−1} − 1`, where `F_t` is net external flow on day *t* (flows assumed at end of day). Period TWR = ∏(1 + r_t) − 1.
- **R-RET-3:** MWR is the annualized internal rate of return of the period's starting value, its dated external flows, and its ending value.
- **R-RET-4:** Dividends count toward return because they arrive as cash in the portfolio (total return), and toward the contribution of the holding that paid them.
- **R-RET-5:** Annualization uses 252 trading days per year.

### Risk
- **R-RISK-1:** v1 measures, for each holding and for the portfolio: volatility, beta against the benchmark, and risk contribution.
- **R-BENCH-1:** Every instrument has a benchmark chosen by asset class. Stocks and stock ETFs use **SPY**; the portfolio uses **SPY**. Bonds will use a bond index ETF (post-v1). Benchmarks are imported like any instrument.

### Periods
- **R-PER-1:** Preset periods: 1M, 3M, YTD, 1Y, and since inception (first transaction). Any custom start and end date is also allowed.

### Money and precision
- **R-MONEY-1:** Money and quantities are exact decimals end to end: `NUMERIC` in Postgres, `Decimal` in Python, strings in the API. Never binary floats.
- **R-MONEY-2:** Returns and risk statistics (ratios, not money) may use floating point.

### Freshness
- **R-FRESH-1:** Every metric and screen shows its as-of date.
- **R-FRESH-2:** Prices are imported once a day after the market closes. Every run, including failures, is recorded in `ingestion_runs`, and the latest failure is visible to the user.

### Import
- **R-IMP-1:** v1 imports transactions from CSV. Re-importing the same file creates no duplicates.
- **R-IMP-2:** Import sources (CSV now, an aggregator later) plug into one shared import process, so adding a source doesn't change the rest of the app.

## 7. Architecture and technology

| Layer | Choice |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy |
| Data / metrics | pandas, NumPy |
| Database | PostgreSQL 16 |
| Frontend | React + TypeScript |
| Local run | `docker compose up` brings up the whole app |
| Tests | pytest with a separate Postgres test database; frontend tests TBD |
| CI | GitHub Actions on every push and PR |

**Decision: keep Python for the backend** *(approved 2026-12-09).*
The metrics need NumPy and pandas; Python + FastAPI is common in fintech and in
data engineering; and the existing data layer is tested. TypeScript on the frontend
covers a second typed language.

## 8. Demo and deployment

- **R-DEMO-1:** A made-up demo portfolio, loaded by one command, covers every transaction type, including a reinvested dividend and a negative-cash gap.
- **R-DEMO-2:** The public demo is read-only, contains only demo data, and resets itself. It needs no login in v1.
- **R-DEMO-3:** Real user data never goes to the public deployment.
- The hosting provider (free tiers only) is chosen in a later deployment spec.

## 9. Definition of done (v1)

- Every rule in this spec and in the feature specs has at least one test that refers to it.
- CI is green.
- The README has setup steps, an architecture diagram, screenshots and the known limitations.
- The demo starts with one command, locally and at the public URL.

## 10. Open questions

1. **No price yet:** what should valuation do for a date before an instrument's first price: leave it out and warn, or fail?
2. **Minimum history:** how many trading days are needed before showing volatility or beta (e.g. 60), and what is shown below that?
3. **Risk-free rate:** use 0, or a published Treasury bill rate? It only matters if Sharpe ratio comes back.
4. **CSV format:** our own simple format, or a specific broker's export?
5. **Flow timing:** confirm the end-of-day assumption for deposits and withdrawals in TWR (R-RET-2).

## 11. Feature specs (planned order)

| # | Spec | Covers | Code written by |
|---|---|---|---|
| 011 | Alembic migrations and portfolio owners (before 001's code) | R-USER-1, schema changes | Claude |
| 001 | Holdings and cash | R-HOLD, R-CASH | CS |
| 002 | Prices and valuation | R-PRICE, R-VAL, re-import of prices | Mixed |
| 003 | Price ingestion | R-FRESH, scheduling, failures | Claude |
| 004 | CI | GitHub Actions | Claude |
| 005 | CSV import | R-IMP | Mixed |
| 006 | Returns and contribution | R-RET | CS |
| 007 | Risk | R-RISK, R-BENCH | CS |
| 008 | API | Endpoints, docs | Mixed |
| 009 | Dashboard | React + TypeScript | Mixed |
| 010 | Demo and deployment | R-DEMO | Claude |

## Decision log

| Date | Decision |
|---|---|
| 2026-12-09 | Single user in v1; portfolios owned by a user from the start (R-USER-1). |
| 2026-12-09 | Recommendations become rule-based target-mix drift, post-v1; never advice. |
| 2026-12-09 | SimpleFIN rejected: no share-level data. CSV for v1. |
| 2026-12-09 | Splits, fees, options and bonds moved to post-v1. |
| 2026-12-09 | Valuation uses split-adjusted, dividend-unadjusted close; dividends are cash (R-PRICE-2, R-RET-4). |
| 2026-12-09 | Cash is tracked; negative cash is a warning, not an error (R-CASH-3). |
| 2026-12-09 | Both TWR and MWR; preset and custom periods. |
| 2026-12-09 | v1 risk measures: volatility, beta vs SPY, risk contribution. |
| 2026-12-09 | Prices imported from the first transaction date. |
| 2026-12-09 | React + TypeScript frontend; public read-only demo with made-up data. |
| 2026-12-09 | Python + FastAPI kept for the backend. |
| 2026-12-09 | Spec approved by CS. |
| 2026-12-09 | Schema changes go through Alembic (spec 011, which also adds portfolio owners). |
| 2026-12-09 | Post-v1: data-quality review of all warnings; rejecting excludes a transaction, never deletes it. |
