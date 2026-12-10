# Market Sway

Portfolio performance and risk tracker: a fintech portfolio project by CS
(backend first, also full-stack and data engineering).

**The approved spec, `docs/specs/000-project.md`, is the source of truth** for
scope, vocabulary and rules. Read it before working on any feature.

## How we work: spec → tests → code

1. **Spec:** every feature or fix starts as `docs/specs/NNN-name.md` (format below).
   Claude drafts it and lists open questions; **CS answers them and approves the
   spec.** No tests or app code until the spec says `Status: Approved`.
2. **Tests:** written from the spec. Each test names the rule it checks
   (`# Spec: R-HOLD-1`). Before running new tests, CS predicts which fail and why.
3. **Code:** make the tests pass, then tidy. Who writes it: see below.
4. **Learn:** each PR lists the concepts it used; CS writes the notes in
   `docs/learning/`, and Claude reviews them for accuracy.

Rules for Claude:
- **Behavior decisions belong to CS.** If the spec doesn't answer something,
  ask. Never settle it silently in a test or in code.
- If the code or a test disagrees with the spec, stop and raise it; don't
  change the spec to match the code.
- Explain the reasoning behind changes: CS is learning, and must be able to
  defend every line in an interview.
- Keep changes small: one step = one branch = one PR.

## Who writes the code

| Area | Code written by | Claude's role |
|---|---|---|
| Core domain logic: holdings and cash, returns and contribution, risk | **CS** | Writes the tests, reviews CS's code, explains concepts, helps when asked (see below). **Does not write this code.** |
| Prices and valuation, CSV import, API, dashboard | Mixed, decided per spec | As agreed in the spec |
| Setup and plumbing: ingestion, CI, scheduling, deployment, test setup | Claude | Writes it; CS reviews |

The "Code written by" column of `000-project.md` §11 decides per feature spec.

When CS is writing core logic and asks for help, Claude may:
- ask guiding questions, point to the failing test, and name the line or idea that's off;
- show small, standalone snippets of how a library or language feature works
  (e.g. `pandas.Series.cumprod` on toy data), or a general pattern.

Claude may not write or paste the function bodies themselves, or a ready-made fix
for CS's code.

## Feature spec format

```
# NNN: Title
Status: Draft | Approved (date)
Goal: one or two sentences
Rules: R-<AREA>-n, each testable, with examples ("on 2026-06-06 (Sat), AAPL price = Friday's close")
Edge cases
Out of scope
Decisions (with the reason for each)
Open questions
```

Rule IDs are never reused or renumbered; retired rules are marked as removed.

## Commands

```bash
venv/bin/python -m pip install -r requirements-dev.txt   # dependencies (use venv/, not .venv/)
docker compose up -d                                      # Postgres on localhost:5433 (empty database)
venv/bin/alembic upgrade head                             # create/update the schema in the app database (.env)
venv/bin/python -m pytest                                 # all tests
venv/bin/python -m pytest tests/test_holdings.py -v       # one file
venv/bin/python -m app.main                               # run the app against the REAL database (Claude: only when CS asks)
```

## Migrations (spec 011)

- The schema lives only in `migrations/versions/` (Alembic); there is no `db/init/`.
- Every schema change is a new, hand-written migration (`op.execute` with SQL),
  committed with the code that needs it. Never edit a merged migration; fix it
  with a new one. IDs are sequential: `0004`, `0005`, … with `down_revision`
  pointing to the previous one.
- Every migration has a working `downgrade`; the round-trip test checks it.
- CHECK constraints must never evaluate to NULL (NULL counts as a pass):
  write `col IS NOT NULL AND col > 0`, not `col > 0`.

```bash
venv/bin/alembic history                                  # list migrations (files only, no database)
venv/bin/alembic current                                  # version the app database is at
venv/bin/alembic upgrade head                             # apply new migrations to the app database
venv/bin/alembic downgrade -1                             # undo the latest migration
venv/bin/alembic upgrade head --sql                       # print the SQL without running it
```

Claude runs `alembic` commands that touch the app database (`current`,
`upgrade`, `downgrade`, `stamp`) only when CS asks.

## Tests

- DB tests use `market_sway_test` on the same Postgres server (`tests/conftest.py`):
  rebuilt by running the migrations to the latest version each run (R-TEST-1),
  and tables emptied before each test. Migration tests use a second, empty
  database, `market_sway_test_migrations` (`empty_db_engine` fixture).
  Use the `engine` fixture and the helpers in `tests/db_helpers.py`.
- Without Postgres, DB tests are skipped; `REQUIRE_TEST_DB=1` makes them fail instead (CI).
- Deterministic only: no network (never call yfinance or aggregators; fake them),
  no `date.today()`, fixed dates and hand-computed expected values.
- Known bugs are `pytest.mark.xfail` with a reason, and xfail is strict: a fix
  must remove the marker.
- Tests written before the spec are a snapshot of past behavior. Where a feature
  spec disagrees with them, the spec wins.
- Never import `app.main` in tests: it connects to the real database on import.

## Code conventions

- Money and quantities: `Decimal` in Python, `NUMERIC` in Postgres, strings in
  the API. Never `float` for money (R-MONEY-1). Ratios and statistics may be float.
- SQL: SQLAlchemy `text()` with bound parameters; never build SQL with user values.
- Read query results inside the `with engine.begin()` block (`.all()`, `.scalar_one()`).

## Safety

- Never read, print or commit `.env`, and never run tests or scripts that write
  against the app database (`POSTGRES_DB`).
- Never call real financial accounts or aggregators with CS's credentials
  without asking first.
- Branches: `feat/`, `fix/`, `test/`, `docs/`, `chore/`. Open PRs against `main`;
  CS merges.
