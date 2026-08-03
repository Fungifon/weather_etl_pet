import json
import logging
from typing import Any

from weather_etl.config import CACHE_FILE

logger = logging.getLogger(__name__)


def save(data: dict[str, Any]) -> None:
    with CACHE_FILE.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    logger.info("Saved API response to %s", CACHE_FILE)


def load() -> dict[str, Any] | None:
    if not CACHE_FILE.exists():
        return None
    with CACHE_FILE.open(encoding="utf-8") as handle:
        return json.load(handle)
