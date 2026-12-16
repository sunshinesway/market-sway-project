"""Spec 001: holdings and cash (app/holdings.py).

Pure logic: no database, no network, fixed dates. Expected values are worked
out by hand; the worked example is the table in the spec.

Transactions get small fixed IDs (uid(1) = 00000000-...-000000000001), so
warning IDs (R-DQ-6) can be written out exactly.
"""
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from app.holdings import HoldingsSnapshot, InvalidTransaction, holdings_as_of, holdings_on_dates
from app.transaction import Transaction

# ---- Helpers ---------------------------------------------------------------

def uid(n):
    return UUID(int=n)


def day(iso):
    return date.fromisoformat(iso)


def dec(value):
    return None if value is None else Decimal(str(value))


def txn(n, txn_date, txn_type, symbol=None, quantity=None, price=None, amount=None):
    return Transaction(
        id=uid(n), portfolio_id=None, instrument_id=None, symbol=symbol,
        txn_date=day(txn_date), txn_type=txn_type,
        quantity=dec(quantity), price=dec(price), amount=dec(amount),
    )


def deposit(n, d, amount):
    return txn(n, d, 'deposit', amount=amount)


def withdrawal(n, d, amount):
    return txn(n, d, 'withdrawal', amount=amount)


def buy(n, d, symbol, quantity, price, amount):
    return txn(n, d, 'buy', symbol, quantity, price, amount)


def sell(n, d, symbol, quantity, price, amount):
    return txn(n, d, 'sell', symbol, quantity, price, amount)


def dividend(n, d, symbol, amount):
    return txn(n, d, 'dividend', symbol, amount=amount)


def positions(**quantities):
    return {symbol: Decimal(q) for symbol, q in quantities.items()}


def wid(warning_type, n):
    """ID of a warning caused by one transaction (R-DQ-6)."""
    return f'{warning_type}:{uid(n)}'


def cash_wid(start):
    return f'negative_cash:{start}'


def position_wid(symbol, start):
    return f'negative_position:{symbol}:{start}'


def summary(w):
    """Every field except the message, whose wording is CS's to choose."""
    return (w.id, w.type, w.start, w.end, w.symbol, w.transaction_ids)


# ---- Worked example (spec 001) ----------------------------------------------

WORKED_EXAMPLE = [
    deposit(1, '2026-05-29', '20000.00'),
    buy(2, '2026-06-01', 'AAPL', 25, '195.00', '4875.00'),
    buy(3, '2026-06-15', 'MSFT', 15, '415.00', '6225.00'),
    buy(4, '2026-07-01', 'COST', 10, '850.00', '8500.00'),
    buy(5, '2026-07-20', 'AAPL', 10, '200.00', '2000.00'),
    sell(6, '2026-08-10', 'MSFT', 5, '430.00', '2150.00'),
    dividend(7, '2026-08-25', 'AAPL', '8.75'),
    buy(8, '2026-08-25', 'AAPL', '0.04375', '200.00', '8.75'),  # reinvested
]


@pytest.mark.parametrize('as_of, expected_positions, expected_cash', [
    pytest.param('2026-05-28', {}, '0', id='before the first transaction'),
    pytest.param('2026-05-29', {}, '20000.00', id='deposit'),
    pytest.param('2026-06-01', positions(AAPL='25'), '15125.00', id='first buy'),
    pytest.param('2026-07-01', positions(AAPL='25', MSFT='15', COST='10'), '400.00', id='three positions'),
    pytest.param('2026-07-20', positions(AAPL='35', MSFT='15', COST='10'), '-1600.00', id='cash goes negative'),
    pytest.param('2026-08-10', positions(AAPL='35', MSFT='10', COST='10'), '550.00', id='sell, cash recovers'),
    pytest.param('2026-08-25', positions(AAPL='35.04375', MSFT='10', COST='10'), '550.00', id='reinvested dividend'),
])
# Spec: R-OUT-1, R-HOLD-5, R-CASH-4, R-TXN-4
def test_worked_example(as_of, expected_positions, expected_cash):
    snap = holdings_as_of(WORKED_EXAMPLE, day(as_of))

    assert isinstance(snap, HoldingsSnapshot)
    assert snap.as_of == day(as_of)
    assert snap.positions == expected_positions
    assert snap.cash == Decimal(expected_cash)


