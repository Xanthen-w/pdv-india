"""Reader for the Global Datafeeds 1-minute option files (folder 1)."""
import io
import zipfile

import pandas as pd

from pdv_india import gfdl

HEADER = "Ticker,Date,Time,Open,High,Low,Close,Volume,Open Interest\n"


def csv(rows):
    return (HEADER + "".join(f"{t},{d},{tm},{c},{c},{c},{c},{v},{oi}\n" for t, d, tm, c, v, oi in rows)).encode()


def zipped(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


def test_tickers():
    t = pd.Series(["NIFTY28MAR2422000CE.NFO", "NIFTY07MAR2421950PE.NFO", "NIFTY28MAR24FUT.NFO", "BANKNIFTY28MAR24FUT.NFO"])
    p = gfdl.parse_ticker(t)
    assert p.loc[0, "expiry"] == pd.Timestamp("2024-03-28") and p.loc[0, "strike"] == 22000 and p.loc[0, "call"]
    assert p.loc[1, "strike"] == 21950 and not p.loc[1, "call"]
    assert p.loc[2, "future"] and pd.isna(p.loc[2, "strike"])
    assert pd.isna(p.loc[3, "expiry"])          # other underlyings are dropped


def test_close_is_the_1530_bar_and_filters_apply():
    d = "01/03/2024"
    raw = csv([
        ("NIFTY28MAR2422000CE.NFO", d, "15:29:59", 100, 10, 5),
        ("NIFTY28MAR2422000CE.NFO", d, "15:30:59", 101, 20, 6),
        ("NIFTY28MAR2422000CE.NFO", d, "15:40:59", 150, 30, 7),     # after the close: ignored
        ("NIFTY28MAR2434000CE.NFO", d, "15:29:59", 1, 10, 1),       # strike 55% above spot: dropped
        ("NIFTY26DEC24FUT.NFO", d, "15:29:59", 22700, 10, 1),       # kept: futures are all kept
        ("NIFTY26DEC2422000PE.NFO", d, "15:29:59", 900, 10, 1),     # more than 70 days away: dropped
    ])
    o, f = gfdl.day_closes(raw, pd.Timestamp("2024-03-01"), 22000.0)
    assert len(o) == 1
    r = o.iloc[0]
    assert r["price"] == 101 and r["last_time"] == "15:30:59" and r["volume"] == 30 and r["open_interest"] == 6
    assert f["price"].tolist() == [22700]


def test_late_close_day():
    raw = csv([("NIFTY25FEB2115000CE.NFO", "24/02/2021", "15:29:59", 100, 1, 1),
               ("NIFTY25FEB2115000CE.NFO", "24/02/2021", "17:00:59", 120, 1, 1)])
    o, _ = gfdl.day_closes(raw, pd.Timestamp("2021-02-24"), 15000.0)
    assert o["price"].tolist() == [120]


def test_day_files_walks_nested_zips_and_keeps_one_copy(tmp_path):
    a = csv([("NIFTY07MAR2422000CE.NFO", "01/03/2024", "15:29:59", 1, 1, 1)])
    inner_day = zipped({"DEC_2024/GFDLNFO_CONTRACT_02122024.csv": a})
    month = zipped({"DEC_2024/GFDLNFO_CONTRACT_02122024.zip": inner_day,
                    "DEC_2024/GFDLNFO_CONTRACT_03122024.CSV": a})
    year = zipped({"2024/DEC_2024.zip": month, "2024/DEC_2024/GFDLNFO_CONTRACT_03122024.csv": a})
    (tmp_path / "x.zip").write_bytes(year)
    days = sorted(d for d, _ in gfdl.day_files(tmp_path))
    assert days == [pd.Timestamp("2024-12-02"), pd.Timestamp("2024-12-03")]
