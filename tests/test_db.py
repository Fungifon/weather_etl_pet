import sqlite3

import pandas as pd

from weather_etl.db import upsert_weather


def test_upsert_replaces_city_rows(tmp_path):
    db_path = tmp_path / "weather.db"
    first = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-08-01"]),
            "city": ["Москва"],
            "temp_max": [20.0],
            "temp_min": [10.0],
            "precipitation": [0.0],
        }
    )
    second = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-08-01", "2026-08-02"]),
            "city": ["Москва", "Москва"],
            "temp_max": [21.0, 22.0],
            "temp_min": [11.0, 12.0],
            "precipitation": [1.0, 0.0],
        }
    )

    upsert_weather(first, db_path=db_path)
    upsert_weather(second, db_path=db_path)

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT date, temp_max FROM weather_data WHERE city = 'Москва' ORDER BY date"
        ).fetchall()

    assert rows == [("2026-08-01", 21.0), ("2026-08-02", 22.0)]
