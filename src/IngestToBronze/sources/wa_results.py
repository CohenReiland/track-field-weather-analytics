"""Results pages for one meet: fetch every day of it and keep the raw pages."""

from datetime import datetime, timezone

from common.http_client import HttpClient
from common.next_data import extract_next_data

RESULTS_URL = (
    "https://worldathletics.org/competition/calendar-results/results/{competition_id}"
)


def parse_days(html: str) -> list[int]:
    """
    Read which days a meet has from one of its results pages.
    """
    next_data = extract_next_data(html)
    days = next_data["props"]["pageProps"]["calendarEventsResults"]["options"]["days"]

    return [day["day"] for day in days]


def _fetch_day(client: HttpClient, url: str, competition_id: int, day: int) -> dict:
    """
    Fetch one day's results page for a meet.

    Returns a raw page dict with "competition_id", "day", "url", "fetched_at", "status", and "html".
    """
    resp = client.get(url, params={"day": day})
    return {
        "competition_id": competition_id,
        "day": day,
        "url": resp.url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "status": resp.status_code,
        "html": resp.text,
    }


def fetch_results(client: HttpClient, competition_id: int) -> list[dict]:
    """Download every day's results page for one meet."""
    raw_pages = []
    url = RESULTS_URL.format(competition_id=competition_id)

    # Fetch the first day to find out how many days there are. Always fetch day 1 first.
    page = _fetch_day(client, url, competition_id, day=1)
    raw_pages.append(page)
    days = parse_days(page["html"])

    # Loop through the remaining days (if any) and fetch each one
    for day in days:
        if day == 1:
            continue
        page = _fetch_day(client, url, competition_id, day=day)
        raw_pages.append(page)

    return raw_pages


# Check: run from the repo root with  python src/IngestToBronze/sources/wa_results.py
if __name__ == "__main__":
    import logging
    from pathlib import Path

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    # Read the days from the saved pages. Expect [1] for Oslo and [1, 2] for Brussels.
    for name in ["results_7174056_day1.html", "results_7214029_day1.html"]:
        page = Path("tests/test_html", name).read_text(encoding="utf-8")
        print(f"1. {name}: days = {parse_days(page)}")

    client = HttpClient("CSCI422-student-project (NDSU)")

    # Fetch a one-day and a two-day meet. Expect 1 page and 2 pages, each with events.
    for competition_id, expected_pages in [(7174056, 1), (7214029, 2)]:
        pages = fetch_results(client, competition_id)
        print(
            f"\n2. Meet {competition_id}: {len(pages)} page(s) (expect {expected_pages})"
        )
        for p in pages:
            results = extract_next_data(p["html"])["props"]["pageProps"][
                "calendarEventsResults"
            ]
            print(
                f"   day {p['day']}: status {p['status']}, "
                f"{len(results['eventTitles'])} event groups, {len(p['html']):,} chars, {p['url']}"
            )

    # The two Brussels days should be different pages.
    print("\n3. Brussels day 1 and day 2 differ:", pages[0]["html"] != pages[1]["html"])
