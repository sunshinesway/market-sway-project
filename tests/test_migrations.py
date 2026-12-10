"""Spec 011: Alembic migrations.

Runs against a separate, empty database (the `empty_db_engine` fixture), so
these tests can move the schema up and down freely.
Migration IDs: 0001 baseline, 0002 users and owners, 0003 transaction checks.
"""
import pytest
from sqlalchemy import inspect, text

from tests.conftest import run_alembic

BASELINE_TABLES = {
    'instruments', 'prices', 'ingestion_runs',
    'portfolios', 'transactions', 'portfolio_metrics_daily',
}
HEAD_TABLES = BASELINE_TABLES | {'users'}


def app_tables(engine):
    return set(inspect(engine).get_table_names()) - {'alembic_version'}


def columns(engine, table):
    return {c['name'] for c in inspect(engine).get_columns(table)}


def extensions(engine):
    with engine.begin() as conn:
        return set(conn.execute(text('SELECT extname FROM pg_extension')).scalars())


# Spec: R-MIG-3
def test_upgrade_downgrade_upgrade_round_trip(empty_db_engine):
    run_alembic(empty_db_engine, 'upgrade', 'head')
    assert app_tables(empty_db_engine) == HEAD_TABLES

    run_alembic(empty_db_engine, 'downgrade', 'base')
    assert app_tables(empty_db_engine) == set()
    assert not {'pgcrypto', 'citext'} & extensions(empty_db_engine)

    run_alembic(empty_db_engine, 'upgrade', 'head')
    assert app_tables(empty_db_engine) == HEAD_TABLES


# Spec: R-MIG-2
def test_baseline_is_the_original_schema(empty_db_engine):
    run_alembic(empty_db_engine, 'upgrade', '0001')

    assert app_tables(empty_db_engine) == BASELINE_TABLES
    assert {'pgcrypto', 'citext'} <= extensions(empty_db_engine)
    assert 'user_id' not in columns(empty_db_engine, 'portfolios')


# Spec: R-USER-4
def test_existing_portfolios_are_given_to_a_default_user(empty_db_engine):
    run_alembic(empty_db_engine, 'upgrade', '0001')
    with empty_db_engine.begin() as conn:
        conn.execute(text("INSERT INTO portfolios (name) VALUES ('old one'), ('old two')"))

    run_alembic(empty_db_engine, 'upgrade', 'head')

    with empty_db_engine.begin() as conn:
        users = conn.execute(text('SELECT id, display_name FROM users')).all()
        owners = set(conn.execute(text('SELECT user_id FROM portfolios')).scalars())
    assert [u.display_name for u in users] == ['Default user']
    assert owners == {users[0].id}


# Spec: R-USER-4
def test_fresh_database_gets_no_default_user(empty_db_engine):
    run_alembic(empty_db_engine, 'upgrade', 'head')

    with empty_db_engine.begin() as conn:
        assert conn.execute(text('SELECT count(*) FROM users')).scalar_one() == 0


# Spec: R-TXN-5
def test_transaction_checks_migration_names_rows_that_break_the_rules(empty_db_engine):
    run_alembic(empty_db_engine, 'upgrade', '0002')
    with empty_db_engine.begin() as conn:
        user_id = conn.execute(
            text("INSERT INTO users (display_name) VALUES ('u') RETURNING id")).scalar_one()
        portfolio_id = conn.execute(
            text("INSERT INTO portfolios (name, user_id) VALUES ('p', :u) RETURNING id"),
            {'u': user_id}).scalar_one()
        instrument_id = conn.execute(
            text("INSERT INTO instruments (symbol) VALUES ('AAPL') RETURNING id")).scalar_one()
        bad_id = conn.execute( # no quantity for BUY txn
            text("""
                INSERT INTO transactions (portfolio_id, instrument_id, txn_date, txn_type, quantity, price, amount)
                VALUES (:p, :i, '2026-06-01', 'buy', NULL, 100, 1000)
                RETURNING id
            """),
            {'p': portfolio_id, 'i': instrument_id}).scalar_one()

    with pytest.raises(Exception, match=str(bad_id)):
        run_alembic(empty_db_engine, 'upgrade', 'head')
