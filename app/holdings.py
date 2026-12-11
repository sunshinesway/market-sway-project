"""Holdings and cash on any date, with data-quality warnings (spec 001).

The types below are the interface approved in the spec. The function bodies
are CS's to write: replace each `raise NotImplementedError`.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from .transaction import Transaction


@dataclass(frozen=True)
class DataWarning:
    """A problem in otherwise valid data (R-DQ-1)."""
    id: str                         # '<type>:<transaction id>' (R-DQ-6)
    type: str                       # 'negative_cash' | 'negative_position' | 'amount_mismatch' | 'dividend_not_held'
    start: date
    end: date | None                # stretches only: last negative day, or None if still negative at as_of
    symbol: str | None              # None for negative_cash
    transaction_ids: tuple          # the transaction(s) that caused it
    message: str                    # plain English


@dataclass(frozen=True)
class HoldingsSnapshot:
    """What a portfolio held at the end of one day (R-OUT-1)."""
    as_of: date
    positions: dict[str, Decimal]   # non-zero only; may be negative (R-HOLD-6)
    cash: Decimal
    warnings: tuple[DataWarning, ...]  # those starting on or before as_of, in date order


class InvalidTransaction(ValueError):
    """One or more transactions break R-TXN-1 (R-TXN-3, I-1)."""

    def __init__(self, problems: list[tuple[UUID, str]]):
        self.problems = problems
        lines = [f'  transaction {txn_id}: {problem}' for txn_id, problem in problems]
        super().__init__('Invalid transactions (spec 001, R-TXN-1):\n' + '\n'.join(lines))


def holdings_as_of(transactions: list[Transaction], as_of: date) -> HoldingsSnapshot:
    raise NotImplementedError


def holdings_on_dates(transactions: list[Transaction], dates: list[date]) -> list[HoldingsSnapshot]:
    raise NotImplementedError
