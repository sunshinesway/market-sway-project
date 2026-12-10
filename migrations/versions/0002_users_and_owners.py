"""Users, and an owner for every portfolio (spec 011, R-USER-2 to R-USER-4).

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    # R-USER-2. Email and password come with logins (post-v1).
    op.execute("""
        CREATE TABLE users (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            display_name TEXT NOT NULL,
            created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # R-USER-3, step 1: add the column as optional, because existing
    # portfolios have no owner yet.
    op.execute("""
        ALTER TABLE portfolios
            ADD COLUMN user_id UUID REFERENCES users(id) ON DELETE RESTRICT
    """)

    # R-USER-4: create "Default user" only if portfolios already exist,
    # and give it all of them. On an empty database the INSERT adds nothing,
    # and the UPDATE has no rows to change.
    op.execute("""
        WITH default_user AS (
            INSERT INTO users (display_name)
            SELECT 'Default user'
            WHERE EXISTS (SELECT 1 FROM portfolios)
            RETURNING id
        )
        UPDATE portfolios SET user_id = (SELECT id FROM default_user)
    """)

    # R-USER-3, step 2: now that every portfolio has an owner, require one.
    op.execute('ALTER TABLE portfolios ALTER COLUMN user_id SET NOT NULL')

    # Postgres doesn't index foreign keys automatically. "This user's
    # portfolios" is a common lookup, and the RESTRICT check on deleting a
    # user uses it too.
    op.execute('CREATE INDEX idx_portfolios_user ON portfolios (user_id)')


def downgrade():
    # Dropping the column also drops its index and foreign key.
    op.execute('ALTER TABLE portfolios DROP COLUMN user_id')
    op.execute('DROP TABLE users')
