"""Rebuild all processed data: uv run python -m pdv_india.build"""
from . import config
from .daily import build_daily


def main() -> None:
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    daily = build_daily()
    daily.to_parquet(config.PROCESSED / "daily.parquet", index=False)
    print(daily.groupby("index_name")["date"].agg(["min", "max", "size"]).to_string())
    print(daily.groupby(["index_name", "source"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