# Spec: R-MONEY-1
def test_money_and_quantities_are_decimals():
    snap = holdings_as_of(WORKED_EXAMPLE, day('2026-08-25'))
    assert isinstance(snap.cash, Decimal)
    assert all(isinstance(q, Decimal) for q in snap.positions.values())


# Spec: R-DQ-2, R-DQ-6, I-2
def test_worked_example_negative_cash_warning():
    before = holdings_as_of(WORKED_EXAMPLE, day('2026-07-19'))
    during = holdings_as_of(WORKED_EXAMPLE, day('2026-07-20'))
    after = holdings_as_of(WORKED_EXAMPLE, day('2026-08-25'))

    assert before.warnings == ()
    # Still negative on 07-20, so no end date yet.
    assert [summary(w) for w in during.warnings] == [
        (cash_wid('2026-07-20'), 'negative_cash', day('2026-07-20'), None, None, ()),
    ]
    # Recovered on 08-10, so the last negative day is 08-09.
    assert [summary(w) for w in after.warnings] == [
        (cash_wid('2026-07-20'), 'negative_cash', day('2026-07-20'), day('2026-08-09'), None, ()),
    ]


# ---- Order and dates (R-HOLD-1, R-HOLD-4, R-OUT-2) --------------------------

@pytest.mark.parametrize('as_of', ['2026-07-20', '2026-08-25'])
# Spec: R-HOLD-1, R-HOLD-4
def test_transaction_order_does_not_matter(as_of):
    in_order = holdings_as_of(WORKED_EXAMPLE, day(as_of))
    shuffled = [WORKED_EXAMPLE[i] for i in (4, 0, 7, 2, 6, 1, 5, 3)]

    assert holdings_as_of(list(reversed(WORKED_EXAMPLE)), day(as_of)) == in_order
    assert holdings_as_of(shuffled, day(as_of)) == in_order


# Spec: R-OUT-2, I-4
def test_holdings_on_dates_returns_one_snapshot_per_date_in_the_callers_order():
    dates = [day('2026-08-25'), day('2026-05-28'), day('2026-07-20')]

    snaps = holdings_on_dates(WORKED_EXAMPLE, dates)

    assert [s.as_of for s in snaps] == dates
    assert snaps == [holdings_as_of(WORKED_EXAMPLE, d) for d in dates]


# Spec: R-OUT-2
def test_holdings_on_no_dates_is_an_empty_list():
    assert holdings_on_dates(WORKED_EXAMPLE, []) == []


# Spec: R-HOLD-5
def test_empty_portfolio():
    snap = holdings_as_of([], day('2026-06-01'))
    assert snap.positions == {}
    assert snap.cash == Decimal('0')
    assert snap.warnings == ()


# ---- Positions ----------------------------------------------------------------

# Spec: R-HOLD-2
def test_position_sold_to_zero_disappears_then_reappears_when_bought_again():
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-01', 'MSFT', 10, '400.00', '4000.00'),
        sell(3, '2026-06-10', 'MSFT', 10, '410.00', '4100.00'),
        buy(4, '2026-06-20', 'MSFT', 5, '420.00', '2100.00'),
    ]

    assert holdings_as_of(txns, day('2026-06-10')).positions == {}  # not {'MSFT': 0}
    assert holdings_as_of(txns, day('2026-06-20')).positions == positions(MSFT='5')


