"""Holdings and cash on any date, with data-quality warnings (spec 001).
"""
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from operator import attrgetter
from uuid import UUID
from itertools import groupby

from .transaction import Transaction


@dataclass(frozen=True)
class DataWarning:
    """A problem in otherwise valid data (R-DQ-1)."""
    id: str                         # see spec
    type: str                       # 'negative_cash' | 'negative_position' | 'amount_mismatch' | 'dividend_not_held'
    start: date
    end: date | None                # stretches only: last negative day, or None if still negative at as_of
    symbol: str | None              # None for negative_cash
    transaction_ids: tuple          # the transaction(s) that caused it, as needed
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

def invalid_checks(problems, t: Transaction) -> tuple[UUID|None, str] | None:
    # if t.id == None: return (None, 'no ID')
    
    # valid type
    if t.txn_type not in t.valid_types: 
        return (t.id, f'invalid transaction type: {t.txn_type}')

    # amount problem: req, > 0
    if t.amount == None:
        return (t.id, 'no amount')
    if t.amount <= 0:
        return (t.id, f'amount invalid: {t.amount}')
        
    # instrument problem
    if t.txn_type in ['buy', 'sell', 'dividend'] and not t.symbol:
        return (t.id, f'{t.txn_type}, no instrument')
    elif t.txn_type in ['deposit', 'withdrawal'] and t.symbol: 
        return (t.id, f'{t.txn_type}, with instrument')

    # buy/sell specific: quantity, price
    if t.txn_type in ['buy', 'sell']:
        if t.quantity == None:
            return (t.id, f'{t.txn_type}, no quantity')
        if t.quantity <= 0:
            return (t.id, f'sell, quantity <= 0 : {t.quantity}')
        if t.price == None:
            return (t.id, f'{t.txn_type}, no price')
        if t.price < 0:
            return (t.id, f'{t.txn_type}, price < 0 : ${t.price}')
        # if t.price == 0 and t.txn_type == 'sell': # buy @ $0.00 allowed
        #     return (t.id, f'sell, price == 0 : ${t.price}')
        

def open_warning_checks(open_warnings: dict[str, DataWarning], curr_day, cash, pos) -> list[DataWarning]:
    closed = []
    txn_date = curr_day[0].txn_date
    date_str = txn_date.strftime('%Y-%m-%d')
    prev_day_date = txn_date - timedelta(days=1)

    # negative_cash
    # close open negative_cash warning
    if cash >= 0 and 'cash' in open_warnings:
        prev_warning = open_warnings['cash']
        cash_warning = replace(prev_warning, end=prev_day_date)
        closed.append(cash_warning)
        open_warnings.pop('cash')
    # open new negative_cash warning
    elif cash < 0 and 'cash' not in open_warnings:
        # negative_cash:2026-07-20
        id = f'negative_cash:{date_str}'
        msg = f'Negative cash value: {cash}'
        cash_warning = DataWarning(id=id, type='negative_cash', start=txn_date, end=None, symbol=None, transaction_ids=(), message=msg)
        open_warnings['cash'] = cash_warning
    # else: cash < 0 and n_c warning already open, ignore

    # negative_positions
    for symbol, position in pos.items():
        # close open negative_position warning
        if position >= 0 and symbol in open_warnings:
            prev_warning = open_warnings[symbol]
            pos_warning = replace(prev_warning, end=prev_day_date)
            closed.append(pos_warning)
            open_warnings.pop(symbol)
        # open new negative_position warning
        elif position < 0 and symbol not in open_warnings:
            # get relevant transactions
            t_ids = []
            for t in curr_day:
                # print(f'SYMBOL: {t.symbol}\tTYPE: {t.txn_type}\t{t.id}')
                if (t.txn_type == 'buy' or t.txn_type == 'sell') and t.symbol == symbol:
                    t_ids.append(t.id)
                    # print(f'\tadded {t.id}')

            # negative_position:AAPL:2026-06-02
            id = f'negative_position:{symbol}:{date_str}'
            msg = f'Negative postion value for {symbol}: {position}'
            t_ids.sort()
            pos_warning = DataWarning(id=id, type='negative_position', start=txn_date, end=None, symbol=symbol, transaction_ids=tuple(t_ids), message=msg)
            open_warnings[symbol] = pos_warning

         # else: pos < 0 and n_p warning already open, ignore


    return closed


