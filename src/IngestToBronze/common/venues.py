"""Venue reference data: coordinates, time zone, and typical session window per venue."""

import csv
from pathlib import Path

# venues.csv sits next to this file
VENUES_CSV = Path(__file__).parent / "venues.csv"


def load_venues(path: Path = VENUES_CSV) -> dict[str, dict]:
    """Read venues.csv into a dict keyed by the exact World Athletics venue string.

    Values are strings as they appear in the CSV.
    """
    # The CSV has a header row, so use csv.DictReader to get each row as a dictionary.
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return {row["wa_venue"]: row for row in reader}


# Check: run from the repo root with  python src/IngestToBronze/common/venues.py
# Needs the time zone database locally:  pip install tzdata
if __name__ == "__main__":
    import re
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    from common.http_client import HttpClient
    from sources.wa_calendar import fetch_calendar

    venues = load_venues()
    print(f"Loaded {len(venues)} venues from {VENUES_CSV.name}\n")

    # 1. Every venue of a meet with results needs a row (3 calendar requests).
    _, meets = fetch_calendar(HttpClient("CSCI422-student-project (NDSU)"))
    needed = {m["venue"] for m in meets if m["hasResults"]}
    missing = sorted(needed - venues.keys())
    print(f"1. Venues with results: {len(needed)}, missing from CSV: {len(missing)}")
    for name in missing:
        print("   MISSING:", name)

    # 2. Every row must be filled in and make sense.
    time_pattern = re.compile(r"^\d{2}:\d{2}$")  # HH:MM, 24-hour
    problems = []
    for name, row in venues.items():
        empty = [col for col, value in row.items() if not value.strip()]
        if empty:
            problems.append(f"{name}: empty {empty}")
            continue
        if (
            not -90 <= float(row["latitude"]) <= 90
            or not -180 <= float(row["longitude"]) <= 180
        ):
            problems.append(f"{name}: latitude/longitude out of range")
        try:
            ZoneInfo(row["timezone"])
        except ZoneInfoNotFoundError:
            problems.append(f"{name}: unknown time zone {row['timezone']!r}")
        start, end = row["session_start_local"], row["session_end_local"]
        if not (time_pattern.match(start) and time_pattern.match(end)):
            problems.append(
                f"{name}: session times must look like 19:00, got {start!r}-{end!r}"
            )
        elif start >= end:
            problems.append(f"{name}: session starts after it ends ({start}-{end})")

    print(f"\n2. Rows with problems: {len(problems)}")
    for p in problems:
        print("  ", p)

    if not missing and not problems:
        print("\nvenues.csv is complete")