# Spec: R-HOLD-4
def test_several_transactions_of_one_instrument_on_one_day():
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-01', 'AAPL', 10, '100.00', '1000.00'),
        sell(3, '2026-06-01', 'AAPL', 3, '100.00', '300.00'),
        buy(4, '2026-06-01', 'AAPL', 5, '100.00', '500.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-01'))
    assert snap.positions == positions(AAPL='12')
    assert snap.cash == Decimal('8800.00')


# Spec: R-TXN-4
def test_fractional_quantities_are_not_rounded():
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        buy(2, '2026-06-01', 'AAPL', '0.123456', '187.33', '23.13'),
    ]
    assert holdings_as_of(txns, day('2026-06-01')).positions == positions(AAPL='0.123456')


@pytest.mark.parametrize('cash_txn', [
    pytest.param(dividend(3, '2026-06-02', 'AAPL', '5.00'), id='dividend'),
    pytest.param(deposit(3, '2026-06-02', '500.00'), id='deposit'),
    pytest.param(withdrawal(3, '2026-06-02', '50.00'), id='withdrawal'),
    # "—" in R-TXN-1 means ignored, even when a value is there.
    pytest.param(txn(3, '2026-06-02', 'dividend', 'AAPL', 99, '1.00', '5.00'), id='dividend with quantity and price'),
    pytest.param(txn(3, '2026-06-02', 'deposit', None, 99, '1.00', '500.00'), id='deposit with quantity and price'),
])
# Spec: R-HOLD-3, R-TXN-1
def test_cash_only_transactions_do_not_change_quantities(cash_txn):
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-01', 'AAPL', 10, '100.00', '1000.00'),
        cash_txn,
    ]
    assert holdings_as_of(txns, day('2026-06-02')).positions == positions(AAPL='10')


# ---- Cash ---------------------------------------------------------------------

# Spec: R-CASH-1, R-TXN-2
def test_each_type_moves_cash_in_its_own_direction():
    txns = [
        deposit(1, '2026-06-01', '1000.00'),                      # +1000.00
        buy(2, '2026-06-02', 'AAPL', 2, '100.00', '200.00'),      # -200.00
        sell(3, '2026-06-03', 'AAPL', 1, '120.00', '120.00'),     # +120.00
        dividend(4, '2026-06-04', 'AAPL', '0.50'),                # +0.50
        withdrawal(5, '2026-06-05', '300.00'),                    # -300.00
    ]
    assert holdings_as_of(txns, day('2026-06-05')).cash == Decimal('620.50')


# Spec: R-HOLD-4
def test_deposit_and_buy_on_the_same_day_leave_no_warning():
    # The buy is listed (and numbered) first; end-of-day cash is exactly 0.
    txns = [
        buy(1, '2026-06-01', 'AAPL', 10, '100.00', '1000.00'),
        deposit(2, '2026-06-01', '1000.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-01'))
    assert snap.cash == Decimal('0')
    assert snap.warnings == ()


# Spec: R-DQ-2
def test_cash_negative_twice_gives_two_warnings():
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        withdrawal(2, '2026-06-02', '150.00'),   # -50
        deposit(3, '2026-06-04', '100.00'),      # +50, recovered
        withdrawal(4, '2026-06-06', '80.00'),    # -30 again
    ]
    snap = holdings_as_of(txns, day('2026-06-10'))
    assert snap.cash == Decimal('-30.00')
    assert [summary(w) for w in snap.warnings] == [
        (cash_wid('2026-06-02'), 'negative_cash', day('2026-06-02'), day('2026-06-03'), None, ()),
        (cash_wid('2026-06-06'), 'negative_cash', day('2026-06-06'), None, None, ()),
    ]


# Spec: R-DQ-6
def test_negative_cash_warning_names_the_day_not_a_transaction():
    # Several transactions on the day cash goes negative: the warning still
    # lists none of them, and its ID is the start date.
    txns = [
        deposit(10, '2026-06-01', '100.00'),
        deposit(1, '2026-06-02', '20.00'),
        withdrawal(7, '2026-06-02', '100.00'),
        withdrawal(3, '2026-06-02', '70.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-02'))
    assert snap.cash == Decimal('-50.00')
    assert [(w.id, w.transaction_ids) for w in snap.warnings] == [(cash_wid('2026-06-02'), ())]