def holdings_as_of(transactions: list[Transaction], as_of: date) -> HoldingsSnapshot:
    problems = []
    sort_trans = sorted(transactions, key=attrgetter('txn_date'))

    snap_positions = dict()
    snap_cash = Decimal('0')

    # negative_cash, negative_position warnings only
    open_warnings = dict() # 'cash': DW, 'symbol': DW
    closed_warnings = []

    for day, same_day in groupby(sort_trans, key=attrgetter('txn_date')):
        # print(f'DAY: {day}')
        # print(f'OPEN_WARNINGS: {open_warnings}')
        # if day > as_of: break
        curr_day = []
        div_warn = {}
        
        for t in same_day:
            curr_day.append(t)

            # check for invalid transactions past as_of
            p = invalid_checks(problems, t)
            if p: 
                problems.append(p)
                continue
            
            if t.txn_date <= as_of and t.amount: # ignore transaction otherwise
                # print(t)
                # calc cash
                if t.txn_type in ['deposit', 'dividend', 'sell']:
                    snap_cash += t.amount
                    # dividend_not_held check
                    if t.txn_type == 'dividend' and t.symbol not in snap_positions: # new potential warning:
                        if t.symbol not in div_warn:
                            div_warn[t.symbol] = []
                        div_warn[t.symbol].append(t.id)
                        
                elif t.txn_type in  ['withdrawal', 'buy']:
                    snap_cash -= t.amount
                else: # error
                    continue

                # calc positions
                if t.txn_type in ['buy', 'sell'] and t.quantity and t.symbol and (t.price != None):
                    if t.symbol not in snap_positions:
                        snap_positions[t.symbol] = 0

                    if t.txn_type == 'buy':
                        snap_positions[t.symbol] += t.quantity
                    elif t.txn_type == 'sell':
                        snap_positions[t.symbol] -= t.quantity

                    # amount_mismatch: check amount = quantity * price
                    check_amt = (t.quantity * t.price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                    if check_amt != t.amount: # new warning
                        # amount_mismatch:transaction_id
                        w_id = f'amount_mismatch:{t.id}'
                        msg = f'Amount mismatch - expected {check_amt}, recvd {t.amount}'
                        # print(msg)
                        amt_warning = DataWarning(id=w_id, type='amount_mismatch', start=t.txn_date, end=None, symbol=t.symbol, transaction_ids=tuple([t.id]), message=msg)
                        closed_warnings.append(amt_warning)

        
        if day <= as_of: # do not continue these checks after as_of
            # check state, add any completed warnings
            closed_warnings.extend(open_warning_checks(open_warnings, curr_day, snap_cash, snap_positions))

            # dividend_not_held check
            for symbol, t_ids in div_warn.items():
                if symbol not in snap_positions:
                    for t_id in t_ids:
                        # dividend_not_held:transaction_id
                        w_id = f'dividend_not_held:{t_id}'
                        msg = f'Dividend received for {symbol}, not held'
                        div_warning = DataWarning(id=w_id, type='dividend_not_held', start=day, end=None, symbol=symbol, transaction_ids=tuple([t_id]), message=msg)
                        closed_warnings.append(div_warning)
                    
            # remove 0 positions at EOD
            for symbol in list(snap_positions.keys()):
                if snap_positions[symbol] == 0: snap_positions.pop(symbol)
            
    # add remaining open warnings
    for warning in open_warnings.values():
        closed_warnings.append(warning)

    # warnings should be returned in order of start date
    sorted_warnings = sorted(closed_warnings, key=attrgetter('start'))

    if problems:
        invalid_transaction = InvalidTransaction(problems=problems)
        raise invalid_transaction
        
    return HoldingsSnapshot(as_of, snap_positions, Decimal(snap_cash), tuple(sorted_warnings))



def holdings_on_dates(transactions: list[Transaction], dates: list[date]) -> list[HoldingsSnapshot]:
    snaps = []
    for d in dates:
        date_snap = holdings_as_of(transactions=transactions, as_of=d)
        snaps.append(date_snap)

    return snaps

    
        
        
