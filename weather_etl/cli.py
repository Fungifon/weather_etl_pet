import argparse
import logging
import sys
from pathlib import Path

from weather_etl.analytics import print_summary, print_trend_report
from weather_etl.config import CITIES, DEFAULT_CITY, DEFAULT_DAYS, DB_PATH
from weather_etl.db import upsert_weather
from weather_etl.extract import fetch_weather
from weather_etl.transform import to_dataframe


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch weather from Open-Meteo, load SQLite, print reports.",
    )
    parser.add_argument(
        "--city",
        choices=sorted(CITIES),
        default=DEFAULT_CITY,
        help=f"City preset (default: {DEFAULT_CITY})",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Number of past days to request (default: {DEFAULT_DAYS})",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help="SQLite database path",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not fall back to weather_cache.json when the API fails",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Skip ETL and only print reports from existing DB rows",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s %(name)s: %(message)s",
    )


def configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    city_meta = CITIES[args.city]
    city_name = city_meta["name"]

    if not args.report_only:
        raw = fetch_weather(
            lat=city_meta["lat"],
            lon=city_meta["lon"],
            days=args.days,
            use_cache=not args.no_cache,
        )
        frame = to_dataframe(raw, city=city_name)
        upsert_weather(frame, db_path=args.db)
        logging.getLogger(__name__).info(
            "Loaded %s rows for %s into %s",
            len(frame),
            city_name,
            args.db,
        )

    print_summary(city_name, db_path=args.db)
    print_trend_report(city_name, db_path=args.db)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_stdio()
    configure_logging(args.verbose)
    try:
        return run(args)
    except (RuntimeError, ValueError) as exc:
        logging.getLogger(__name__).error("%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
