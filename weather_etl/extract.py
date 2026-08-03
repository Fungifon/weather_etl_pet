import logging
import time

import requests

from weather_etl import cache
from weather_etl.config import (
    DEFAULT_RETRIES,
    OPEN_METEO_URL,
    REQUEST_TIMEOUT,
    USER_AGENT,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {502, 503, 504, 429}


def fetch_weather(
    lat: float,
    lon: float,
    days: int,
    max_retries: int = DEFAULT_RETRIES,
    use_cache: bool = True,
) -> dict:
    """Request daily weather from Open-Meteo, with retries and cache fallback."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto",
        "past_days": days,
    }
    headers = {"User-Agent": USER_AGENT}

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(
                OPEN_METEO_URL,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.exceptions.Timeout:
            logger.warning("Attempt %s/%s timed out", attempt, max_retries)
            time.sleep(5)
            continue
        except requests.RequestException as exc:
            logger.warning("Attempt %s/%s failed: %s", attempt, max_retries, exc)
            time.sleep(2)
            continue

        if response.status_code == 200:
            payload = response.json()
            cache.save(payload)
            return payload

        if response.status_code in RETRYABLE_STATUS:
            delay = 2**attempt
            logger.warning(
                "Attempt %s/%s: HTTP %s, retrying in %ss",
                attempt,
                max_retries,
                response.status_code,
                delay,
            )
            time.sleep(delay)
            continue

        response.raise_for_status()

    if use_cache:
        cached = cache.load()
        if cached is not None:
            logger.warning("API unavailable, using last cached response")
            return cached

    raise RuntimeError("API unavailable and no cache file found")
