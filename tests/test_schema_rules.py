"""Spec 011: rules the database itself enforces (R-TXN-5, R-USER-3, R-SEED-1).

Inserts use raw SQL, not the helpers, so each test controls every column.
"""
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.seed_portfolio import seed_portfolio
from tests.db_helpers import add_instrument, add_portfolio, add_user


@pytest.fixture
def ctx(engine):
    return {
        'engine': engine,
        'portfolio': add_portfolio(engine),
        'aapl': add_instrument(engine, 'AAPL'),
    }


def insert_txn(ctx, txn_type, instrument='aapl', quantity=None, price=None, amount=None):
    """instrument: 'aapl' for the test instrument, None for no instrument."""
    with ctx['engine'].begin() as conn:
        conn.execute(
            text("""
                INSERT INTO transactions (portfolio_id, instrument_id, txn_date, txn_type, quantity, price, amount)
                VALUES (:p, :i, '2026-06-01', :t, :q, :pr, :a)
            """),
            {
                'p': ctx['portfolio'],
                'i': ctx[instrument] if instrument else None,
                't': txn_type,
                'q': None if quantity is None else Decimal(str(quantity)),
                'pr': None if price is None else Decimal(str(price)),
                'a': None if amount is None else Decimal(str(amount)),
            },
        )


# ---- Transactions accepted (R-TXN-1 via R-TXN-5) -------------------------

@pytest.mark.parametrize('kwargs', [
    pytest.param(dict(txn_type='buy', quantity=10, price=100, amount=1000), id='buy'),
    pytest.param(dict(txn_type='sell', quantity=10, price=100, amount=1000), id='sell'),
    pytest.param(dict(txn_type='buy', quantity=0.04375, price=200, amount=8.75), id='fractional buy'),
    pytest.param(dict(txn_type='buy', quantity=1, price=0, amount=1), id='buy at price 0'),
    pytest.param(dict(txn_type='dividend', amount=8.75), id='dividend'),
    pytest.param(dict(txn_type='deposit', instrument=None, amount=20000), id='deposit, no instrument'),
    pytest.param(dict(txn_type='withdrawal', instrument=None, amount=500), id='withdrawal, no instrument'),
    # "—" fields are ignored, so any value is allowed (spec 001, R-TXN-1)
    pytest.param(dict(txn_type='dividend', quantity=0.04375, price=200, amount=8.75), id='dividend with quantity and price'),
    pytest.param(dict(txn_type='deposit', instrument=None, quantity=-1, price=0, amount=100), id='deposit with quantity and price'),
])
# Spec: R-TXN-5
def test_valid_transactions_are_accepted(ctx, kwargs):
    insert_txn(ctx, **kwargs)


# ---- Transactions rejected ------------------------------------------------

@pytest.mark.parametrize('kwargs', [
    # Instrument rule
    pytest.param(dict(txn_type='buy', instrument=None, quantity=10, price=100, amount=1000), id='buy, no instrument'),
    pytest.param(dict(txn_type='sell', instrument=None, quantity=10, price=100, amount=1000), id='sell, no instrument'),
    pytest.param(dict(txn_type='dividend', instrument=None, amount=8.75), id='dividend, no instrument'),
    pytest.param(dict(txn_type='deposit', amount=100), id='deposit with instrument'),
    pytest.param(dict(txn_type='withdrawal', amount=100), id='withdrawal with instrument'),
    # Quantity: required, > 0 for buy/sell
    pytest.param(dict(txn_type='buy', price=100, amount=1000), id='buy, no quantity'),
    pytest.param(dict(txn_type='buy', quantity=0, price=100, amount=1000), id='buy, quantity 0'),
    pytest.param(dict(txn_type='sell', quantity=-5, price=100, amount=500), id='sell, negative quantity'),
    # Price: required, >= 0 for buy/sell
    pytest.param(dict(txn_type='buy', quantity=10, amount=1000), id='buy, no price'),
    pytest.param(dict(txn_type='sell', quantity=10, price=-1, amount=1000), id='sell, negative price'),
    # Amount: required, > 0 for every type
    pytest.param(dict(txn_type='buy', quantity=10, price=100), id='buy, no amount'),
    pytest.param(dict(txn_type='sell', quantity=10, price=100, amount=0), id='sell, amount 0'),
    pytest.param(dict(txn_type='dividend', amount=-8.75), id='dividend, negative amount'),
    pytest.param(dict(txn_type='deposit', instrument=None), id='deposit, no amount'),
    pytest.param(dict(txn_type='withdrawal', instrument=None, amount=0), id='withdrawal, amount 0'),
])
# Spec: R-TXN-5
def test_invalid_transactions_are_rejected(ctx, kwargs):
    with pytest.raises(IntegrityError):
        insert_txn(ctx, **kwargs)


# ---- Owners (R-USER-1, R-USER-3) -----------------------------------------

# Spec: R-USER-1
def test_portfolio_without_owner_is_rejected(engine):
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO portfolios (name) VALUES ('no owner')"))


# Spec: R-USER-3
def test_portfolio_with_unknown_owner_is_rejected(engine):
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO portfolios (name, user_id) VALUES ('ghost', gen_random_uuid())"))


# Spec: R-USER-3
def test_user_who_owns_portfolios_cannot_be_deleted(engine):
    user_id = add_user(engine)
    add_portfolio(engine, user_id=user_id)

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text('DELETE FROM users WHERE id = :id'), {'id': user_id})


# Spec: R-USER-3
def test_user_without_portfolios_can_be_deleted(engine):
    user_id = add_user(engine)
    with engine.begin() as conn:
        conn.execute(text('DELETE FROM users WHERE id = :id'), {'id': user_id})
        assert conn.execute(text('SELECT count(*) FROM users')).scalar_one() == 0


# ---- Seed script (R-SEED-1) ----------------------------------------------

# Spec: R-SEED-1
def test_seed_portfolio_sets_an_owner(engine):
    for symbol in ['AAPL', 'MSFT', 'COST']:
        add_instrument(engine, symbol)

    seed_portfolio(engine)

    with engine.begin() as conn:
        rows = conn.execute(text("""
            SELECT p.user_id, u.id AS owner
            FROM portfolios p LEFT JOIN users u ON u.id = p.user_id
        """)).all()
    assert len(rows) == 1
    assert rows[0].user_id is not None and rows[0].owner == rows[0].user_id
