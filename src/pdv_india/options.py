"""Daily closing prices of Nifty weekly options from the senior's 1-minute database.

Price of the day = last 1-minute close at or before 15:30 (17:00 on the NSE
outage day, 24 Feb 2021). Bars after that are ignored. This also drops
muhurat sessions, which trade in the evening.
"""
import duckdb
import pandas as pd

from . import config

DB = config.RAW / "5_DuckDB_NIFTY_NearestWeeklyOptions_and_Spot_1min_2020-Aug2026" / "NIFTY_NearestWeeklyOptions_and_Spot_1min_2020-Aug2026.duckdb"
LATE_CLOSE = {"2021-02-24": "17:00:00"}
WIDTH = 0.50  # keep strikes within 50% of spot, so a strike held through a crash is not lost (10% dropped 13-18 Mar 2020)

_CUTOFF = "CASE " + " ".join(f"WHEN date = DATE '{d}' THEN TIME '{t}'" for d, t in LATE_CLOSE.items()) + " ELSE TIME '15:30:00' END"


def daily_spot(con) -> pd.DataFrame:
    return con.sql(f"""
        SELECT date, arg_max(close, datetime) AS spot, max(datetime)::TIME AS spot_time
        FROM spot_data WHERE datetime::TIME <= {_CUTOFF} GROUP BY date ORDER BY date""").df()


def daily_options(con) -> pd.DataFrame:
    """One row per day, expiry, strike and type: closing price, time of the last bar, day volume."""
    return con.sql(f"""
        WITH sp AS (
            SELECT date, arg_max(close, datetime) AS spot FROM spot_data
            WHERE datetime::TIME <= {_CUTOFF} GROUP BY date)
        SELECT o.date, o.expiry_date AS expiry, o.strike_price AS strike, o.option_type = 'CALL' AS call,
               arg_max(o.close, o.datetime) AS price, max(o.datetime)::TIME AS last_time,
               sum(o.volume) AS volume, arg_max(o.open_interest, o.datetime) AS open_interest
        FROM options_data o JOIN sp USING (date)
        WHERE o.datetime::TIME <= {_CUTOFF} AND abs(o.strike_price / sp.spot - 1) <= {WIDTH}
        GROUP BY ALL ORDER BY o.date, expiry, strike, call""").df()


def build_options(path=DB) -> tuple[pd.DataFrame, pd.DataFrame]:
    con = duckdb.connect(str(path), read_only=True)
    try:
        spot, opts = daily_spot(con), daily_options(con)
    finally:
        con.close()
    for df in (spot, opts):
        df["date"] = pd.to_datetime(df["date"])
    opts["expiry"] = pd.to_datetime(opts["expiry"])
    opts["in_main_sample"] = opts["expiry"] <= config.MAIN_SAMPLE_END
    return spot, opts
