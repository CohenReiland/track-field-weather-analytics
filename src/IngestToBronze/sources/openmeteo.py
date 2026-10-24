"""Open-Meteo historical weather: one call per meet, response kept exactly as it came back."""

import json

from common.http_client import HttpClient

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# Hourly variables to request (see the Open-Meteo historical weather docs).
HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "apparent_temperature",
    "precipitation",
    "surface_pressure",
    "wind_speed_10m",
    "wind_direction_10m",
]


def build_params(venue: dict, start_date: str, end_date: str) -> dict:
    """Query parameters for one meet's weather."""

    return {
        "latitude": venue["latitude"],
        "longitude": venue["longitude"],
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": venue["timezone"],
        "wind_speed_unit": "ms",
    }


def fetch_weather(
    client: HttpClient, venue: dict, start_date: str, end_date: str
) -> str:
    """Download one meet's hourly weather. Returns the response body as text (raw JSON)."""

    resp = client.get(ARCHIVE_URL, params=build_params(venue, start_date, end_date))
    return resp.text


def is_complete(raw_json: str) -> bool:
    """True if every hour has a temperature.

    A run that gets an incomplete response should log it as failed, so the next run fetches it again.
    """
    data = json.loads(raw_json)
    hourly = data.get("hourly", {})
    temperature = hourly.get("temperature_2m", [])

    # Return True only if the list isn't empty and has no None values
    return bool(temperature) and all(t is not None for t in temperature)


# Check: run from the repo root with  python src/IngestToBronze/sources/openmeteo.py
if __name__ == "__main__":
    import logging

    from common.venues import load_venues

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    venues = load_venues()
    brussels = venues["Boudewijnstadion, Bruxelles (BEL)"]
    client = HttpClient("CSCI422-student-project (NDSU)")

    # 1. Parameters for Brussels 2026 (two-day meet, 4-5 Sept).
    params = build_params(brussels, "2026-09-04", "2026-09-05")
    print("1. Params:", params)

    # 2. Fetch it. Expect 48 hours (2 days), local time zone, wind in m/s.
    raw = fetch_weather(client, brussels, "2026-09-04", "2026-09-05")
    data = json.loads(raw)
    hourly = data["hourly"]
    print(
        f"\n2. {len(hourly['time'])} hours, timezone {data['timezone']}, units {data['hourly_units']}"
    )

    # 3. The session window on day 1 (from venues.csv). These are the hours Silver -> Gold will average.
    start, end = brussels["session_start_local"], brussels["session_end_local"]
    print(f"\n3. Day 1 session window {start}-{end}:")
    for t, temp, hum, wind in zip(
        hourly["time"],
        hourly["temperature_2m"],
        hourly["relative_humidity_2m"],
        hourly["wind_speed_10m"],
    ):
        if t.startswith("2026-09-04") and start <= t[11:16] <= end:
            print(f"   {t}  {temp:5.1f} °C  {hum:3.0f} %  {wind:4.1f} m/s")

    # 4. Completeness check on a real response and on a made-up one with a missing hour.
    fake = json.dumps({"hourly": {"temperature_2m": [18.5, None, 17.9]}})
    print("\n4. is_complete(real):", is_complete(raw), "(expect True)")
    print("   is_complete(missing hour):", is_complete(fake), "(expect False)")

    # 5. Oslo 2024 too, a one-day meet: expect 24 hours.
    oslo = venues["Bislett Stadion, Oslo (NOR)"]
    print(
        "\n5. Oslo 2024-05-30:",
        len(
            json.loads(fetch_weather(client, oslo, "2024-05-30", "2024-05-30"))[
                "hourly"
            ]["time"]
        ),
        "hours",
    )
