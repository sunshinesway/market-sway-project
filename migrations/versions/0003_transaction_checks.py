"""Transaction rules enforced by the database (spec 011, R-TXN-5; spec 001, R-TXN-1).

| Type                  | Instrument | Quantity      | Price         | Amount        |
|-----------------------|------------|---------------|---------------|---------------|
| buy, sell             | required   | required, > 0 | required, >= 0| required, > 0 |
| dividend              | required   | ignored       | ignored       | required, > 0 |
| deposit, withdrawal   | none       | ignored       | ignored       | required, > 0 |

Revision ID: 0003
Revises: 0002
"""
from alembic import context, op
from sqlalchemy import text

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

# One CHECK per rule, so an error names the rule that was broken.
#
# Each condition is written so it is never NULL. That matters: Postgres only
# rejects a row when a CHECK is *false*, and a NULL result counts as a pass.
# `quantity > 0` alone would let a buy with no quantity through, because
# NULL > 0 is NULL, not false. Hence the explicit IS NOT NULL.
CHECKS = {
    'transactions_instrument_by_type': """
        (txn_type IN ('deposit', 'withdrawal')) = (instrument_id IS NULL)
    """,
    'transactions_trade_quantity': """
        txn_type NOT IN ('buy', 'sell') OR (quantity IS NOT NULL AND quantity > 0)
    """,
    'transactions_trade_price': """
        txn_type NOT IN ('buy', 'sell') OR (price IS NOT NULL AND price >= 0)
    """,
    'transactions_amount_positive': """
        amount IS NOT NULL AND amount > 0
    """,
}


def _rows_breaking_the_rules(conn):
    """Each existing transaction that breaks a rule, with the rule's name."""
    problems = []
    for name, condition in CHECKS.items():
        ids = conn.execute(text(
            f'SELECT id FROM transactions WHERE NOT ({condition}) ORDER BY txn_date, id'
        )).scalars().all()
        problems += [f'  transaction {row_id}: breaks {name}' for row_id in ids]
    return problems


def upgrade():
    # Deposits and withdrawals have no instrument.
    op.execute('ALTER TABLE transactions ALTER COLUMN instrument_id DROP NOT NULL')

    # R-TXN-5: check existing rows first, so the error names every offending
    # row instead of Postgres reporting only the first one it finds.
    # (Skipped with --sql, which only prints the SQL and can't read data.)
    if not context.is_offline_mode():
        problems = _rows_breaking_the_rules(op.get_bind())
        if problems:
            raise RuntimeError(
                'Migration 0003 stopped: these transactions break the rules in '
                'spec 001 (R-TXN-1). Fix or delete them, then run the migration again.\n'
                + '\n'.join(problems)
            )

    for name, condition in CHECKS.items():
        op.execute(f'ALTER TABLE transactions ADD CONSTRAINT {name} CHECK ({condition})')


def downgrade():
    for name in reversed(CHECKS):
        op.execute(f'ALTER TABLE transactions DROP CONSTRAINT {name}')
    # Fails if any deposits or withdrawals exist: the old schema has no way
    # to store them. Remove them first to go back to 0002.
    op.execute('ALTER TABLE transactions ALTER COLUMN instrument_id SET NOT NULL')
