# 001: Holdings and cash

| | |
|---|---|
| **Status** | Approved (2026-12-09) |
| **Owner** | CS |
| **Code written by** | CS (holdings and cash logic); Claude (tests, seed data) |
| **Depends on** | 011 (Alembic and portfolio owners): the schema change below |
| **Implements** | R-HOLD-1–3, R-CASH-1–3 from `000-project.md` |
| **Last updated** | 2026-12-16 |

## Goal

Given a portfolio's transactions, work out what it held and how much cash it had
on any date, and flag data that doesn't add up. Every later metric (valuation,
returns, risk) is built on this.

## Rules

Rules from `000-project.md` still apply; this spec adds detail.

### Transactions
- **R-TXN-1:** Required fields by type:

  | Type | Instrument | Quantity | Price | Amount |
  |---|---|---|---|---|
  | `buy`, `sell` | required | required, > 0 | required, ≥ 0 | required, > 0 |
  | `dividend` | required | — | — | required, > 0 |
  | `deposit`, `withdrawal` | **none** | — | — | required, > 0 |

  "—" means *ignored*: the field may be empty or hold any value, and it is never
  used in any calculation (e.g. a broker export that fills in quantity for a dividend).

- **R-TXN-2:** Amounts are always positive; the type sets the direction (R-CASH-1).
  Imports convert other sign conventions to this one.
- **R-TXN-3:** A transaction that breaks R-TXN-1 is rejected with an error naming the transaction and the problem. Malformed data is a bug or a bad import, not a gap.
- **R-TXN-4:** Quantities can be fractional (e.g. reinvested dividends) and are never rounded.

### Holdings
- **R-HOLD-4:** Holdings and cash are end-of-day values: everything dated *D* is
  included, and the order of transactions within a day has no effect.
- **R-HOLD-5:** Before a portfolio's first transaction: no holdings, cash 0.
- **R-HOLD-6:** A sell larger than the position is allowed. The position goes
  negative and a warning is raised (R-DQ-3).

### Cash
- **R-CASH-4:** Changes to cash use the transaction's `amount`, never quantity × price.

### Data-quality warnings
- **R-DQ-1:** Problems in otherwise valid data are reported as warnings, never
  errors, so imported data with gaps can still be viewed. Each warning has a
  type, the date it starts, the instrument (if any), the transaction(s) that
  caused it (if any: see R-DQ-6), and a plain-English message.
- **R-DQ-2 `negative_cash`:** one warning for each stretch of days when
  end-of-day cash is below 0, giving its start date and, if cash recovered, its
  last negative day.
- **R-DQ-3 `negative_position`:** one warning for each stretch of days when a
  position is below 0, with the same dates as R-DQ-2.
- **R-DQ-4 `amount_mismatch`:** a buy or sell whose `amount` differs from
  quantity × price rounded to cents (half-up). E.g. 0.123456 × 187.33 =
  23.1270… rounds to 23.13: an amount of 23.13 is fine, 23.12 warns.
- **R-DQ-5 `dividend_not_held`:** a dividend for an instrument not held at any
  point on that date: no position at the start of the day and no buy or sell of
  it that day. A negative position counts as held (it already has its own
  warning, R-DQ-3). E.g. sold out on 06-10, dividend on 06-15: warns (normal
  when the record date was before the sale, but worth a look); sold out and
  dividend both on 06-10: no warning. *(Clarified 2026-12-16.)*
- **R-DQ-6:** Every warning has a stable ID: the same data always produces the
  same ID, so a later review step can attach to it. *(Revised 2026-12-14.)*

  | Type | ID | Transactions |
  |---|---|---|
  | `negative_cash` | `negative_cash:<start date>` | none: a balance over time, often fixed by a *missing* transaction |
  | `negative_position` | `negative_position:<symbol>:<start date>` | every transaction in that symbol on the start date (I-5) |
  | `amount_mismatch`, `dividend_not_held` | `<type>:<transaction id>` | that transaction |

  Dates are ISO (`2026-07-20`). E.g. `negative_position:AAPL:2026-06-02`.

### Output
- **R-OUT-1:** For a date *D*: the non-zero positions (instrument → quantity),
  cash, and warnings up to *D*.
- **R-OUT-2:** For a list of dates chosen by the caller (e.g. trading days for
  returns): the same result for each date.

## Interface

