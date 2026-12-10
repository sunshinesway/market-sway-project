"""Shared pytest fixtures.

Database tests use a separate database (default: market_sway_test) on the same
Postgres server as the app, reusing POSTGRES_USER / PASSWORD / HOST / PORT from
.env or the environment. Set TEST_POSTGRES_DB to use a different name.

- Once per test run, the test database is created if missing, wiped, and rebuilt
  by running the Alembic migrations to the latest version (spec 011, R-TEST-1),
  so every run also checks the migrations.
- Migration tests get their own empty database (<test db>_migrations), so a
  failed round trip can't break the main test database.
- Before each test that uses the `engine` fixture, every table is emptied.

If Postgres isn't reachable, database tests are skipped, unless
REQUIRE_TEST_DB=1 is set (as CI will), in which case they fail.
"""
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.db_connection import get_db_values

ALEMBIC_INI = Path(__file__).resolve().parent.parent / 'alembic.ini'
DEFAULT_TEST_DB = 'market_sway_test'

# Every app table, emptied before each DB test. CASCADE covers foreign keys.
TABLES = [
    'users',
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


def run_alembic(engine, action, revision):
    """Run `alembic upgrade|downgrade <revision>` on this engine's database.

    The connection is handed to migrations/env.py, so tests never depend on
    the app's .env database name (R-MIG-4).
    """
    cfg = Config(str(ALEMBIC_INI))
    with engine.begin() as conn:
        cfg.attributes['connection'] = conn
        getattr(command, action)(cfg, revision)


def _wipe(engine, expected_db_name):
    with engine.begin() as conn:
        current = conn.execute(text('SELECT current_database()')).scalar()
        if current != expected_db_name:
            raise RuntimeError(f'Refusing to wipe {current!r}: expected test database {expected_db_name!r}')
        conn.exec_driver_sql('DROP SCHEMA public CASCADE; CREATE SCHEMA public;')


def _rebuild_schema(engine, test_db_name):
    _wipe(engine, test_db_name)
    run_alembic(engine, 'upgrade', 'head')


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
def empty_db_engine(test_engine):
    """A separate, completely empty database for migration tests."""
    user, pw, _, host, port = get_db_values()
    db_name = f'{test_engine.url.database}_migrations'
    _ensure_database_exists(user, pw, host, port, db_name)
    engine = create_engine(_url(user, pw, host, port, db_name))
    _wipe(engine, db_name)
    yield engine
    engine.dispose()


@pytest.fixture
def engine(test_engine):
    """The test-database engine, with every table emptied before the test runs."""
    with test_engine.begin() as conn:
        conn.exec_driver_sql(f'TRUNCATE {", ".join(TABLES)} RESTART IDENTITY CASCADE')
    return test_engine
