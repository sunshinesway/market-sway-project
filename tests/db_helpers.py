"""Helpers for putting known, hand-made data into the test database.

Prices use round numbers so expected values in tests can be worked out by hand.
Never call yfinance from tests: real market data changes and needs the network.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import text


def _to_date(d):
    return date.fromisoformat(d) if isinstance(d, str) else d


def add_instrument(engine, symbol, name=None, asset_class='equity', currency='USD'):
    """Insert an instrument and return its id."""
    with engine.begin() as conn:
        return conn.execute(
            text("""
                INSERT INTO instruments (symbol, name, asset_class, currency)
                VALUES (:symbol, :name, :asset_class, :currency)
                RETURNING id
            """),
            {'symbol': symbol, 'name': name or symbol, 'asset_class': asset_class, 'currency': currency},
        ).scalar_one()


def add_prices(engine, instrument_id, closes):
    """Insert daily closes, e.g. {'2026-06-01': 100, '2026-06-02': 110}.

    open/high/low are set equal to close; tests only rely on close.
    """
    rows = [
        {
            'instrument_id': instrument_id,
            'price_date': _to_date(d),
            'price': Decimal(str(close)),
        }
        for d, close in closes.items()
    ]
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO prices (instrument_id, price_date, open, high, low, close, volume)
                VALUES (:instrument_id, :price_date, :price, :price, :price, :price, 0)
            """),
            rows,
        )


def add_portfolio(engine, name='test portfolio', base_currency='USD'):
    """Insert a portfolio and return its id."""
    with engine.begin() as conn:
        return conn.execute(
            text('INSERT INTO portfolios (name, base_currency) VALUES (:name, :ccy) RETURNING id'),
            {'name': name, 'ccy': base_currency},
        ).scalar_one()


def add_transaction(engine, portfolio_id, instrument_id, txn_date, txn_type,
                    quantity=None, price=None, amount=None):
    """Insert a transaction and return its id. amount defaults to quantity * price."""
    if amount is None and quantity is not None and price is not None:
        amount = Decimal(str(quantity)) * Decimal(str(price))
    with engine.begin() as conn:
        return conn.execute(
            text("""
                INSERT INTO transactions
                    (portfolio_id, instrument_id, txn_date, txn_type, quantity, price, amount)
                VALUES (:portfolio_id, :instrument_id, :txn_date, :txn_type, :quantity, :price, :amount)
                RETURNING id
            """),
            {
                'portfolio_id': portfolio_id,
                'instrument_id': instrument_id,
                'txn_date': _to_date(txn_date),
                'txn_type': txn_type,
                'quantity': quantity,
                'price': price,
                'amount': amount,
            },
        ).scalar_one()