# ---- Overselling (R-HOLD-6, R-DQ-3) ------------------------------------------

# Spec: R-HOLD-6, R-DQ-3
def test_selling_more_than_held_gives_a_negative_position_and_a_warning():
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-01', 'AAPL', 10, '100.00', '1000.00'),
        sell(3, '2026-06-02', 'AAPL', 15, '100.00', '1500.00'),
        buy(4, '2026-06-05', 'AAPL', 5, '100.00', '500.00'),
    ]

    during = holdings_as_of(txns, day('2026-06-02'))
    assert during.positions == positions(AAPL='-5')
    assert [summary(w) for w in during.warnings] == [
        (position_wid('AAPL', '2026-06-02'), 'negative_position', day('2026-06-02'), None, 'AAPL', (uid(3),)),
    ]

    # Bought back to exactly 0: the position disappears and the stretch ends.
    after = holdings_as_of(txns, day('2026-06-05'))
    assert after.positions == {}
    assert [summary(w) for w in after.warnings] == [
        (position_wid('AAPL', '2026-06-02'), 'negative_position', day('2026-06-02'), day('2026-06-04'), 'AAPL', (uid(3),)),
    ]


# Spec: R-DQ-6, I-5
def test_negative_position_lists_every_transaction_in_that_symbol_on_the_start_day():
    txns = [
        deposit(10, '2026-06-01', '10000.00'),
        buy(11, '2026-06-01', 'AAPL', 10, '100.00', '1000.00'),   # earlier day: not listed
        sell(8, '2026-06-02', 'AAPL', 6, '100.00', '600.00'),
        buy(2, '2026-06-02', 'AAPL', 1, '100.00', '100.00'),      # a buy that day: listed
        sell(4, '2026-06-02', 'AAPL', 6, '100.00', '600.00'),
        buy(1, '2026-06-02', 'MSFT', 1, '100.00', '100.00'),      # other symbol: not listed
        deposit(3, '2026-06-02', '50.00'),                         # cash only: not listed
    ]
    snap = holdings_as_of(txns, day('2026-06-02'))
    assert snap.positions == positions(AAPL='-1', MSFT='1')
    assert [(w.id, w.transaction_ids) for w in snap.warnings] == [
        (position_wid('AAPL', '2026-06-02'), (uid(2), uid(4), uid(8))),   # sorted by ID
    ]


# ---- Amount mismatch (R-CASH-4, R-DQ-4) --------------------------------------

@pytest.mark.parametrize('trade', [buy, sell])
# Spec: R-CASH-4, R-DQ-4
def test_amount_mismatch_uses_the_amount_and_warns(trade):
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-01', 'AAPL', 20, '100.00', '2000.00'),
        trade(3, '2026-06-02', 'AAPL', 10, '100.00', '1000.50'),   # 10 x 100.00 = 1000.00
    ]
    snap = holdings_as_of(txns, day('2026-06-02'))

    expected_cash = {'buy': '6999.50', 'sell': '9000.50'}[trade.__name__]   # 8000.00 -/+ 1000.50
    assert snap.cash == Decimal(expected_cash)
    assert [summary(w) for w in snap.warnings] == [
        (wid('amount_mismatch', 3), 'amount_mismatch', day('2026-06-02'), None, 'AAPL', (uid(3),)),
    ]
    assert snap.warnings[0].message.strip()


