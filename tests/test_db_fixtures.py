"""Checks that the test-database setup itself behaves as promised."""
import os
from datetime import date
from decimal import Decimal

from sqlalchemy import text

from tests.db_helpers import add_instrument, add_portfolio, add_prices, add_transaction


def count(engine, table):
    with engine.begin() as conn:
        return conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one()


def test_connected_to_test_database_not_app_database(engine):
    with engine.begin() as conn:
        current = conn.execute(text('SELECT current_database()')).scalar_one()
    assert current == os.getenv('TEST_POSTGRES_DB', 'market_sway_test')
    assert current != os.getenv('POSTGRES_DB')


def test_every_test_starts_with_empty_tables(engine):
    # The schema rebuild leaves no rows behind. (Per-test cleanup is checked by
    # test_isolation_second_check, which runs right after a test that inserts.)
    for table in ['instruments', 'prices', 'portfolios', 'transactions', 'ingestion_runs']:
        assert count(engine, table) == 0, table


def test_helpers_insert_known_data(engine):
    aapl = add_instrument(engine, 'AAPL')
    add_prices(engine, aapl, {'2026-06-01': 100, '2026-06-02': 110})
    portfolio = add_portfolio(engine)
    add_transaction(engine, portfolio, aapl, '2026-06-01', 'buy', quantity=10, price=100)

    with engine.begin() as conn:
        closes = conn.execute(
            text('SELECT price_date, close FROM prices WHERE instrument_id = :id ORDER BY price_date'),
            {'id': aapl},
        ).all()
        txn = conn.execute(text('SELECT quantity, price, amount FROM transactions')).one()

    assert closes == [(date(2026, 6, 1), Decimal('100')), (date(2026, 6, 2), Decimal('110'))]
    assert txn == (Decimal('10'), Decimal('100'), Decimal('1000'))


def test_symbols_are_case_insensitive(engine):
    # CITEXT: 'aapl' and 'AAPL' are the same instrument.
    add_instrument(engine, 'AAPL')
    with engine.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM instruments WHERE symbol = 'aapl'")).scalar_one() == 1


def test_isolation_second_check(engine):
    # Paired with the test above: its AAPL row must be gone.
    assert count(engine, 'instruments') == 0
