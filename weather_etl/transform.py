import pandas as pd


def to_dataframe(raw_data: dict, city: str) -> pd.DataFrame:
    """Convert Open-Meteo daily payload into a typed DataFrame."""
    daily = raw_data.get("daily")
    if not daily:
        raise ValueError("API response has no 'daily' block")

    dates = daily.get("time", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_sum", [])

    rows = []
    for index, date in enumerate(dates):
        rows.append(
            {
                "date": date,
                "city": city,
                "temp_max": temp_max[index] if index < len(temp_max) else None,
                "temp_min": temp_min[index] if index < len(temp_min) else None,
                "precipitation": precip[index] if index < len(precip) else 0.0,
            }
        )

    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["temp_max"] = frame["temp_max"].astype(float)
    frame["temp_min"] = frame["temp_min"].astype(float)
    frame["precipitation"] = frame["precipitation"].fillna(0.0).astype(float)
    return frame
