"""Baseline: the schema as it was in db/init/*.sql (spec 011, R-MIG-2).

Copied from db/init/01_extensions.sql and 02_schema.sql, with one change:
no IF NOT EXISTS. A migration should fail loudly if a table is already there,
instead of silently skipping it and leaving the schema different from what
this file says. (An existing database is marked as already at this version
with `alembic stamp 0001` instead: R-MIG-6.)

Revision ID: 0001
Revises: (none)
"""
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # gen_random_uuid() for UUID primary keys.
    op.execute('CREATE EXTENSION pgcrypto')
    # Case-insensitive text, for ticker symbols ("aapl" = "AAPL").
    op.execute('CREATE EXTENSION citext')

    op.execute("""
        CREATE TABLE instruments (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            symbol      CITEXT NOT NULL UNIQUE,
            name        TEXT,
            asset_class TEXT NOT NULL DEFAULT 'equity',
            currency    TEXT NOT NULL DEFAULT 'USD',
            is_active   BOOLEAN NOT NULL DEFAULT TRUE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE prices (
            id             BIGSERIAL PRIMARY KEY,
            instrument_id  UUID NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
            price_date     DATE NOT NULL,
            open           NUMERIC(18,6),
            high           NUMERIC(18,6),
            low            NUMERIC(18,6),
            close          NUMERIC(18,6) NOT NULL,
            adjusted_close NUMERIC(18,6),
            volume         BIGINT,
            source         TEXT NOT NULL DEFAULT 'yfinance',
            ingested_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (instrument_id, price_date)
        )
    """)
    op.execute('CREATE INDEX idx_prices_instrument_date ON prices (instrument_id, price_date DESC)')

    op.execute("""
        CREATE TABLE ingestion_runs (
            id            BIGSERIAL PRIMARY KEY,
            source        TEXT NOT NULL,
            started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            finished_at   TIMESTAMPTZ,
            rows_ingested INTEGER,
            status        TEXT NOT NULL DEFAULT 'running',
            error_message TEXT
        )
    """)

    op.execute("""
        CREATE TABLE portfolios (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name          TEXT NOT NULL,
            base_currency TEXT NOT NULL DEFAULT 'USD',
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE transactions (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            portfolio_id  UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
            instrument_id UUID NOT NULL REFERENCES instruments(id),
            txn_date      DATE NOT NULL,
            txn_type      TEXT NOT NULL CHECK (txn_type IN ('buy','sell','dividend','deposit','withdrawal')),
            quantity      NUMERIC(18,6),
            price         NUMERIC(18,6),
            amount        NUMERIC(18,6),
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute('CREATE INDEX idx_transactions_portfolio_date ON transactions (portfolio_id, txn_date)')

    op.execute("""
        CREATE TABLE portfolio_metrics_daily (
            id                BIGSERIAL PRIMARY KEY,
            portfolio_id      UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
            metric_date       DATE NOT NULL,
            total_value       NUMERIC(18,6),
            daily_return      NUMERIC(12,8),
            cumulative_return NUMERIC(12,8),
            volatility_30d    NUMERIC(12,8),
            sharpe_ratio_30d  NUMERIC(12,8),
            max_drawdown      NUMERIC(12,8),
            computed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (portfolio_id, metric_date)
        )
    """)


def downgrade():
    # Reverse order: tables that reference others go first.
    # Dropping a table also drops its indexes and constraints.
    op.execute('DROP TABLE portfolio_metrics_daily')
    op.execute('DROP TABLE transactions')
    op.execute('DROP TABLE portfolios')
    op.execute('DROP TABLE ingestion_runs')
    op.execute('DROP TABLE prices')
    op.execute('DROP TABLE instruments')
    op.execute('DROP EXTENSION citext')
    op.execute('DROP EXTENSION pgcrypto')
