"""Shared pytest fixtures.

Database tests use a separate database (default: market_sway_test) on the same
Postgres server as the app, reusing POSTGRES_USER / PASSWORD / HOST / PORT from
.env or the environment. Set TEST_POSTGRES_DB to use a different name.

- Once per test run, the test database is created if missing, wiped, and rebuilt
  from db/init/*.sql so it always matches the current schema files.
- Before each test that uses the `engine` fixture, every table is emptied.

If Postgres isn't reachable, database tests are skipped, unless
REQUIRE_TEST_DB=1 is set (as CI will), in which case they fail.
"""
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.db_connection import get_db_values

SCHEMA_DIR = Path(__file__).resolve().parent.parent / 'db' / 'init'
DEFAULT_TEST_DB = 'market_sway_test'

# Every app table, emptied before each DB test. CASCADE covers foreign keys.
TABLES = [
    'portfolio_metrics_daily',
    'transactions',
    'portfolios',
    'prices',
    'ingestion_runs',
    'instruments',
]


def _url(user, pw, host, port, db_name):
    return f'postgresql+psycopg2://{user}:{pw}@{host}:{port}/{db_name}'


def _test_db_name(app_db_name):
    name = os.getenv('TEST_POSTGRES_DB', DEFAULT_TEST_DB)
    if not name or name == app_db_name:
        raise RuntimeError(
            f'Refusing to run tests against {name!r}: the test database '
            'must be different from the app database (POSTGRES_DB).'
        )
    return name


def _ensure_database_exists(user, pw, host, port, db_name):
    # CREATE DATABASE can't run inside a transaction, hence AUTOCOMMIT.
    admin = create_engine(_url(user, pw, host, port, 'postgres'), isolation_level='AUTOCOMMIT')
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text('SELECT 1 FROM pg_database WHERE datname = :name'), {'name': db_name}
            ).scalar()
            if not exists:
                # Name comes from our own config, not user input; quoted as an identifier.
                conn.exec_driver_sql(f'CREATE DATABASE "{db_name}"')
    finally:
        admin.dispose()


def _rebuild_schema(engine, test_db_name):
    with engine.begin() as conn:
        current = conn.execute(text('SELECT current_database()')).scalar()
        if current != test_db_name:
            raise RuntimeError(f'Refusing to wipe {current!r}: expected test database {test_db_name!r}')
        conn.exec_driver_sql('DROP SCHEMA public CASCADE; CREATE SCHEMA public;')
        for sql_file in sorted(SCHEMA_DIR.glob('*.sql')):
            conn.exec_driver_sql(sql_file.read_text())


@pytest.fixture(scope='session')
def test_engine():
    """One engine for the whole run, connected to a freshly rebuilt test database."""
    user, pw, app_db_name, host, port = get_db_values()
    db_name = _test_db_name(app_db_name)

    try:
        _ensure_database_exists(user, pw, host, port, db_name)
    except OperationalError as e:
        message = f'Test database unavailable ({host}:{port}). Is the Postgres container running?\n{e.orig}'
        if os.getenv('REQUIRE_TEST_DB') == '1':
            pytest.fail(message)
        pytest.skip(message)

    engine = create_engine(_url(user, pw, host, port, db_name))
    _rebuild_schema(engine, db_name)
    yield engine
    engine.dispose()


@pytest.fixture
def engine(test_engine):
    """The test-database engine, with every table emptied before the test runs."""
    with test_engine.begin() as conn:
        conn.exec_driver_sql(f'TRUNCATE {", ".join(TABLES)} RESTART IDENTITY CASCADE')
    return test_engine
