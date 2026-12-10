
## 10 Dec 2026

### conftest.py
#### _url
supplies the URL for the database to be used, with the required login credentials
#### _test_db_name
checks if database to run tests w/ is the main application database and fails if it is
#### _ensure_database_exists
creates an engine w/ URL(_url) to check if specified db exists and creates it if it doesn't, then disposes of the engine
#### run_alembic
[what the heck is Alembic anyway (and what is it used for w/ SQLAlchemy)?](https://medium.com/@evembijo/beginners-guide-to-alembic-and-sqlalchemy-in-python-manage-your-database-like-a-pro-9395b5b5080d)
migrates the database for engine(argument) to ugrade or downgrade the database schema per specified revision as needed
#### _wipe
deletes the schema from the db -- IFF the live db matches the db name(argument)
#### _rebuild_schema
clears schema from db (_wipe) and migrates schema ~~as needed~~ (run_alembic)
#### test_engine (fixture)
[pytest fixtures documentation](https://docs.pytest.org/en/6.2.x/fixture.html)
[yield keyword](https://www.geeksforgeeks.org/python/python-yield-keyword/)
generates an engine to run tests w/ fresh rebuilt schema in db. Uses (_ensure_database_exists), (_url), (_rebuild_schema), (_test_db_name)
disposes of engine when tests complete
#### empty_db_engine (fixture)
engine that is used for migration tests. Uses (_ensure_database_exists) and (_wipe). Uses the test_engine fixture
#### engine (fixture)
engine with a db w/ every table emptied before the test runs. Uses the test_engine fixture

### db_helpers.py
#### _to_date
returns date ~~in correct ISO format~~ object
#### add_instrument
adds an instrument to db, returns generated id 
#### add_prices
adds price data to db for an instrument
#### add_user
adds a user to db, returns generated id
#### add_portfolio
adds a portfolio to db, returns generated id (creates user if not provided, uses (add_user))
#### add_transaction
adds a transaction to db, returns generated id

### test_smoke.py
#### test_app_modules_import
only confirms that the test harness can import the required app code (Portfolio and Transaction classes)

### test_holdings.py
#### txn
builds a transaction w/ corresponding types ~~for db~~ to match db types
#### holdings_on
calls calc_holdings() function in Portfolio class to return quantity held of each instrument for a portfolio *note: function has bugs
#### test_no_transactions_means_no_holdings
at time in test, there were no holdings, test should return empty dict. Uses (holdings_on)
#### test_holdings_as_of_date
for each date in 'as-of' test returns dict of holdings. Should match 'expected'. Uses (holdings_on)
#### test_cash_only_transactions_do_not_change_share_counts
for each of the cash-only transaction types (dividend, deposit, withdrawal) checks to make sure that after a buy of shares, and a cash-only transaction, that the number of shares was unchanged from buy amount
#### test_holdings_do_not_depend_on_transaction_order (xfail)
tests to check that holdings calculation is accurate if out of order. Expected to fail because of bug in calc_holdings()
#### test_fully_sold_position_is_removed (xfail)
checks that a position completely sold (0 shares) is removed from portfolio. Expected to fail because ~~db contintues to hold the instruments w/ 0 shares~~ instrument at 0 remains in result (not db)

### test_db_fixtures.py
#### count
gets count from selected table in db
#### test_connected_to_test_database_not_app_database
checks that test is using correct test db, not main app db
#### test_every_test_starts_with_empty_tables
checks that all tables are empty before test
#### test_helpers_insert_known_data
adds data to instrument, price, portfolio, transaction tables, and checks the data is retrievable
#### test_symbols_are_case_insensitive
check that instrumed ticker symbols are case insensitive
#### test_isolation_second_check
checks that instrument row is removed after prev test that added that instrument

### test_pricing
#### test_price_for_only_instrument_on_a_trading_day
adds instrument and 2 prices on 2 days, then checks that a price for a trading day (specified as FRIDAY) is correct with get_price() function 
#### test_each_symbol_gets_its_own_price (xfail)
Adds 2 instruments and 1 price each, checks that the price for that day is correct w/ get_price() function. Expected to fail because the function does not filter by symbol, only by date
#### test_weekend_uses_most_recent_close (xfail)
Adds an instrument and 2 prices, checks price on a non-trading day (SATURDAY) and expects to get the most recent price (eg FRIDAY's price). Expected to fail, as it currently just returns None instead of most recent.
#### test_calc_value_returns_quantity_times_close (xfail)
adds an instrumend and a price and checks that calc_value() function returns value of holding of shares * price. Expected to fail because calc_value() prints the value, but does not return it

### test_queries.py
#### seeded (fixture)
seeds a test portfolio w/ holdings and transactions, and a test empty portfolio
#### test_get_portfolios_returns_every_portfolio
checks that the get_portfolios() function returns each portfolio in the db. Uses (seeded)
#### test_get_transactions_returns_only_that_portfolios_rows
checks that get_transactions() only returns the transactions for a specified portfolio, by checking the amount of transactions  returned by the function
#### test_get_instrument_symbol
checks that instrument IDs for a specific instrument ticker returns the correct ticker symbol
#### test_query_results_are_plain_lists (xfail)
checks that get_portfolios() and get_transactions() functions return lists. Expected to fail because they return a live result instead of a list
#### test_reconstruct_holdings_builds_each_portfolio (xfail)
checks that reconstruct_holdings() function builds portfolios w/ portfolios containing expected seeded holdings. Expected to fail because it crashes if no price data for 'today''s date, and seeded holdings will not have a current-day price.

### test_migrations.py
pretty sure most (all?) of these will fail as the revisions are not added yet
#### app_tables
gets the names of the tables in the current alembic version
#### columns
get the names of the columns in a table 
#### extensions
gets a list of extensions in a db
#### test_upgrade_downgrade_upgrade_round_trip
checks that the ~~run_alembic function~~ migrations work as expected for upgrades, downgrades, and back.
#### test_baseline_is_the_original_schema
checks that the the 'BASELINE' is the original db schema by checking that table lists match, extensions are ~~not~~ included, and 'user_id' NOT in its columns
#### test_existing_portfolios_are_given_to_a_default_user
checks that existing portfolios (in original db, w/o users) are updated to belong to 'default user' after migration
#### test_fresh_database_gets_no_default_user
checks that empty migrated db does not have a default user, user table is empty
#### test_transaction_checks_migration_names_rows_that_break_the_rules
~~not sure about this one. Can't figure out 100% what revision 0002 is supposed to be doing to the schema.~~ Migrates the db to revision 0002, inserts a user, a portfolio for the user, an instrument into the portfolio, then inserts a transaction BUY w/o a quantity. In version 0002, this is allowed. Then migrates to 0003, which includes transaction checks, and should raise an exception because of that transaction.

1. migrates to 0002, before the checks exist;
2. inserts a buy with no quantity, which is still allowed at that point;
3. upgrades to the latest version, where 0003 should refuse, with an error message that includes that row's ID.

### test_schema_rules.py
most (all?) of these will probably fail, as most rules have not yet been implemented
#### ctx (fixture)
adds portfolio and instrument to db in engine
#### insert_txn
inserts sample transaction into db. Uses (ctx)
#### test_valid_transactions_are_accepted
checks that various valid transactions are allowed. Uses (insert_txn)
#### test_invalid_transactions_are_rejected
checks that various invalid transactions are rejected (quantity/price/amount/instrument not included when required). Uses (insert_txn)
#### test_portfolio_without_owner_is_rejected
checks that portfolio w/o a user is rejected
#### test_portfolio_with_unknown_owner_is_rejected
checks that if owner of portfolio is not already known, portfolio is rejected
#### test_user_who_owns_portfolios_cannot_be_deleted
checks that request to delete user that owns portfolios is rejected
#### test_user_without_portfolios_can_be_deleted
checks that user that does not have portfolios can be deleted
#### test_seed_portfolio_sets_an_owner
checks that seeding sample portfolio sets an owner
