# 011: Alembic migrations and portfolio owners

| | |
|---|---|
| **Status** | Approved (2026-12-09) |
| **Owner** | CS |
| **Code written by** | Claude; CS reviews each migration |
| **Implements** | R-USER-1 (`000-project.md`); the schema side of R-TXN-1 (`001`) |
| **Needed before** | 001's code (deposits and withdrawals must be storable) |
| **Last updated** | 2026-12-09 |

## Goal

Make every schema change a versioned, reviewable, reversible migration, and make
the first changes with it: users who own portfolios, and transactions that can
be deposits or withdrawals.

## Rules

### Migrations
- **R-MIG-1:** After this spec, every schema change is an Alembic migration in
  `migrations/`, committed in the same PR as the code that needs it. A migration
  that has been merged is never edited; mistakes are fixed by a new migration.
- **R-MIG-2:** The first migration (the *baseline*) creates the current schema
  from `db/init/*.sql` exactly, including the `pgcrypto` and `citext` extensions.
- **R-MIG-3:** Every migration can be undone (`downgrade`). Tests prove it:
  upgrade an empty database to the latest version, downgrade to empty, then
  upgrade again.
- **R-MIG-4:** Migrations read the database connection from the same settings as
  the app (`.env`); no credentials in `alembic.ini` or any committed file.
- **R-MIG-5:** Migrations are written by hand, with no auto-generation. *(See Decisions.)*
- **R-MIG-6:** Your existing local database is brought under Alembic without losing
  data:
  1. compare its schema to the baseline, and stop if they differ;
  2. mark it as already at the baseline (`alembic stamp`) instead of re-creating it;
  3. apply the newer migrations as usual.

### Users and owners
- **R-USER-2:** A `users` table with `id` (UUID), `display_name` (required), and
  `created_at`. Email and password come with logins (post-v1).
- **R-USER-3:** `portfolios.user_id` is required and references `users`.
  Deleting a user who still has portfolios is refused (`ON DELETE RESTRICT`).
- **R-USER-4:** The migration that adds owners creates one default user, but only
  if portfolios already exist, and assigns all of them to it. A fresh, empty
  database gets no user from the migration; seed scripts create one.
  The default user's display name is **"Default user"**.

### Transactions
- **R-TXN-5:** `transactions.instrument_id` allows `NULL`. The database enforces
  **all** of R-TXN-1 with `CHECK` constraints: instrument, quantity, price and
  amount rules per transaction type.
  Existing rows that break them make the migration fail, with a message naming them.

### Test database
- **R-TEST-1:** The test database is built by running the migrations to the
  latest version, not from `db/init/*.sql`. Every test run therefore also
  checks the migrations.

### Seed scripts
- **R-SEED-1:** `seed_portfolio` creates (or reuses) a user and sets `user_id`
  on the portfolio it creates.

## Out of scope

- Logins, passwords, email (post-v1, with multiple users).
- Running migrations automatically when the app starts (with the deployment spec, 010).
- Making `seed_portfolio` safe to run twice (a separate fix).

## Changes to existing code

- **New:** `alembic.ini` and `migrations/` (environment setup plus three
  migrations: baseline, users and owners, transaction constraints).
- **`requirements.txt`:** add `alembic`.
- **`tests/conftest.py`:** build the test database by running the migrations
  (R-TEST-1); new migration round-trip test (R-MIG-3).
- **`db/init/`:** both files are deleted. The container only creates the empty
  database; the baseline migration creates the extensions and the schema. The
  README says so.
- **`app/seed_portfolio.py`:** R-SEED-1.
- **`CLAUDE.md`:** add the migration commands.

## Decisions

| Decision | Reason |
|---|---|
| Hand-written migrations (R-MIG-5). | Auto-generation compares the database with table definitions in Python, and this app has none: it uses plain SQL. Writing table definitions just to feed the tool adds code with no other use. At this size, hand-written migrations are short and easy to review. |
| Migrations live in `migrations/` at the repo root. | The usual Alembic layout; keeps database history apart from app code. |
| Three migrations, not one. | Each change can be reviewed, tested and undone on its own. |
| Keep existing local data: check, stamp, migrate (Q1). | Real-world practice; local prices and the seed portfolio survive. |
| Users have only ID, display name, created-at for now (Q2). | Logins are post-v1; adding columns later is one small migration. |
| Deleting a user with portfolios is refused (Q3). | Financial history must not vanish as a side effect; the post-v1 audit trail depends on it. |
| Default user named "Default user" (Q4). | Local data only; never in the public demo. |
| The database enforces all of R-TXN-1 (Q5). | Last line of defense for data from any path: scripts, imports, manual SQL. |
| `db/init/` removed; migrations are the only schema source (Q6). | Two sources of truth for the schema would drift apart. |

## Open questions

None.
