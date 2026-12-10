"""One-off data step (not part of the analysis): pull only the needed files from the senior's tick folder.

uv run python scripts/fetch_tick_subset.py

Folder 3 of the senior's Drive (`3_FnO_Tick_Data_Jan2025-Jul2026`, about 22 GB) holds one zip per month; each
holds one stored (uncompressed) zip per day; each day holds one CSV per Nifty contract. Because the day zips are
stored, a single contract file can be read with HTTP range requests without downloading the rest.

Approved by the user on 10 Dec 2026. Rules: docs/stage4_monthly_rules.md. Output, all in data/raw (never
committed): `3_FnO_Tick_subset/listing.json` (every day's file list), `3_FnO_Tick_subset/<day>.zip` (the selected
contract files, unchanged), `3_FnO_Tick_subset/manifest.csv`. The analysis reads these files and never downloads.

What is pulled, for days from 1 Jan 2025:
- NIFTY-I (near-month future), every day.
- Weekly test: the held strike's call and put on the entry and exit day of every weekly trade (stage4_weeks).
- Monthly test: for each monthly contract, every day from entry to expiry: the 3 strikes nearest the entry
  futures price (call and put), the 3 nearest F x 1.05 (calls) and F x 0.95 (puts); and each day the 3 strikes
  nearest that day's spot (call and put), for the parity-forward check.
"""
import concurrent.futures as cf
import io
import json
import re
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pdv_india import config, expiry  # noqa: E402

OUT = config.RAW / "3_FnO_Tick_subset"
MONTHS = {  # Drive file ids of the monthly zips in folder 3
    "2025-01": "REMOVED-ID", "2025-02": "REMOVED-ID",
    "2025-03": "REMOVED-ID", "2025-04": "REMOVED-ID",
    "2025-05": "REMOVED-ID", "2025-06": "REMOVED-ID",
    "2025-07": "REMOVED-ID", "2025-08": "REMOVED-ID",
    "2025-09": "REMOVED-ID", "2025-10": "REMOVED-ID",
    "2025-11": "REMOVED-ID", "2025-12": "REMOVED-ID",
    "2026-01": "REMOVED-ID", "2026-02": "REMOVED-ID",
    "2026-03": "REMOVED-ID", "2026-04": "REMOVED-ID",
    "2026-05": "REMOVED-ID", "2026-06": "REMOVED-ID",
    "2026-07": "REMOVED-ID",
}
URL = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"
OPT = re.compile(r"^NIFTY(\d{2}[A-Z]{3}\d{2})(\d+)(CE|PE)\.NFO\.csv$")
WORKERS = 16


