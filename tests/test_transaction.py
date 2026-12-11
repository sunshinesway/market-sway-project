"""The Transaction type: an immutable value (spec 001 interface)."""
import dataclasses
from datetime import date
from decimal import Decimal

import pytest

from app.transaction import Transaction


def make(**changes):
    fields = dict(id=None, portfolio_id=None, instrument_id=None, symbol='AAPL',
                  txn_date=date(2026, 6, 1), txn_type='buy',
                  quantity=Decimal('25'), price=Decimal('195.00'), amount=Decimal('4875.00'))
    return Transaction(**(fields | changes))


def test_transactions_cannot_be_changed():
    t = make()
    with pytest.raises(dataclasses.FrozenInstanceError):
        t.quantity = Decimal('1')


def test_transactions_with_the_same_values_are_equal():
    assert make() == make()
    assert make() != make(quantity=Decimal('26'))
