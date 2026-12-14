from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class Transaction:
    """One row of the transactions table, plus the instrument's symbol.

    Frozen: a transaction never changes after it's built, so code that reads it
    can't alter it by accident. Fields keep the order of the old class, so
    positional construction still works.

    Spec 001, R-TXN-1: symbol and instrument_id are None for deposits and
    withdrawals; quantity and price are ignored for non-trades.
    """
    # cash_types = ['deposit', 'withdrawal', 'dividend']
    # share_types = ['buy', 'sell']
    
    id: UUID | None
    portfolio_id: UUID | None
    instrument_id: UUID | None
    symbol: str | None
    txn_date: date
    txn_type: str
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal | None

    def __str__(self):
        return f'tick: {self.symbol}\ttxn_date: {self.txn_date}\ttxn_type: {self.txn_type}\tamt: {self.amount}\tprice: {self.price}\tquantity: {self.quantity}'
