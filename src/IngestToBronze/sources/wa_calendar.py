"""Diamond League calendar: page through it, keep the raw pages, and list the meets."""

from datetime import datetime, timezone

from common.http_client import HttpClient
from shared.next_data import extract_next_data

CALENDAR_URL = "https://worldathletics.org/competition/calendar-results"
DIAMOND_LEAGUE_GROUP_ID = 627
# The calendar returns up to 100 meets per page
PAGE_SIZE = 100

# The meet fields ingestion needs. Everything else stays in the raw page for later.
MEET_FIELDS = ["id", "name", "venue", "startDate", "endDate", "hasResults"]


def parse_calendar(html: str) -> tuple[list[dict], int]:
    """
    Read one calendar page.
    Returns (meets on this page, total number of meets across all pages).
    """
    # Get the JSON
    next_data = extract_next_data(html)
    initial_events = next_data["props"]["pageProps"]["initialEvents"]
    # Build the list of meets, keeping only MEET_FIELDS for each one
    meets = []
    for meet in initial_events["results"]:
        meets.append({k: meet[k] for k in MEET_FIELDS})

    total = initial_events["hits"]
    return meets, total


def fetch_calendar(
    client: HttpClient,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """
    Download every calendar page for the Diamond League.

    Returns (raw pages, meets). Each raw page is a dict with keys "html", "url", "offset", "fetched_at", and "status".
    """
    raw_pages = []
    meets = []

    # Loop through pages until we get an empty page or reach the total number of meets
    for offset in range(0, 10000, PAGE_SIZE):
        params = {
            "competitionGroupId": DIAMOND_LEAGUE_GROUP_ID,
            "offset": offset,
        }
        if start_date:
            params["startDate"] = start_date
        if end_date:
            params["endDate"] = end_date

        resp = client.get(CALENDAR_URL, params=params)
        raw_pages.append(
            {
                "html": resp.text,
                "url": resp.url,
                "offset": offset,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": resp.status_code,
            }
        )

        page_meets, total = parse_calendar(resp.text)
        meets.extend(page_meets)

        if len(page_meets) == 0 or offset + PAGE_SIZE >= total:
            break
    return raw_pages, meets


# Check: run from the repo root with  python src/IngestToBronze/sources/wa_calendar.py
if __name__ == "__main__":
    import logging
    from collections import Counter
    from pathlib import Path

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    # Offline: parse the saved calendar page. Expect 100 meets and a total of 262.
    page = Path("tests/test_html/calendar_offset0.html").read_text(encoding="utf-8")
    meets_on_page, total = parse_calendar(page)
    print(f"1. Saved page: {len(meets_on_page)} meets on the page, {total} in total")
    print("   First meet:", meets_on_page[0])

    client = HttpClient("CSCI422-student-project (NDSU)")

    # Weekly mode: one season. Expect 15 meets for 2026 on 1 page.
    pages, meets = fetch_calendar(client, "2026-01-01", "2026-12-31")
    print(f"\n2. 2026 season: {len(pages)} page(s), {len(meets)} meets")

    # Backfill mode: every season. Expect 3 pages, 262 meets, about 232 with results.
    pages, meets = fetch_calendar(client)
    with_results = [m for m in meets if m["hasResults"]]
    ids = [m["id"] for m in meets]
    print(
        f"\n3. Backfill: {len(pages)} pages, {len(meets)} meets, {len(with_results)} with results"
    )
    print("   Duplicate ids:", len(ids) - len(set(ids)), "(expect 0)")
    print(
        "   Seasons:",
        min(m["startDate"] for m in meets)[:4],
        "to",
        max(m["startDate"] for m in meets)[:4],
    )

    # Distinct venues among meets with results
    venues = Counter(m["venue"] for m in with_results)
    print(f"\n4. {len(venues)} distinct venue strings:")
    for venue, count in sorted(venues.items()):
        print(f"   {count:3}  {venue}")
