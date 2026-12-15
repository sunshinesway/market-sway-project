"""Holdings and cash on any date, with data-quality warnings (spec 001).

The types below are the interface approved in the spec. The function bodies
are CS's to write: replace each `raise NotImplementedError`.
"""
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from operator import attrgetter
from uuid import UUID
from itertools import groupby

from sqlalchemy import FallbackAsyncAdaptedQueuePool
from sqlalchemy.sql.expression import true
from sqlalchemy.util.langhelpers import symbol

# from sqlalchemy.sql.operators import as_
from transaction import Transaction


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

def warning_checks(open: dict[str, DataWarning], curr_day, cash, pos) -> list[DataWarning]:
    closed = []
    txn_date = curr_day[0]
    date_str = txn_date.strftime('%Y-%m-%d')
    prev_day_date = txn_date - timedelta(days=1)

    # negative_cash
    # close open negative_cash warning
    if cash >= 0 and open['cash']:
        prev_warning = open['cash']
        cash_warning = replace(prev_warning, end=prev_day_date)
        closed.append(cash_warning)
        open.pop('cash')
    # open new negative_cash warning
    elif cash < 0 and not open['cash']:
        # negative_cash:2026-07-20
        id = f'negative_cash:{date_str}'
        msg = 'negative cash value: ' + cash
        cash_warning = DataWarning(id=id, type='negative_cash', start=txn_date, end=None, symbol=None, transaction_ids=(), message=msg)
        open['cash'] = cash_warning
   # else: cash < 0 and n_c warning already open, ignore 

    # negative_positions
    for symbol, position in pos.items():
        # close open negative_position warning
        if position >= 0 and open[symbol]:
            prev_warning = open[symbol]
            pos_warning = replace(prev_warning, end=prev_day_date)
            closed.append(pos_warning)
            open.pop(symbol)
        # open new negative_position warning
        elif position < 0 and not open[symbol]:
            # get relevant transactions
            t_ids = []
            for t in curr_day:
                if (t.txn_type == 'buy' or t.txn_type == 'sell') and t.symbol == symbol:
                    t_ids.append(t.id)
            
            # negative_position:AAPL:2026-06-02
            id = f'negative_position:{symbol}:{date_str}'
            msg = f'negative postion value for {symbol}: {position}' 
            pos_warning = DataWarning(id=id, type='negative_position', start=txn_date, end=None, symbol=None, transaction_ids=tuple(t_ids), message=msg)
            open[symbol] = pos_warning
    
    # amount_mismatch: check amount = quantity * price
    check_amt = round(t.quantity * t.price, 2)
    if check_amt != t.amount:
        a_m = True

    # dividend_not_held
    

    return closed

    p = Point(1, 2)
    q = replace(p, y=5)

