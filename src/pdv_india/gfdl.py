"""Daily closes of Nifty options and futures from the senior's Global Datafeeds 1-minute files (folder 1).

Folder 1 holds yearly zips with daily CSVs, some loose, some inside monthly zips, and for Dec 2024 one more
zip level. Copies of the same day are identical, so the first one found is used. 2020-2022 files hold options
only; later files also hold futures.

Bars are stamped at the end of their minute (09:15:59 is the 09:15 bar). Price of the day = the last bar at or
before 15:30:59, i.e. the 15:30 bar, the same as "at or before 15:30" for the DuckDB data (17:00 on the NSE
outage day, 24 Feb 2021). Options are kept if they expire within 70 calendar days and the strike is within 50%
of that day's spot (wide, so that a strike held through a crash is not lost: Nifty fell 38% in Feb-Mar 2020);
every futures contract is kept.
"""
import io
import re
import zipfile

import pandas as pd

from . import config
from .options import LATE_CLOSE

FOLDER = config.RAW / "1_NIFTY_Options_1min_Candles_2020-2024"
CUTOFF, LATE_SUFFIX = "15:30:59", ":59"
MAX_DAYS, WIDTH = 70, 0.50
DAY = re.compile(r"_(\d{8})\.csv$", re.IGNORECASE)
TICKER = re.compile(r"^NIFTY(\d{2}[A-Z]{3}\d{2})(?:(\d+(?:\.\d+)?)(CE|PE)|(FUT))\.NFO$")


def day_files(folder=FOLDER):
    """Yield (date, opener) for every daily CSV, walking nested zips; the first copy of each day wins."""
    seen = set()

    def walk(z: zipfile.ZipFile):
        for info in z.infolist():
            name = info.filename
            if name.lower().endswith(".csv"):
                m = DAY.search(name)
                d = pd.to_datetime(m.group(1), format="%d%m%Y")
                if d not in seen:
                    seen.add(d)
                    yield d, (lambda z=z, info=info: z.read(info))
            elif name.lower().endswith(".zip"):
                yield from walk(zipfile.ZipFile(io.BytesIO(z.read(info))))

    for path in sorted(folder.glob("*.zip")):
        yield from walk(zipfile.ZipFile(path))


def parse_ticker(t: pd.Series) -> pd.DataFrame:
    x = t.str.extract(TICKER)
    out = pd.DataFrame({"expiry": pd.to_datetime(x[0], format="%d%b%y", errors="coerce"),
                        "strike": pd.to_numeric(x[1], errors="coerce"),
                        "call": x[2] == "CE", "future": x[3] == "FUT"})
    return out


def day_closes(raw: bytes, date, spot: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(io.BytesIO(raw), usecols=["Ticker", "Time", "Close", "Volume", "Open Interest"],
                     dtype={"Ticker": str, "Time": str})
    d = str(date.date())
    cutoff = LATE_CLOSE[d][:5] + LATE_SUFFIX if d in LATE_CLOSE else CUTOFF
    df = df[df["Time"] <= cutoff]
    vol = df.groupby("Ticker")["Volume"].sum()
    last = df.sort_values("Time").groupby("Ticker").tail(1).set_index("Ticker")
    last = last.assign(volume=vol.reindex(last.index)).reset_index()
    info = parse_ticker(last["Ticker"])
    last = pd.concat([last.reset_index(drop=True), info], axis=1)
    last = last[last["expiry"].notna()]
    base = pd.DataFrame({"date": date, "expiry": last["expiry"], "price": last["Close"], "last_time": last["Time"],
                         "volume": last["volume"], "open_interest": last["Open Interest"]})
    fut = base[last["future"]].drop_duplicates("expiry")
    o = last[~last["future"]]
    keep = ((o["expiry"] >= date) & ((o["expiry"] - date).dt.days <= MAX_DAYS)
            & ((o["strike"] / spot - 1).abs() <= WIDTH))
    opts = base.loc[o.index[keep]].assign(strike=o.loc[keep, "strike"], call=o.loc[keep, "call"])
    return opts, fut


def build(spot: pd.Series, folder=FOLDER) -> tuple[pd.DataFrame, pd.DataFrame]:
    """spot: Nifty daily close indexed by date, used only to choose which strikes to keep."""
    opts, futs = [], []
    for date, read in day_files(folder):
        o, f = day_closes(read(), date, float(spot.asof(date)))
        opts.append(o)
        futs.append(f)
    o = pd.concat(opts, ignore_index=True).sort_values(["date", "expiry", "strike", "call"], ignore_index=True)
    f = pd.concat(futs, ignore_index=True).sort_values(["date", "expiry"], ignore_index=True)
    return o[["date", "expiry", "strike", "call", "price", "last_time", "volume", "open_interest"]], f