Module `app/holdings.py`: plain functions over a list of `app.transaction.Transaction`,
in any order, with no database access. Positions are keyed by symbol, and the
"instrument" in R-TXN-1 is the transaction's `symbol`.

```python
@dataclass(frozen=True)
class DataWarning:                     # R-DQ-1
    id: str                            # see R-DQ-6
    type: str                          # 'negative_cash' | 'negative_position' | 'amount_mismatch' | 'dividend_not_held'
    start: date
    end: date | None                   # stretches only: last negative day, or None if still negative at as_of
    symbol: str | None                 # None for negative_cash
    transaction_ids: tuple             # sorted by ID; () for negative_cash (R-DQ-6, I-5)
    message: str                       # plain English

@dataclass(frozen=True)
class HoldingsSnapshot:                # R-OUT-1
    as_of: date
    positions: dict[str, Decimal]      # non-zero only; may be negative (R-HOLD-6)
    cash: Decimal
    warnings: tuple[DataWarning, ...]  # those starting on or before as_of, in date order

class InvalidTransaction(ValueError):  # R-TXN-3
    problems: list[tuple[UUID, str]]   # (transaction id, what's wrong)

def holdings_as_of(transactions, as_of: date) -> HoldingsSnapshot
def holdings_on_dates(transactions, dates: list[date]) -> list[HoldingsSnapshot]  # R-OUT-2
```

- **I-1:** `InvalidTransaction` is raised once, listing **every** transaction that
  breaks R-TXN-1, so one run shows the whole cleanup list.
- **I-2:** A warning reflects only what is known as of the date: a stretch still
  negative at `as_of` has `end = None`.
- **I-3:** *Removed (2026-12-14).* Was: a stretch's ID uses the smallest-ID
  transaction that moved it down that day. Stretch IDs now use the start date
  (R-DQ-6), so no tie-breaker is needed.
- **I-4:** `holdings_on_dates` returns one snapshot per date, in the caller's order.
- **I-5:** A `negative_position` warning's `transaction_ids` are **all** of that
  symbol's transactions on the stretch's start date (buys and sells), sorted by
  ID. The transaction that ends a stretch is not included.
- **I-6:** A transaction needs no ID to be valid (e.g. a CSV row not saved yet);
  it is checked against R-TXN-1 like any other. *(2026-12-16.)*

## Worked example

The seed portfolio, plus the deposit it was missing and a reinvested dividend.
Expected values are worked out by hand, and become the tests.

| Date | Transaction | Amount |
|---|---|---|
| 2026-05-29 | deposit | 20,000.00 |
| 2026-06-01 | buy AAPL 25 @ 195.00 | 4,875.00 |
| 2026-06-15 | buy MSFT 15 @ 415.00 | 6,225.00 |
| 2026-07-01 | buy COST 10 @ 850.00 | 8,500.00 |
| 2026-07-20 | buy AAPL 10 @ 200.00 | 2,000.00 |
| 2026-08-10 | sell MSFT 5 @ 430.00 | 2,150.00 |
| 2026-08-25 | dividend AAPL | 8.75 |
| 2026-08-25 | buy AAPL 0.04375 @ 200.00 (reinvested) | 8.75 |

| As of | Holdings | Cash | Warnings |
|---|---|---|---|
| 2026-05-28 | none | 0.00 | none |
| 2026-05-29 | none | 20,000.00 | none |
| 2026-06-01 | AAPL 25 | 15,125.00 | none |
| 2026-07-01 | AAPL 25, MSFT 15, COST 10 | 400.00 | none |
| 2026-07-20 | AAPL 35, MSFT 15, COST 10 | **−1,600.00** | `negative_cash` from 2026-07-20 |
| 2026-08-10 | AAPL 35, MSFT 10, COST 10 | 550.00 | `negative_cash` 2026-07-20 to 2026-08-09 |
| 2026-08-25 | AAPL 35.04375, MSFT 10, COST 10 | 550.00 | (same) |

The negative stretch isn't planted: the seed's trades cost more than the deposit
until the MSFT sell.

## Edge cases (each becomes a test)

- Transactions given in any order produce the same results (R-HOLD-1).
- A position sold down to exactly 0 disappears from current holdings (R-HOLD-2),
  then reappears if bought again.