def get(fid: str, start: int, end: int) -> bytes:
    req = urllib.request.Request(URL.format(fid), headers={"Range": f"bytes={start}-{end}"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if attempt == 4:
                raise


def size(fid: str) -> int:
    req = urllib.request.Request(URL.format(fid), headers={"Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Range"].split("/")[1])


def central_directory(fid, base, length):
    """Entries (name, method, csize, usize, local header offset) of a zip stored at [base, base+length)."""
    tail = min(length, 1 << 20)
    t = get(fid, base + length - tail, base + length - 1)
    e = t.rfind(b"PK\x05\x06")
    cd_size, cd_off = struct.unpack("<II", t[e + 12:e + 20])
    cd = get(fid, base + cd_off, base + cd_off + cd_size - 1)
    p, out = 0, []
    while p < len(cd):
        method, = struct.unpack("<H", cd[p + 10:p + 12])
        csz, usz = struct.unpack("<II", cd[p + 20:p + 28])
        nl, xl, cl = struct.unpack("<HHH", cd[p + 28:p + 34])
        lho, = struct.unpack("<I", cd[p + 42:p + 46])
        out.append((cd[p + 46:p + 46 + nl].decode(), method, csz, usz, base + lho))
        p += 46 + nl + xl + cl
    return out


def data_start(fid, lho):
    h = get(fid, lho, lho + 29)
    nl, xl = struct.unpack("<HH", h[26:30])
    return lho + 30 + nl + xl


def list_month(label, fid):
    days = {}
    for name, method, csz, _, lho in central_directory(fid, 0, size(fid)):
        if not name.endswith(".zip"):
            continue
        assert method == 0, f"{name} is compressed inside {label}"
        base = data_start(fid, lho)
        files = [(n.split("/")[-1], m, c, u, o) for n, m, c, u, o in central_directory(fid, base, csz) if not n.endswith("/")]
        day = re.search(r"(\d{8})\.zip$", name).group(1)
        days[day] = {"month": label, "fid": fid, "files": files}
    return days


def listing():
    path = OUT / "listing.json"
    if path.exists():
        return json.loads(path.read_text())
    out = {}
    with cf.ThreadPoolExecutor(len(MONTHS)) as ex:
        for days in ex.map(lambda kv: list_month(*kv), MONTHS.items()):
            out.update(days)
    path.write_text(json.dumps(out))
    return out


def fetch(fid, entry):
    name, method, csz, _, lho = entry
    raw = get(fid, data_start(fid, lho), data_start(fid, lho) + csz - 1) if csz else b""
    import zlib
    return zlib.decompress(raw, -15) if method == 8 else raw


def close_ltp(csv_bytes: bytes, cutoff="15:30:00") -> float:
    df = pd.read_csv(io.BytesIO(csv_bytes), usecols=["Time", "LTP"])
    df = df[df["Time"] <= cutoff]
    return float(df["LTP"].iloc[-1]) if len(df) else np.nan


def option_table(lst):
    rows = []
    for day, v in lst.items():
        d = pd.to_datetime(day, format="%d%m%Y")
        for entry in v["files"]:
            m = OPT.match(entry[0])
            if m:
                rows.append((d, pd.to_datetime(m.group(1), format="%d%b%y"), float(m.group(2)), m.group(3) == "CE", day, entry[0]))
    return pd.DataFrame(rows, columns=["date", "expiry", "strike", "call", "day", "file"])


def nearest(ks: np.ndarray, target: float, n=3):
    return ks[np.argsort(np.abs(ks - target), kind="stable")][:n]


def select(lst, fut_close):
    o = option_table(lst)
    spot = pd.read_parquet(config.PROCESSED / "option_spot.parquet").set_index("date")["spot"]
    weeks = pd.read_parquet(config.PROCESSED / "stage4_weeks.parquet")
    want = set()
    # weekly: held strikes on entry and exit days
    w = weeks[(weeks["status"] == "ok") & (weeks["entry"] >= "2025-01-01")]
    for r in w.itertuples():
        for d in (r.entry, r.exit):
            for call in (True, False):
                want.add((d, r.expiry, r.strike, call))
    # monthly contracts: last expiry in each calendar month
    daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
    cal = sorted(daily.loc[daily["index_name"] == "nifty", "date"])
    monthly = list(expiry.monthly_expiries(o["expiry"].value_counts(), cal))
    # the contract entered at the end of Dec 2024 (folder 1) is held into Jan 2025 (this folder)
    gfut = pd.read_parquet(config.PROCESSED / "gfdl_futures_daily.parquet")
    dec = gfut[(gfut["date"] >= "2024-12-01") & (gfut["expiry"] < monthly[0])]["expiry"].max()
    monthly = [dec] + monthly
    gf = dict(zip(zip(gfut["date"], gfut["expiry"]), gfut["price"]))
    for prev, exp in zip(monthly[:-1], monthly[1:]):
        held = [d for d in cal if prev < d <= exp]
        if not held:
            continue
        f0 = fut_close.get(held[0], gf.get((held[0], exp), np.nan))
        if not np.isfinite(f0):
            continue
        for d in held:
            if d < pd.Timestamp("2025-01-01"):
                continue
            ks = np.sort(o.loc[(o["date"] == d) & (o["expiry"] == exp), "strike"].unique())
            if not len(ks):
                continue
            for k in nearest(ks, f0):
                want.update({(d, exp, k, True), (d, exp, k, False)})
            for k in nearest(ks, f0 * 1.05):
                want.add((d, exp, k, True))
            for k in nearest(ks, f0 * 0.95):
                want.add((d, exp, k, False))
            if d in spot.index:
                for k in nearest(ks, float(spot[d])):
                    want.update({(d, exp, k, True), (d, exp, k, False)})
    key = o.set_index(["date", "expiry", "strike", "call"])
    hit = key.index.isin(list(want))
    return key[hit].reset_index(), len(want)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lst = listing()
    print("days listed:", len(lst), flush=True)
    # step 1: near-month future every day
    jobs = {(day, "NIFTY-I.NFO.csv"): (v["fid"], next(x for x in v["files"] if x[0] == "NIFTY-I.NFO.csv"))
            for day, v in lst.items() if any(x[0] == "NIFTY-I.NFO.csv" for x in v["files"])}
    got = {}
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for k, data in zip(jobs, ex.map(lambda j: fetch(*j), jobs.values())):
            got[k] = data
    fut_close = {pd.to_datetime(day, format="%d%m%Y"): close_ltp(b) for (day, _), b in got.items()}
    print("futures days:", len(fut_close), flush=True)
    # step 2: option files
    sel, wanted = select(lst, fut_close)
    print("option files selected:", len(sel), "of", wanted, "wanted", flush=True)
    by_name = {(day, x[0]): (v["fid"], x) for day, v in lst.items() for x in v["files"]}
    jobs = {(r.day, r.file): by_name[(r.day, r.file)] for r in sel.itertuples()}
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for i, (k, data) in enumerate(zip(jobs, ex.map(lambda j: fetch(*j), jobs.values()))):
            got[k] = data
            if i % 500 == 0:
                print("fetched", i, "of", len(jobs), flush=True)
    for old in OUT.glob("GFDLNFO_TICK_*.zip"):   # this script owns the folder: rewrite it from scratch
        old.unlink()
    manifest = []
    for day in sorted({d for d, _ in got}):
        with zipfile.ZipFile(OUT / f"GFDLNFO_TICK_{day}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for (d, name), data in sorted(got.items()):
                if d == day:
                    z.writestr(name, data)
                    manifest.append({"day": day, "file": name, "bytes": len(data), "month_zip": lst[day]["month"]})
    pd.DataFrame(manifest).to_csv(OUT / "manifest.csv", index=False)
    print("files written:", len(manifest), "| MB:", round(sum(m["bytes"] for m in manifest) / 1e6, 1))


if __name__ == "__main__":
    main()
