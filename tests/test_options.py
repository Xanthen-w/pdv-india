import duckdb
import pandas as pd

from pdv_india.options import daily_options, daily_spot


def make_db():
    con = duckdb.connect()
    con.sql("CREATE TABLE spot_data (date DATE, datetime TIMESTAMP, open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume BIGINT)")
    con.sql("""CREATE TABLE options_data (date DATE, datetime TIMESTAMP, strike_price INTEGER, option_type VARCHAR, expiry_date DATE,
               open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume BIGINT, open_interest BIGINT)""")
    spot = [("2023-03-01", "15:29:00", 20000), ("2023-03-01", "15:30:00", 20010), ("2023-03-01", "19:00:00", 99999),
            ("2021-02-24", "15:30:00", 14800), ("2021-02-24", "17:00:00", 14980)]
    for d, t, c in spot:
        con.execute("INSERT INTO spot_data VALUES (?, ?, ?, ?, ?, ?, 0)", [d, f"{d} {t}", c, c, c, c])
    opts = [("2023-03-01", "15:10:00", 20000, "CALL", 100.0, 5), ("2023-03-01", "15:29:00", 20000, "CALL", 101.0, 7),
            ("2023-03-01", "15:45:00", 20000, "CALL", 555.0, 9),   # after the close: ignored
            ("2023-03-01", "15:20:00", 20000, "PUT", 90.0, 4),
            ("2023-03-01", "15:29:00", 25000, "CALL", 0.1, 1),     # more than 10% from spot: dropped
            ("2021-02-24", "16:59:00", 15000, "PUT", 80.0, 3)]
    for d, t, k, typ, c, v in opts:
        con.execute("INSERT INTO options_data VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)", [d, f"{d} {t}", k, typ, "2023-03-02", c, c, c, c, v])
    return con


def test_spot_uses_last_bar_before_close_and_late_close_on_outage_day():
    s = daily_spot(make_db()).set_index("date")["spot"]
    assert s[pd.Timestamp("2023-03-01")] == 20010
    assert s[pd.Timestamp("2021-02-24")] == 14980


def test_options_take_last_bar_and_drop_late_and_far_strikes():
    o = daily_options(make_db())
    day = o[o["date"] == pd.Timestamp("2023-03-01")].set_index("call")
    assert len(day) == 2
    assert day.loc[True, "price"] == 101.0 and day.loc[True, "volume"] == 12
    assert day.loc[False, "price"] == 90.0 and str(day.loc[False, "last_time"]) == "15:20:00"
    outage = o[o["date"] == pd.Timestamp("2021-02-24")]
    assert outage["price"].tolist() == [80.0]
