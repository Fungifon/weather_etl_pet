# Weather ETL

Небольшой ETL-пайплайн: Open-Meteo API → Pandas → SQLite → SQL-отчёты.

Задача проекта — показать базовый data flow без оркестратора: забрать данные, нормализовать, положить в БД и ответить на несколько аналитических вопросов SQL-ом.

## Стек

- Python 3.10+
- requests, pandas, sqlite3, tabulate
- Open-Meteo (без API-ключа)

## Структура

```
weather_etl/
  config.py      # пути, URL, дефолты
  cache.py       # JSON-кэш последнего успешного ответа API
  extract.py     # HTTP + retry + fallback на кэш
  transform.py   # нормализация daily-блока в DataFrame
  db.py          # схема SQLite и upsert по городу
  analytics.py   # summary и trend-отчёты
  cli.py         # точка входа и argparse
  geocode.py     # поиск координат по названию города
tests/
```

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

python -m weather_etl --city Москва --days 10
python -m weather_etl --city Казань --days 7
python -m weather_etl --report-only --city Москва   # только отчёты из БД
'--days' задаёт количество прошедших дней запроса; фактическое число строк зависит от ответа API
```

Город вводится произвольно (--city Казань): координаты ищет геокодинг Open-Meteo, имя приводится к каноническому виду API. В режиме --report-only имя должно совпадать с сохранённым в базе.

## Что делает пайплайн

1. **Extract** — запрос `past_days` к Open-Meteo, retry на timeout/5xx/429, при полном отказе API чтение `weather_cache.json`.
2. **Transform** — колонки `date`, `city`, `temp_max`, `temp_min`, `precipitation`; приведение типов, `NaN` в осадках → `0`.
3. **Load** — таблицы `cities` (справочник) и `weather_data` (PK: `date + city`). Повторный запуск для того же города перезаписывает его строки.
4. **Reports** — два блока:
   - **Summary** — средние, экстремумы, сумма осадков, топ дождливых дней.
   - **Trend report** — 3-day moving average, day-over-day change, дни влажнее среднего, топ суточных перепадов, JOIN с `cities` по `name`.

## Схема БД

**weather_data**

| column        | type | note              |
|---------------|------|-------------------|
| date          | TEXT | YYYY-MM-DD        |
| city          | TEXT | PK part           |
| temp_max      | REAL | °C                |
| temp_min      | REAL | °C                |
| precipitation | REAL | mm                |

**cities**

| column | type    |
|--------|---------|
| id     | INTEGER |
| name   | TEXT    |
| lat    | REAL    |
| lon    | REAL    |

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```

## Локальные артефакты

В `.gitignore`: `weather.db`, `weather_cache.json`, `.venv/`.
