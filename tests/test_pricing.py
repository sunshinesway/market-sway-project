"""Tests for app/pricing.py against the test database.

Prices are hand-made round numbers. 2026-06-05 is a Friday, so 06-06 and
06-07 are a weekend with no prices, as in real market data.
"""
from datetime import date

import pytest

from app.pricing import calc_value, get_price
from tests.db_helpers import add_instrument, add_prices

FRIDAY = date(2026, 6, 5)
SATURDAY = date(2026, 6, 6)


def test_price_for_only_instrument_on_a_trading_day(engine):
    aapl = add_instrument(engine, 'AAPL')
    add_prices(engine, aapl, {'2026-06-04': 95, '2026-06-05': 100})

    assert get_price(engine, 'AAPL', FRIDAY) == 100


@pytest.mark.xfail(reason='Bug 1: price query filters by date only, never by symbol')
def test_each_symbol_gets_its_own_price(engine):
    aapl = add_instrument(engine, 'AAPL')
    msft = add_instrument(engine, 'MSFT')
    add_prices(engine, aapl, {'2026-06-05': 100})
    add_prices(engine, msft, {'2026-06-05': 400})

    # Checking both means one fails whichever row the unfiltered query returns.
    assert get_price(engine, 'AAPL', FRIDAY) == 100
    assert get_price(engine, 'MSFT', FRIDAY) == 400


@pytest.mark.xfail(reason='Bug 2: no price on a non-trading day returns None instead of the last close')
def test_weekend_uses_most_recent_close(engine):
    aapl = add_instrument(engine, 'AAPL')
    add_prices(engine, aapl, {'2026-06-04': 95, '2026-06-05': 100})

    assert get_price(engine, 'AAPL', SATURDAY) == 100


@pytest.mark.xfail(reason='Bug 2: calc_value prints the value but never returns it')
def test_calc_value_returns_quantity_times_close(engine):
    aapl = add_instrument(engine, 'AAPL')
    add_prices(engine, aapl, {'2026-06-05': 100})

    assert calc_value(engine, 'AAPL', 10, FRIDAY) == 1000