@pytest.mark.parametrize('quantity, price, amount, warns', [
    # Spec example: 0.123456 x 187.33 = 23.12701248, rounds to 23.13.
    pytest.param('0.123456', '187.33', '23.13', False, id='rounds to the amount'),
    pytest.param('0.123456', '187.33', '23.12', True, id='one cent off'),
    # 1 x 0.125 = 0.125: half-up gives 0.13. (Python's default rounding,
    # half-even, would give 0.12.)
    pytest.param('1', '0.125', '0.13', False, id='half-up'),
    pytest.param('1', '0.125', '0.12', True, id='not half-even'),
])
# Spec: R-DQ-4
def test_amount_mismatch_compares_against_quantity_times_price_rounded_half_up(quantity, price, amount, warns):
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        buy(2, '2026-06-01', 'AAPL', quantity, price, amount),
    ]
    snap = holdings_as_of(txns, day('2026-06-01'))
    assert [w.type for w in snap.warnings] == (['amount_mismatch'] if warns else [])


# Spec: R-OUT-1
def test_warnings_after_as_of_are_not_included():
    txns = [
        deposit(1, '2026-06-01', '10000.00'),
        buy(2, '2026-06-10', 'AAPL', 10, '100.00', '1000.01'),
    ]
    assert holdings_as_of(txns, day('2026-06-05')).warnings == ()
    assert [w.type for w in holdings_as_of(txns, day('2026-06-10')).warnings] == ['amount_mismatch']


# ---- Dividend not held (R-DQ-5) ------------------------------------------------

# Spec: R-DQ-5
def test_dividend_on_an_instrument_never_held():
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        dividend(2, '2026-06-05', 'MSFT', '3.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-05'))
    assert snap.cash == Decimal('103.00')   # still counted (R-DQ-1: warn, don't drop)
    assert snap.positions == {}
    assert [summary(w) for w in snap.warnings] == [
        (wid('dividend_not_held', 2), 'dividend_not_held', day('2026-06-05'), None, 'MSFT', (uid(2),)),
    ]


# Spec: R-DQ-5
def test_dividend_after_the_position_was_sold_out():
    txns = [
        deposit(1, '2026-06-01', '1000.00'),
        buy(2, '2026-06-01', 'MSFT', 1, '400.00', '400.00'),
        sell(3, '2026-06-10', 'MSFT', 1, '400.00', '400.00'),
        dividend(4, '2026-06-15', 'MSFT', '0.75'),
    ]
    snap = holdings_as_of(txns, day('2026-06-15'))
    assert [w.id for w in snap.warnings] == [wid('dividend_not_held', 4)]


@pytest.mark.parametrize('first_buy_listed_first', [True, False], ids=['buy listed first', 'dividend listed first'])
# Spec: R-DQ-5, R-HOLD-4
def test_dividend_on_the_day_of_the_first_buy_is_held_in_any_order(first_buy_listed_first):
    first_buy = buy(2, '2026-06-01', 'MSFT', 1, '400.00', '400.00')
    div = dividend(3, '2026-06-01', 'MSFT', '0.75')
    same_day = [first_buy, div] if first_buy_listed_first else [div, first_buy]

    snap = holdings_as_of([deposit(1, '2026-05-29', '1000.00'), *same_day], day('2026-06-01'))
    assert snap.warnings == ()


@pytest.mark.parametrize('sell_listed_first', [True, False], ids=['sell listed first', 'dividend listed first'])
# Spec: R-DQ-5, R-HOLD-4
def test_dividend_on_the_day_the_position_is_sold_out_is_held(sell_listed_first):
    sell_out = sell(3, '2026-06-10', 'MSFT', 1, '400.00', '400.00')
    div = dividend(4, '2026-06-10', 'MSFT', '0.75')
    same_day = [sell_out, div] if sell_listed_first else [div, sell_out]
    txns = [
        deposit(1, '2026-06-01', '1000.00'),
        buy(2, '2026-06-01', 'MSFT', 1, '400.00', '400.00'),
        *same_day,
    ]

    snap = holdings_as_of(txns, day('2026-06-10'))
    assert snap.positions == {}
    assert snap.warnings == ()