def holdings_as_of(transactions: list[Transaction], as_of: date) -> HoldingsSnapshot:
    sort_trans = sorted(transactions, key=attrgetter('txn_date'))

    negative_cash = [False, 0, []] # Bool, start_date, (ids)
    negative_positions = {} # symbol: [bool, start_date, end_date, (ids)]
    amt_mismatch = [False, 0, 0] # Bool, symbol, date, (id)
    div_not_held = [False, 0, 0, 0] # Bool, symbol, date, (id)

    snap_positions = dict()
    snap_cash = 0
    
    # negative_cash, negative_position warnings only
    # 'cash': DW, 'symbol': DW
    open_warnings = dict()
    closed_warnings = []
    
    for day, same_day in groupby(sort_trans, key=attrgetter('txn_date')):
        if day > as_of: break
        curr_day = []
        
        for t in same_day:
            curr_day.append(t)
            
            if t.txn_date <= as_of and t.amount: # ignore transaction otherwise                  
                    
                # calc cash
                if t.txn_type in ['deposit', 'dividend', 'sell']:
                    snap_cash += t.amount
                elif t.txn_type in  ['withdrawal', 'buy']:
                    snap_cash -= t.amount
                else: # error
                    continue  

                # calc positions
                if t.txn_type in ['buy', 'sell'] and t.quantity and t.symbol:                  
                    if not snap_positions[t.symbol]:
                        snap_positions[t.symbol] = 0
                    
                    if t.txn_type == 'buy':
                        snap_positions[t.symbol] += t.quantity
                    elif t.txn_type == 'sell':
                        snap_positions[t.symbol] -= t.quantity

        # check state, add any completed warnings 
        closed_warnings.extend(warning_checks(open_warnings, curr_day, snap_cash, snap_positions))
                
    return HoldingsSnapshot(as_of, {}, Decimal(0), ())

    # snap_positions = dict(str, Decimal)
    # snap_cash = 0

    # for t in transactions:
    #     if t.txn_date <= as_of and t.amount: # ignore transaction otherwise
    #         if t.txn_type in ['deposit', 'dividend', 'sell']:
    #             snap_cash += t.amount
    #         elif t.txn_type in  ['withdrawal', 'buy']:
    #             snap_cash -= t.amount
    #         else: # error
    #             continue

    #         if snap_cash < 0:
                

    #         if t.quantity and t.symbol:
    #             if not snap_positions[t.symbol]:
    #                 snap_positions[t.symbol] = 0
                    
    #             if t.txn_type == 'buy':
    #                 snap_positions[t.symbol] += t.quantity
    #             elif t.txn_type == 'sell':
    #                 snap_positions[t.symbol] -= t.quantity

            

                    
        
    # raise NotImplementedError


def holdings_on_dates(transactions: list[Transaction], dates: list[date]) -> list[HoldingsSnapshot]:
    raise NotImplementedError


# def uid(n):
#     return UUID(int=n)


# def day(iso):
#     return date.fromisoformat(iso)


# def dec(value):
#     return None if value is None else Decimal(str(value))


# def txn(n, txn_date, txn_type, symbol=None, quantity=None, price=None, amount=None):
#     return Transaction(
#         id=uid(n), portfolio_id=None, instrument_id=None, symbol=symbol,
#         txn_date=day(txn_date), txn_type=txn_type,
#         quantity=dec(quantity), price=dec(price), amount=dec(amount),
#     )


# def deposit(n, d, amount):
#     return txn(n, d, 'deposit', amount=amount)


# def withdrawal(n, d, amount):
#     return txn(n, d, 'withdrawal', amount=amount)


# def buy(n, d, symbol, quantity, price, amount):
#     return txn(n, d, 'buy', symbol, quantity, price, amount)


# def sell(n, d, symbol, quantity, price, amount):
#     return txn(n, d, 'sell', symbol, quantity, price, amount)


# def dividend(n, d, symbol, amount):
#     return txn(n, d, 'dividend', symbol, amount=amount)


# def positions(**quantities):
#     return {symbol: Decimal(q) for symbol, q in quantities.items()}


# def wid(warning_type, n):
#     return f'{warning_type}:{uid(n)}'


# def summary(w):
#     """Every field except the message, whose wording is CS's to choose."""
#     return (w.id, w.type, w.start, w.end, w.symbol, w.transaction_ids)


# WORKED_EXAMPLE = [
#     deposit(1, '2026-05-29', '20000.00'),
#     buy(2, '2026-06-01', 'AAPL', 25, '195.00', '4875.00'),
#     buy(3, '2026-06-15', 'MSFT', 15, '415.00', '6225.00'),
#     buy(4, '2026-07-01', 'COST', 10, '850.00', '8500.00'),
#     buy(5, '2026-07-20', 'AAPL', 10, '200.00', '2000.00'),
#     sell(6, '2026-08-10', 'MSFT', 5, '430.00', '2150.00'),
#     dividend(7, '2026-08-25', 'AAPL', '8.75'),
#     buy(8, '2026-08-25', 'AAPL', '0.04375', '200.00', '8.75'),  # reinvested
# ]

# shuffled = [WORKED_EXAMPLE[i] for i in (4, 0, 7, 2, 6, 1, 5, 3)]

# holdings_as_of(WORKED_EXAMPLE, day('2026-08-25'))
# print()
# holdings_as_of(shuffled, day('2026-08-25'))