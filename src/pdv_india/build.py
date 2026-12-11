"""Rebuild all processed data: uv run python -m pdv_india.build"""
from . import config
from . import dhan, gfdl, tick
from .daily import build_daily
from .options import DB, build_options
from .rates import TBILL, build_rates
from .realized import build_realized


def main() -> None:
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    daily = build_daily()
    daily.to_parquet(config.PROCESSED / "daily.parquet", index=False)
    print(daily.groupby("index_name")["date"].agg(["min", "max", "size"]).to_string())
    realized = build_realized(daily)
    realized.to_parquet(config.PROCESSED / "realized.parquet", index=False)
    print(daily.groupby(["index_name", "source"]).size().unstack(fill_value=0).to_string())
    print(realized.groupby(["index_name", "rv_source"]).size().unstack(fill_value=0).to_string())
    if TBILL.exists():
        nifty = daily.loc[daily["index_name"] == "nifty", "date"]
        rates = build_rates(nifty[nifty >= "2019-01-01"])
        rates.to_parquet(config.PROCESSED / "rates.parquet", index=False)
        print("rates:", len(rates), "days, longest wait since an auction:", rates["days_since_auction"].max(), "days")
    else:
        print("T-bill file not found, skipped:", TBILL)
    if DB.exists():
        spot, opts = build_options()
        spot.to_parquet(config.PROCESSED / "option_spot.parquet", index=False)
        opts.to_parquet(config.PROCESSED / "options_daily.parquet", index=False)
        print("options:", len(opts), "rows,", opts["date"].nunique(), "days,", opts["expiry"].nunique(), "expiries")
    else:
        print("option database not found, skipped:", DB)
    if gfdl.FOLDER.exists():
        nifty_close = daily[daily["index_name"] == "nifty"].set_index("date")["close"]
        g_opts, g_fut = gfdl.build(nifty_close)
        g_opts.to_parquet(config.PROCESSED / "gfdl_options_daily.parquet", index=False)
        g_fut.to_parquet(config.PROCESSED / "gfdl_futures_daily.parquet", index=False)
        print("GFDL options:", len(g_opts), "rows,", g_opts["date"].nunique(), "days | futures:",
              g_fut["date"].nunique(), "days, from", g_fut["date"].min().date())
    else:
        print("GFDL option folder not found, skipped:", gfdl.FOLDER)
    if (tick.FOLDER / "listing.json").exists():
        t_opts, t_fut = tick.build()
        t_opts.to_parquet(config.PROCESSED / "tick_options_daily.parquet", index=False)
        t_fut.to_parquet(config.PROCESSED / "tick_futures_daily.parquet", index=False)
        print("tick options:", len(t_opts), "rows,", t_opts["date"].nunique(), "days | futures:", len(t_fut), "days")
    else:
        print("tick subset not found, skipped:", tick.FOLDER)
    if dhan.FILE.exists():
        d_opts, d_spot = dhan.build()
        d_opts.to_parquet(config.PROCESSED / "dhan_options_daily.parquet", index=False)
        d_spot.to_parquet(config.PROCESSED / "dhan_spot.parquet", index=False)
        print("Dhan options:", len(d_opts), "rows,", d_opts["date"].nunique(), "days,", d_opts["expiry"].nunique(),
              "expiries, to", d_opts["date"].max().date())
    else:
        print("Dhan option file not found, skipped:", dhan.FILE)


if __name__ == "__main__":
    main()
