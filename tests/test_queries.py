"""Tests for the database queries in app/reconstruct_holdings.py.

Uses the seed trades (same as tests/test_holdings.py) with hand-made prices.
"""
import pytest

from app.reconstruct_holdings import (
    get_instrument_symbol,
    get_portfolios,
    get_transactions,
    reconstruct_holdings,
)
from tests.db_helpers import add_instrument, add_portfolio, add_prices, add_transaction


@pytest.fixture
def seeded(engine):
    """One portfolio holding the seed trades, plus an empty second portfolio."""
    ids = {s: add_instrument(engine, s) for s in ['AAPL', 'MSFT', 'COST']}
    for symbol, close in [('AAPL', 200), ('MSFT', 400), ('COST', 900)]:
        add_prices(engine, ids[symbol], {'2026-08-31': close})

    growth = add_portfolio(engine, 'growth')
    other = add_portfolio(engine, 'other')
    for symbol, txn_date, txn_type, qty, price in [
        ('AAPL', '2026-06-01', 'buy', 25, 195),
        ('MSFT', '2026-06-15', 'buy', 15, 415),
        ('COST', '2026-07-01', 'buy', 10, 850),
        ('AAPL', '2026-07-20', 'buy', 10, 200),
        ('MSFT', '2026-08-10', 'sell', 5, 430),
    ]:
        add_transaction(engine, growth, ids[symbol], txn_date, txn_type, quantity=qty, price=price)
    add_transaction(engine, growth, ids['AAPL'], '2026-08-25', 'dividend', amount=8.75)

    return {'engine': engine, 'ids': ids, 'growth': growth, 'other': other}


def test_get_portfolios_returns_every_portfolio(seeded):
    names = {p.name for p in get_portfolios(seeded['engine'])}
    assert names == {'growth', 'other'}


def test_get_transactions_returns_only_that_portfolios_rows(seeded):
    engine = seeded['engine']
    assert len(list(get_transactions(engine, seeded['growth']))) == 6
    assert list(get_transactions(engine, seeded['other'])) == []


def test_get_instrument_symbol(seeded):
    assert get_instrument_symbol(seeded['engine'], seeded['ids']['MSFT']) == 'MSFT'


@pytest.mark.xfail(reason='Bug 7: returns a live Result from a closed connection instead of a list of rows')
def test_query_results_are_plain_lists(seeded):
    engine = seeded['engine']
    portfolios = get_portfolios(engine)
    transactions = get_transactions(engine, seeded['growth'])

    # A list can be counted and read more than once; a Result can't.
    assert len(portfolios) == 2
    assert len(transactions) == 6


@pytest.mark.xfail(
    reason="Bug 2: valuing holdings at today's date crashes when today has no price (round(None))",
    raises=TypeError,
)
def test_reconstruct_holdings_builds_each_portfolio(seeded):
    # Test prices stop at 2026-08-31, so there's never a price for "today".
    portfolios = {p.name: p for p in reconstruct_holdings(seeded['engine'])}

    assert set(portfolios) == {'growth', 'other'}
    assert portfolios['growth'].holdings == {'AAPL': 35, 'MSFT': 10, 'COST': 10}
    assert portfolios['other'].holdings == {}
