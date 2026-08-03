import json

import pytest

from weather_etl import cache


def test_cache_roundtrip(tmp_path, monkeypatch):
    cache_file = tmp_path / "weather_cache.json"
    monkeypatch.setattr(cache, "CACHE_FILE", cache_file)

    payload = {"daily": {"time": ["2026-08-01"]}}
    cache.save(payload)

    assert json.loads(cache_file.read_text(encoding="utf-8")) == payload
    assert cache.load() == payload


def test_cache_load_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_FILE", tmp_path / "missing.json")
    assert cache.load() is None
