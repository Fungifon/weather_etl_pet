from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CACHE_FILE = PROJECT_DIR / "weather_cache.json"
DB_PATH = PROJECT_DIR / "weather.db"

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "WeatherETL/1.0 (pet project; github.com/Fungifon/weather_etl_pet)"

DEFAULT_CITY = "moscow"
DEFAULT_DAYS = 10
DEFAULT_RETRIES = 3
REQUEST_TIMEOUT = 30

CITIES = {
    "moscow": {"name": "Москва", "lat": 55.75, "lon": 37.62},
    "spb": {"name": "Санкт-Петербург", "lat": 59.93, "lon": 30.31},
    "london": {"name": "Лондон", "lat": 51.51, "lon": -0.13},
}