# Spec: R-DQ-5
def test_two_dividends_on_an_unheld_instrument_on_one_day_give_two_warnings():
    # e.g. a special dividend paid alongside the regular one
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        dividend(2, '2026-06-05', 'MSFT', '0.75'),
        dividend(3, '2026-06-05', 'MSFT', '2.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-05'))
    assert sorted(w.id for w in snap.warnings) == [wid('dividend_not_held', 2), wid('dividend_not_held', 3)]


# Spec: R-DQ-5, R-DQ-3
def test_dividend_while_the_position_is_negative_counts_as_held():
    txns = [
        deposit(1, '2026-06-01', '1000.00'),
        sell(2, '2026-06-01', 'MSFT', 1, '400.00', '400.00'),   # oversold: -1
        dividend(3, '2026-06-05', 'MSFT', '0.75'),
    ]
    snap = holdings_as_of(txns, day('2026-06-05'))
    assert [w.type for w in snap.warnings] == ['negative_position']


# ---- Malformed transactions (R-TXN-1, R-TXN-3, I-1) ----------------------------

MALFORMED = [
    # Instrument (the symbol)
    pytest.param(txn(9, '2026-06-01', 'buy', None, 10, '100.00', '1000.00'), id='buy, no instrument'),
    pytest.param(txn(9, '2026-06-01', 'sell', None, 10, '100.00', '1000.00'), id='sell, no instrument'),
    pytest.param(txn(9, '2026-06-01', 'dividend', None, amount='5.00'), id='dividend, no instrument'),
    pytest.param(txn(9, '2026-06-01', 'deposit', 'AAPL', amount='100.00'), id='deposit with instrument'),
    pytest.param(txn(9, '2026-06-01', 'withdrawal', 'AAPL', amount='100.00'), id='withdrawal with instrument'),
    # Quantity: required, > 0 for buy and sell
    pytest.param(txn(9, '2026-06-01', 'buy', 'AAPL', None, '100.00', '1000.00'), id='buy, no quantity'),
    pytest.param(txn(9, '2026-06-01', 'buy', 'AAPL', 0, '100.00', '1000.00'), id='buy, quantity 0'),
    pytest.param(txn(9, '2026-06-01', 'sell', 'AAPL', -5, '100.00', '500.00'), id='sell, negative quantity'),
    # Price: required, >= 0 for buy and sell
    pytest.param(txn(9, '2026-06-01', 'buy', 'AAPL', 10, None, '1000.00'), id='buy, no price'),
    pytest.param(txn(9, '2026-06-01', 'sell', 'AAPL', 10, '-1.00', '1000.00'), id='sell, negative price'),
    # Amount: required, > 0 for every type
    pytest.param(txn(9, '2026-06-01', 'buy', 'AAPL', 10, '100.00', None), id='buy, no amount'),
    pytest.param(txn(9, '2026-06-01', 'sell', 'AAPL', 10, '100.00', '0'), id='sell, amount 0'),
    pytest.param(txn(9, '2026-06-01', 'dividend', 'AAPL', amount='-5.00'), id='dividend, negative amount'),
    pytest.param(txn(9, '2026-06-01', 'deposit', amount=None), id='deposit, no amount'),
    pytest.param(txn(9, '2026-06-01', 'withdrawal', amount='0'), id='withdrawal, amount 0'),
    # Type: not one of the five in R-TXN-1
    pytest.param(txn(9, '2026-06-01', 'transfer', amount='100.00'), id='unknown type'),
]


@pytest.mark.parametrize('bad', MALFORMED)
# Spec: R-TXN-1, R-TXN-3
def test_malformed_transaction_is_rejected(bad):
    txns = [deposit(1, '2026-05-29', '20000.00'), bad]

    with pytest.raises(InvalidTransaction) as excinfo:
        holdings_as_of(txns, day('2026-06-30'))

    problems = excinfo.value.problems
    assert [txn_id for txn_id, _ in problems] == [uid(9)]
    assert problems[0][1].strip()   # says what's wrong


