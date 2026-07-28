import time
import requests
import pandas as pd
import sqlite3
import json
import os
from tabulate import tabulate

# --------------------- CACHE ---------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(SCRIPT_DIR, 'weather_cache.json')
DB_NAME = os.path.join(SCRIPT_DIR, 'weather.db')

def save_cache(data):
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f" Кэш сохранён в {CACHE_FILE}")

def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

# --------------------- EXTRACT ---------------------
def extract_weather(lat=55.75, lon=37.62, days=7, max_retries=3, use_cache=True):
    """
    Запрашивает погоду для указанных координат за последние days(7) дней.
    Параметры по умолчанию: Москва (55.75, 37.62), 7 дней.
    """
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
        f"&timezone=auto&past_days={days}"
    )
    headers = {"User-Agent": "WeatherETL/1.0"}

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=30)
            if response.status_code == 200:
                data = response.json()
                save_cache(data)
                return data
            if response.status_code in (502, 503, 504, 429):
                print(f" Попытка {attempt}/{max_retries}: ошибка {response.status_code}, ждём {2**attempt} сек...")
                time.sleep(2**attempt)
                continue
            raise Exception(f"API error: {response.status_code} – {response.text[:200]}")
        except requests.exceptions.Timeout:
            print(f" Попытка {attempt}/{max_retries}: таймаут, ждём 5 сек...")
            time.sleep(5)
        except Exception as e:
            print(f" Ошибка запроса: {e}")
            time.sleep(2)

    # Кэш используется как fallback, чтобы при повторном запуске мы получали свежие данные, если API жив.
    if use_cache:
        cached = load_cache()
        if cached:
            print(" Использую локальный кэш (API недоступен)")
            return cached

    raise Exception(" Нет данных: API недоступен, кэш отсутствует.")

# --------------------- TRANSFORM ---------------------
def transform_weather(raw_data, city=None):
    """
    Превращает ответ API в pandas DataFrame с колонками:
    date, temp_max, temp_min, precipitation, city
    """
    daily = raw_data.get('daily', {})
    if not daily:
        raise ValueError("В ответе API нет поля 'daily'")

    dates = daily.get('time', [])
    temp_max = daily.get('temperature_2m_max', [])
    temp_min = daily.get('temperature_2m_min', [])
    precip = daily.get('precipitation_sum', [])
    city_name = city if city is not None else 'Unknown'

    rows = []
    for i, date in enumerate(dates):
        rows.append({
            'date': date,
            'temp_max': temp_max[i] if i < len(temp_max) else None,
            'temp_min': temp_min[i] if i < len(temp_min) else None,
            'precipitation': precip[i] if i < len(precip) else 0.0,
            'city': city_name
        })
    df = pd.DataFrame(rows)
    df['date'] = pd.to_datetime(df['date'])
    df['temp_max'] = df['temp_max'].astype(float)
    df['temp_min'] = df['temp_min'].astype(float)
    df['precipitation'] = df['precipitation'].fillna(0.0).astype(float)
    return df

# --------------------- LOAD ---------------------
def load_to_sqlite(df, db_name=DB_NAME, table_name='weather_data'):
    with sqlite3.connect(db_name) as conn:
        df.to_sql(table_name, conn, if_exists='replace', index=False)
    print(f" Данные загружены в SQLite (таблица {table_name})")

# --------------------- СПРАВОЧНИК ГОРОДОВ ---------------------
def load_cities_dict(db_name=DB_NAME):
    cities = [
        (1, 'Москва', 55.75, 37.62),
        (2, 'Санкт-Петербург', 59.93, 30.31),
        (3, 'Лондон', 51.51, -0.13),
    ]
    with sqlite3.connect(db_name) as conn:
        conn.execute("DROP TABLE IF EXISTS cities")
        conn.execute("""
            CREATE TABLE cities (
                id INTEGER PRIMARY KEY,
                name TEXT,
                lat REAL,
                lon REAL
            )
        """)
        conn.executemany("INSERT INTO cities (id, name, lat, lon) VALUES (?, ?, ?, ?)", cities)
        conn.commit()
    print(" Справочник городов создан")

# --------------------- ANALYZE ---------------------
def analyze(db_name=DB_NAME):
    with sqlite3.connect(db_name) as conn:
        cursor = conn.cursor()

        print("\n Средняя максимальная температура за период:")
        cursor.execute("SELECT AVG(temp_max) FROM weather_data")
        avg_max = cursor.fetchone()[0]
        print(f"  {avg_max:.2f} °C")

        print("\n Средняя минимальная температура за период:")
        cursor.execute("SELECT AVG(temp_min) FROM weather_data")
        avg_min = cursor.fetchone()[0]
        print(f"  {avg_min:.2f} °C")

        print("\n Самый тёплый день (макс. температура):")
        cursor.execute("SELECT date, temp_max FROM weather_data ORDER BY temp_max DESC LIMIT 1")
        row = cursor.fetchone()
        if row:
            print(f"  {row[0]}: {row[1]} °C")

        print("\n Самый холодный день (мин. температура):")
        cursor.execute("SELECT date, temp_min FROM weather_data ORDER BY temp_min LIMIT 1")
        row = cursor.fetchone()
        if row:
            print(f"  {row[0]}: {row[1]} °C")

        print("\n Общее количество осадков за период:")
        cursor.execute("SELECT SUM(precipitation) FROM weather_data")
        total_precip = cursor.fetchone()[0] or 0.0
        print(f"  {total_precip:.2f} мм")

        print("\n Дни с осадками (>0 мм):")
        cursor.execute("SELECT date, precipitation FROM weather_data WHERE precipitation > 0 ORDER BY precipitation DESC")
        rows = cursor.fetchall()
        if rows:
            print(tabulate(rows[:5], headers=["Дата", "Осадки, мм"], tablefmt="psql"))
        else:
            print("  Осадков не было.")

        print("\n Тренд максимальной температуры (по датам):")
        cursor.execute("SELECT date, temp_max FROM weather_data ORDER BY date")
        rows = cursor.fetchall()
        if rows:
            print(tabulate(rows, headers=["Дата", "Макс. °C"], tablefmt="psql"))

        print("\n День с максимальной разницей между max и min (суточный перепад):")
        cursor.execute("""
            SELECT date, (temp_max - temp_min) as diff
            FROM weather_data
            ORDER BY diff DESC
            LIMIT 1
        """)
        row = cursor.fetchone()
        if row:
            print(f"  {row[0]}: разница {row[1]:.2f} °C")

