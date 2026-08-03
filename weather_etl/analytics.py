import sqlite3
from typing import Iterable

from tabulate import tabulate

from weather_etl.config import DB_PATH


def _rows(cursor: sqlite3.Cursor, query: str, params: Iterable | None = None) -> list[tuple]:
    cursor.execute(query, params or ())
    return cursor.fetchall()


def print_summary(city: str, db_path=DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()

        print(f"\n=== Summary: {city} ===")

        avg_max, avg_min = _rows(
            cursor,
            """
            SELECT ROUND(AVG(temp_max), 2), ROUND(AVG(temp_min), 2)
            FROM weather_data
            WHERE city = ?
            """,
            (city,),
        )[0]
        print(f"Avg daily max: {avg_max} C, avg daily min: {avg_min} C")

        warmest = _rows(
            cursor,
            """
            SELECT date, temp_max
            FROM weather_data
            WHERE city = ?
            ORDER BY temp_max DESC
            LIMIT 1
            """,
            (city,),
        )[0]
        coldest = _rows(
            cursor,
            """
            SELECT date, temp_min
            FROM weather_data
            WHERE city = ?
            ORDER BY temp_min ASC
            LIMIT 1
            """,
            (city,),
        )[0]
        print(f"Warmest day: {warmest[0]} ({warmest[1]} C)")
        print(f"Coldest day: {coldest[0]} ({coldest[1]} C)")

        total_precip = _rows(
            cursor,
            "SELECT ROUND(SUM(precipitation), 2) FROM weather_data WHERE city = ?",
            (city,),
        )[0][0]
        print(f"Total precipitation: {total_precip} mm")

        rainy_days = _rows(
            cursor,
            """
            SELECT date, precipitation
            FROM weather_data
            WHERE city = ? AND precipitation > 0
            ORDER BY precipitation DESC
            LIMIT 5
            """,
            (city,),
        )
        print("\nTop rainy days:")
        if rainy_days:
            print(tabulate(rainy_days, headers=["date", "mm"], tablefmt="simple"))
        else:
            print("  none")


def print_trend_report(city: str, db_path=DB_PATH) -> None:
    """
    Answer: did temperature swing a lot, and which days stood out?
    Uses window functions where they match the question, not as a feature demo.
    """
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()

        count = _rows(
            cursor, "SELECT COUNT(*) FROM weather_data WHERE city = ?", (city,)
        )[0][0]
        if count == 0:
            print(f"No rows for {city!r} in weather_data")
            return

        print(f"\n=== Trend report: {city} ===")

        trend = _rows(
            cursor,
            """
            SELECT
                date,
                temp_max,
                ROUND(
                    AVG(temp_max) OVER (
                        ORDER BY date
                        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                    ),
                    2
                ) AS moving_avg_3d,
                ROUND(
                    temp_max - LAG(temp_max) OVER (ORDER BY date),
                    1
                ) AS day_change
            FROM weather_data
            WHERE city = ?
            ORDER BY date
            """,
            (city,),
        )
        print("\nDaily max temp with 3-day average and day-over-day change:")
        print(tabulate(trend, headers=["date", "max", "avg_3d", "delta"], tablefmt="simple"))

        outliers = _rows(
            cursor,
            """
            SELECT date, temp_max, deviation
            FROM (
                SELECT
                    date,
                    temp_max,
                    ROUND(
                        temp_max - (SELECT AVG(temp_max) FROM weather_data WHERE city = ?),
                        2
                    ) AS deviation,
                    RANK() OVER (ORDER BY temp_max DESC) AS heat_rank
                FROM weather_data
                WHERE city = ?
            )
            WHERE heat_rank <= 3
            ORDER BY heat_rank
            """,
            (city, city),
        )
        print("\nHottest days vs period average:")
        print(tabulate(outliers, headers=["date", "max", "vs_avg"], tablefmt="simple"))

        wet_days = _rows(
            cursor,
            """
            SELECT date, precipitation
            FROM weather_data
            WHERE city = ?
              AND precipitation > (
                  SELECT AVG(precipitation) FROM weather_data WHERE city = ?
              )
            ORDER BY precipitation DESC
            """,
            (city, city),
        )
        print("\nDays wetter than the period average:")
        if wet_days:
            print(tabulate(wet_days, headers=["date", "mm"], tablefmt="simple"))
        else:
            print("  none")

        swings = _rows(
            cursor,
            """
            WITH daily_range AS (
                SELECT
                    date,
                    ROUND(temp_max - temp_min, 2) AS swing,
                    ROW_NUMBER() OVER (ORDER BY (temp_max - temp_min) DESC) AS rn
                FROM weather_data
                WHERE city = ?
            )
            SELECT date, swing
            FROM daily_range
            WHERE rn <= 3
            """,
            (city,),
        )
        print("\nLargest day/night temperature swings:")
        print(tabulate(swings, headers=["date", "swing_c"], tablefmt="simple"))

        enriched = _rows(
            cursor,
            """
            SELECT w.date, w.temp_max, c.lat, c.lon
            FROM weather_data w
            JOIN cities c ON c.name = w.city
            WHERE w.city = ?
            ORDER BY w.date
            LIMIT 5
            """,
            (city,),
        )
        print("\nSample rows joined with city reference:")
        print(tabulate(enriched, headers=["date", "max", "lat", "lon"], tablefmt="simple"))
