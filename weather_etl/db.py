import sqlite3

import pandas as pd

from weather_etl.config import CITIES, DB_PATH


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def init_schema(conn: sqlite3.Connection) -> None:
    weather_columns = _table_columns(conn, "weather_data") if _table_exists(conn, "weather_data") else set()
    if weather_columns and "city" not in weather_columns:
        conn.execute("DROP TABLE weather_data")

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS weather_data (
            date TEXT NOT NULL,
            city TEXT NOT NULL,
            temp_max REAL,
            temp_min REAL,
            precipitation REAL,
            PRIMARY KEY (date, city)
        );

        DROP TABLE IF EXISTS cities;
        CREATE TABLE cities (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            lat REAL NOT NULL,
            lon REAL NOT NULL
        );
        """
    )


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone()
    return row is not None


def seed_cities(conn: sqlite3.Connection) -> None:
    rows = [
        (index, city["name"], city["lat"], city["lon"])
        for index, city in enumerate(CITIES.values(), start=1)
    ]
    conn.executemany(
        "INSERT INTO cities (id, name, lat, lon) VALUES (?, ?, ?, ?)",
        rows,
    )


def upsert_weather(frame: pd.DataFrame, db_path=DB_PATH) -> None:
    export = frame.copy()
    export["date"] = export["date"].dt.strftime("%Y-%m-%d")
    city = export["city"].iloc[0]

    with sqlite3.connect(db_path) as conn:
        init_schema(conn)
        seed_cities(conn)
        conn.execute("DELETE FROM weather_data WHERE city = ?", (city,))
        export.to_sql("weather_data", conn, if_exists="append", index=False)