# --------------------- ADVANCED ANALYSIS ---------------------
def advanced_analysis(db_name=DB_NAME, city_id=1):
    """
    Демонстрация продвинутых SQL-конструкций: оконные функции, CTE, подзапросы, JOIN.
    """
    with sqlite3.connect(db_name) as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM weather_data")
        if cursor.fetchone()[0] == 0:
            print(" Нет данных для расширенного анализа.")
            return

        print("\n" + "="*50)
        print(" РАСШИРЕННЫЙ SQL-АНАЛИЗ")
        print("="*50)

        print("\n Скользящее среднее max температуры за 3 дня (оконная функция AVG OVER):")
        cursor.execute("""
            SELECT date, temp_max,
                   ROUND(AVG(temp_max) OVER (ORDER BY date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3d
            FROM weather_data
            ORDER BY date
        """)
        for row in cursor.fetchall():
            print(f"  {row[0]}: {row[1]} °C  (сред. за 3 дня: {row[2]})")

        print("\n Отклонение от среднего за весь период (подзапрос в SELECT):")
        cursor.execute("""
            SELECT date, temp_max,
                   ROUND(temp_max - (SELECT AVG(temp_max) FROM weather_data), 2) AS deviation
            FROM weather_data
            ORDER BY deviation DESC
        """)
        for row in cursor.fetchall()[:5]:
            print(f"  {row[0]}: {row[1]} °C  (отклонение {row[2]:+.2f})")

        print("\n Ранжирование дней по max температуре (RANK OVER):")
        cursor.execute("""
            SELECT date, temp_max,
                   RANK() OVER (ORDER BY temp_max DESC) AS rank_max
            FROM weather_data
            ORDER BY rank_max
        """)
        for row in cursor.fetchall():
            print(f"  {row[0]}: {row[1]} °C  (ранг {row[2]})")

        print("\n Изменение max температуры относительно предыдущего дня (LAG):")
        cursor.execute("""
            SELECT date, temp_max,
                   LAG(temp_max) OVER (ORDER BY date) AS prev_temp,
                   ROUND(temp_max - LAG(temp_max) OVER (ORDER BY date), 1) AS diff
            FROM weather_data
            ORDER BY date
        """)
        for row in cursor.fetchall():
            if row[2] is not None:
                print(f"  {row[0]}: {row[1]} °C  (изменение: {row[3]:+.1f})")
            else:
                print(f"  {row[0]}: {row[1]} °C  (нет предыдущего)")

        print("\n Дни с осадками (>0 мм):")
        cursor.execute("SELECT date, precipitation FROM weather_data WHERE precipitation > 0 ORDER BY precipitation DESC")
        rows = cursor.fetchall()
        if rows:
            print(tabulate(rows[:5], headers=["Дата", "Осадки, мм"], tablefmt="psql"))
        else:
            print("  Осадков не было.")

        print("\n Топ-3 дня по суточному перепаду (CTE + ROW_NUMBER):")
        cursor.execute("""
            WITH diffs AS (
                SELECT date, (temp_max - temp_min) AS diff,
                       ROW_NUMBER() OVER (ORDER BY (temp_max - temp_min) DESC) AS rn
                FROM weather_data
            )
            SELECT date, ROUND(diff, 2) AS diff
            FROM diffs
            WHERE rn <= 3
        """)
        for row in cursor.fetchall():
            print(f"  {row[0]}: {row[1]} °C")

        print("\n JOIN со справочником городов:")
        cursor.execute("""
            SELECT w.date, w.temp_max, c.name AS city
            FROM weather_data w
            JOIN cities c ON c.id = ?
            ORDER BY w.date
            LIMIT 5
        """, (city_id,))
        rows = cursor.fetchall()
        if rows:
            print(tabulate(rows, headers=["Дата", "Макс. °C", "Город"], tablefmt="psql"))

# --------------------- MAIN ---------------------
if __name__ == "__main__":
    print(" Запуск ETL (погодные данные) ...")
    lat = 55.75
    lon = 37.62
    days = 10

    raw = extract_weather(lat=lat, lon=lon, days=days)
    df = transform_weather(raw)
    load_to_sqlite(df)
    load_cities_dict()
    analyze()
    advanced_analysis()
    print(" Выполнено! Результаты в консоли выше.")