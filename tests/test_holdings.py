"""Tests for Portfolio.calc_holdings.

Pure logic: no database, no network. Every test passes an explicit `date`,
so results never depend on the day the tests run.

Expected values are worked out by hand from the transactions below
(the same trades as app/seed_portfolio.py, kept as a separate copy so that
editing the seed script can't silently change what these tests expect).
"""
from datetime import date
from decimal import Decimal

import pytest

from app.portfolio import Portfolio
from app.transaction import Transaction


def txn(symbol, txn_date, txn_type, quantity=None, price=None, amount=None):
    """Build a Transaction with DB-like types: date for txn_date, Decimal for numbers."""
    return Transaction(
        id=None,
        portfolio_id=None,
        instrument_id=None,
        symbol=symbol,
        txn_date=date.fromisoformat(txn_date),
        txn_type=txn_type,
        quantity=None if quantity is None else Decimal(str(quantity)),
        price=None if price is None else Decimal(str(price)),
        amount=None if amount is None else Decimal(str(amount)),
    )


# Seed history, in date order (as it would be if the DB query sorted it).
SEED_TRANSACTIONS = [
    txn('AAPL', '2026-06-01', 'buy', 25, 195.00),
    txn('MSFT', '2026-06-15', 'buy', 15, 415.00),
    txn('COST', '2026-07-01', 'buy', 10, 850.00),
    txn('AAPL', '2026-07-20', 'buy', 10, 200.00),
    txn('MSFT', '2026-08-10', 'sell', 5, 430.00),
    txn('AAPL', '2026-08-25', 'dividend', amount=8.75),
]


def holdings_on(transactions, as_of):
    portfolio = Portfolio(None, 'test', 'USD', transactions)
    return portfolio.calc_holdings(transactions, date=date.fromisoformat(as_of))


def test_no_transactions_means_no_holdings():
    assert holdings_on([], '2026-12-01') == {}


@pytest.mark.parametrize(
    'as_of, expected',
    [
        ('2026-05-31', {}),                                       # before first trade
        ('2026-06-01', {'AAPL': 25}),                             # trade date is inclusive
        ('2026-06-14', {'AAPL': 25}),                             # day before MSFT buy
        ('2026-07-01', {'AAPL': 25, 'MSFT': 15, 'COST': 10}),
        ('2026-07-20', {'AAPL': 35, 'MSFT': 15, 'COST': 10}),     # second AAPL buy accumulates
        ('2026-08-10', {'AAPL': 35, 'MSFT': 10, 'COST': 10}),     # partial sell reduces
        ('2026-12-01', {'AAPL': 35, 'MSFT': 10, 'COST': 10}),     # after all activity
    ],
)
def test_holdings_as_of_date(as_of, expected):
    assert holdings_on(SEED_TRANSACTIONS, as_of) == expected


@pytest.mark.parametrize('txn_type', ['dividend', 'deposit', 'withdrawal'])
def test_cash_only_transactions_do_not_change_share_counts(txn_type):
    transactions = [
        txn('AAPL', '2026-06-01', 'buy', 25, 195.00),
        txn('AAPL', '2026-06-02', txn_type, amount=100.00),
    ]
    assert holdings_on(transactions, '2026-12-01') == {'AAPL': 25}


@pytest.mark.xfail(reason='Bug 3: calc_holdings discards sorted() and stops at the first later-dated row')
def test_holdings_do_not_depend_on_transaction_order():
    shuffled = list(reversed(SEED_TRANSACTIONS))
    assert holdings_on(shuffled, '2026-07-01') == {'AAPL': 25, 'MSFT': 15, 'COST': 10}


@pytest.mark.xfail(reason='Positions sold down to zero are kept as 0 entries')
def test_fully_sold_position_is_removed():
    transactions = [
        txn('MSFT', '2026-06-15', 'buy', 15, 415.00),
        txn('MSFT', '2026-08-10', 'sell', 15, 430.00),
    ]
    assert holdings_on(transactions, '2026-12-01') == {}