# Spec: R-TXN-1
def test_buy_at_price_zero_is_valid():
    # Price >= 0 is allowed (e.g. shares received free); amount must still be > 0,
    # so it also gets an amount_mismatch warning.
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        buy(2, '2026-06-01', 'AAPL', 1, '0', '1.00'),
    ]
    snap = holdings_as_of(txns, day('2026-06-01'))
    assert snap.positions == positions(AAPL='1')
    assert snap.cash == Decimal('99.00')
    assert [w.id for w in snap.warnings] == [wid('amount_mismatch', 2)]


# Spec: R-TXN-3, I-1
def test_malformed_transaction_dated_after_as_of_is_still_rejected():
    txns = [
        deposit(1, '2026-05-29', '20000.00'),
        txn(9, '2026-06-30', 'deposit', amount='0'),
    ]
    with pytest.raises(InvalidTransaction) as excinfo:
        holdings_as_of(txns, day('2026-06-01'))   # before the bad transaction
    assert [txn_id for txn_id, _ in excinfo.value.problems] == [uid(9)]


# Spec: R-TXN-3
def test_malformed_transaction_without_an_id_is_still_rejected():
    # e.g. a CSV row not saved yet
    unsaved = Transaction(
        id=None, portfolio_id=None, instrument_id=None, symbol='AAPL',
        txn_date=day('2026-06-01'), txn_type='buy',
        quantity=None, price=Decimal('100.00'), amount=Decimal('1000.00'),
    )
    with pytest.raises(InvalidTransaction) as excinfo:
        holdings_as_of([deposit(1, '2026-05-29', '20000.00'), unsaved], day('2026-06-30'))
    [(txn_id, problem)] = excinfo.value.problems
    assert txn_id is None
    assert 'quantity' in problem.lower()   # the real problem, not just "no ID"


# Spec: I-6
def test_valid_transactions_without_ids_are_accepted():
    unsaved = [
        Transaction(id=None, portfolio_id=None, instrument_id=None, symbol=None,
                    txn_date=day('2026-06-01'), txn_type='deposit',
                    quantity=None, price=None, amount=Decimal('1000.00')),
        Transaction(id=None, portfolio_id=None, instrument_id=None, symbol='AAPL',
                    txn_date=day('2026-06-01'), txn_type='buy',
                    quantity=Decimal('2'), price=Decimal('100.00'), amount=Decimal('200.00')),
    ]
    snap = holdings_as_of(unsaved, day('2026-06-01'))
    assert snap.positions == positions(AAPL='2')
    assert snap.cash == Decimal('800.00')


# Spec: R-TXN-1
def test_sell_at_price_zero_is_valid():
    # e.g. disposing of worthless shares
    txns = [
        deposit(1, '2026-06-01', '100.00'),
        buy(2, '2026-06-01', 'XYZ', 10, '1.00', '10.00'),
        sell(3, '2026-06-02', 'XYZ', 10, '0', '0.01'),
    ]
    snap = holdings_as_of(txns, day('2026-06-02'))
    assert snap.positions == {}
    assert snap.cash == Decimal('90.01')
    assert [w.id for w in snap.warnings] == [wid('amount_mismatch', 3)]


# Spec: R-TXN-3, I-1
def test_every_malformed_transaction_is_listed_not_just_the_first():
    txns = [
        deposit(1, '2026-05-29', '20000.00'),
        txn(4, '2026-06-01', 'buy', 'AAPL', None, '100.00', '1000.00'),
        buy(5, '2026-06-02', 'AAPL', 1, '100.00', '100.00'),
        txn(9, '2026-06-03', 'deposit', amount='0'),
    ]

    with pytest.raises(InvalidTransaction) as excinfo:
        holdings_as_of(txns, day('2026-06-30'))

    assert {txn_id for txn_id, _ in excinfo.value.problems} == {uid(4), uid(9)}
