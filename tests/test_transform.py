import pytest

from weather_etl.transform import to_dataframe

SAMPLE_RESPONSE = {
    "daily": {
        "time": ["2026-07-28", "2026-07-29", "2026-07-30"],
        "temperature_2m_max": [24.1, 25.0, None],
        "temperature_2m_min": [14.2, 15.1, 13.0],
        "precipitation_sum": [0.0, 2.5, None],
    }
}


def test_to_dataframe_shapes_and_types():
    frame = to_dataframe(SAMPLE_RESPONSE, city="Москва")

    assert list(frame.columns) == ["date", "city", "temp_max", "temp_min", "precipitation"]
    assert len(frame) == 3
    assert frame["city"].unique().tolist() == ["Москва"]
    assert frame["precipitation"].tolist() == [0.0, 2.5, 0.0]
    assert str(frame["date"].dtype).startswith("datetime")


def test_to_dataframe_requires_daily_block():
    with pytest.raises(ValueError, match="daily"):
        to_dataframe({}, city="Москва")