- Several transactions of the same instrument on one day.
- A deposit and a buy on the same day that leave end-of-day cash ≥ 0: no warning (R-HOLD-4).
- `dividend`, `deposit`, `withdrawal` never change quantities (R-HOLD-3).
- Cash negative, recovers, then goes negative again: two `negative_cash` warnings.
- Selling more than held: a negative position and a `negative_position` warning.
- A buy whose amount doesn't match quantity × price: cash uses the amount, plus `amount_mismatch`.
- A dividend on an instrument never held: `dividend_not_held`.
- Each malformed case from R-TXN-1 raises an error.
- An empty portfolio.

## Out of scope

- Prices and valuation (spec 002), returns (006), risk (007).
- Fees, splits, cost basis.
- Other transaction types, such as in-kind transfers (shares moved between
  brokers). Until then, any type not in R-TXN-1 is rejected.
- **Reviewing warnings** (accept, or reject by excluding the transaction): post-v1,
  for all warning types (see Decisions).
- Reading transactions from the database or CSV. This logic takes transactions as
  plain inputs; loading them is a thin layer (the existing queries, then spec 005).

## Changes to existing code

- **Schema** (in spec 011): `transactions.instrument_id` must allow `NULL` for
  deposits and withdrawals, with a `CHECK` enforcing R-TXN-1.
- **New `app/holdings.py`** (see Interface). **`app/portfolio.py`:** `Portfolio.calc_holdings` is replaced by the new logic.
  `reconstruct_holdings` is updated to use it.
- **`tests/test_holdings.py`:** written before the spec. It's replaced by tests for
  this spec; its two xfail cases are covered by R-HOLD-1 and R-HOLD-2.
- **`app/seed_portfolio.py`:** gains the deposit and the reinvested dividend from
  the worked example.

## Decisions

| Decision | Reason |
|---|---|
| Amounts positive; type sets direction (Q1). | One convention inside the app; imports translate. |
| Malformed transactions are rejected (Q2). | Malformed means a bug or a bad import, so fail loudly. |
| "—" in R-TXN-1 means ignored, not must-be-empty (2026-12-10). | Broker exports often fill these fields for dividends; rejecting them would block otherwise good data. |
| End-of-day values only (Q3). | Transactions have no times, so the order within a day is unknown. |
| Overselling gives a negative position + warning (Q4). | Consistent with cash; numbers stay traceable to the transactions. |
| `amount` wins over quantity × price; any difference warns (Q5). | Amount is what actually moved. |
| One warning per negative stretch (Q6). | Shows each gap separately, including repeats. |
| Dividend not held: warn in v1. Accept/reject review of **all** warnings post-v1; rejecting marks the transaction excluded (with who, when, why), never deletes it (Q7). | Keeps the audit trail; one review flow instead of one per warning type. |
| The caller chooses the dates for day-by-day results (Q8). | The returns spec decides which dates matter. |
| Mismatch compares against quantity × price rounded to cents, half-up (Q11). | Brokers charge whole cents; exact comparison would flag most fractional-share trades. |
| Warning IDs = type + causing transaction ID (Q12). *Revised 2026-12-14 for stretches, below.* | Lets the post-v1 review attach to warnings without reworking them. |
| Schema changes go through Alembic, set up in spec 011 together with portfolio owners (Q9, Q10). | Versioned, repeatable schema changes; more are coming. |
| Plain Python functions over a list of transactions, no database access. *(CS may change the design while writing it.)* | Fast tests with no setup; reusable by CSV import and the API. |
| One pass in date order computes holdings, cash and warnings together. *(CS may change.)* | All three come from the same pass; separate passes could disagree. |
| Interface I-1 to I-4 (2026-12-11). | List every bad row (like migration 0003); stable IDs; results in the caller's order. |
| `dividend_not_held` means not held at any point that day; a negative position counts as held (2026-12-16). | Checked at end of day (R-HOLD-4), so order within a day can't change it. A dividend after selling out is normal when the record date came first, but still worth a review. |
| A transaction without an ID is valid (I-6); a sell at price 0 is valid, as R-TXN-1 already says (2026-12-16). | IDs come from the database, so validation can't depend on a row being saved. Selling at 0 happens (disposing of worthless shares), and the database CHECK allows it. |
| Stretch warnings identified by subject and start date; I-3 removed; I-5 added (2026-12-14). | Negative cash is a balance over time, often caused by a missing deposit, so no single transaction is "the cause". For a position, a reviewer sees all of that day's activity in the symbol and picks the wrong one. |
| `Transaction` is a frozen dataclass (2026-12-11). | Can't be changed by accident; compares by value in tests. |

## Open questions

None.
