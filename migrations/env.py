"""How Alembic connects to the database (spec 011, R-MIG-4).

Two ways in:
- From the command line (`alembic upgrade head`): connect to the app database
  using the same .env settings as the app.
- From tests (`tests/conftest.py::run_alembic`): use the connection the test
  hands over in `config.attributes['connection']`, so tests never touch the
  app database.

Migrations are hand-written SQL (R-MIG-5), so there is no target_metadata.
"""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from app.db_connection import get_db_values

config = context.config

# Set up logging from alembic.ini, but not when a test passes its own
# connection: fileConfig would replace pytest's logging setup.
if config.config_file_name is not None and 'connection' not in config.attributes:
    fileConfig(config.config_file_name)


def app_database_url():
    user, pw, db_name, host, port = get_db_values()
    # URL.create escapes special characters in the password, unlike an f-string.
    return URL.create('postgresql+psycopg2', username=user, password=pw,
                      host=host, port=int(port), database=db_name)


def run_migrations_offline():
    """`alembic upgrade head --sql`: print the SQL instead of running it."""
    context.configure(url=app_database_url(), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connection = config.attributes.get('connection')
    if connection is not None:
        # The caller owns the connection and its transaction.
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(app_database_url())
    try:
        with engine.connect() as connection:
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
