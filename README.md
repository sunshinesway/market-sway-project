# Market Sway

Portfolio performance and risk tracker. Scope and rules: `docs/specs/000-project.md`.

## Setup

```bash
python3.12 -m venv venv
venv/bin/python -m pip install -r requirements-dev.txt
# create .env with POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB (optional: POSTGRES_HOST, POSTGRES_PORT)
docker compose up -d            # Postgres 16 on localhost:5433
venv/bin/alembic upgrade head   # create the schema
venv/bin/python -m pytest       # run the tests
```

## Database schema

The container starts with an **empty** database. The schema, including the
`pgcrypto` and `citext` extensions, is created by the Alembic migrations in
`migrations/versions/`, which are the only source of truth for it (spec 011).
To change the schema, add a new migration; never edit one that has been merged.

A database created before migrations existed (from the old `db/init/*.sql`) is
brought under Alembic without losing data: check that its schema matches the
baseline, run `venv/bin/alembic stamp 0001`, then `venv/bin/alembic upgrade head`.
