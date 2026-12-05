"""Rebuild all processed data: uv run python -m pdv_india.build"""
from . import config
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


if __name__ == "__main__":
    main()
