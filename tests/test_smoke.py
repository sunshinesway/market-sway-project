"""Smoke tests: confirm the test harness can import app code.

These touch no database and no network, so they always run deterministically.
"""


def test_app_modules_import():
    # Only modules with no import-time side effects (app.main connects to the DB on import).
    from app.portfolio import Portfolio
    from app.transaction import Transaction

    assert Portfolio is not None
    assert Transaction is not None
