"""Save a few real World Athletics pages so code can be tried without the internet.

Run once from the repo root:  python tests/save_test_html.py
"""

import time
from pathlib import Path
import requests

# Folder the pages are saved in: tests/test_html (next to this file).
TEST_HTML_DIR = Path(__file__).parent / "test_html"

# Pages to save: file name -> URL.
BASE = "https://worldathletics.org/competition/calendar-results"
TEST_PAGES = {
    "calendar_offset0.html": f"{BASE}?competitionGroupId=627&offset=0",  # First page of the Diamond League calendar
    "results_7174056_day1.html": f"{BASE}/results/7174056?day=1",  # Oslo 2024, a one-day meet
    "results_7214029_day1.html": f"{BASE}/results/7214029?day=1",  # Brussels 2026, day 1 of 2
    "results_7214029_day2.html": f"{BASE}/results/7214029?day=2",  # Brussels 2026, day 2 of 2
}

# Tells the site who is asking.
HEADERS = {"User-Agent": "CSCI422-student-project (NDSU)"}


def main():
    TEST_HTML_DIR.mkdir(parents=True, exist_ok=True)
    pages = {}

    for filename, url in TEST_PAGES.items():
        # Download the page. Stop if the site sends back an error.
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()

        # Make sure the page has the data we need.
        assert 'id="__NEXT_DATA__"' in resp.text, f"No embedded JSON in {url}"

        # Save it and print what was saved.
        (TEST_HTML_DIR / filename).write_text(resp.text, encoding="utf-8")
        pages[filename] = resp.text
        print(f"saved {filename:28} {len(resp.text):>8,} chars  ({resp.status_code})")

        # Wait a second between requests so we don't overload the site.
        time.sleep(1)

    # Day 1 and day 2 should be different pages. If not, ?day= isn't working.
    assert (
        pages["results_7214029_day1.html"] != pages["results_7214029_day2.html"]
    ), "day=1 and day=2 returned the same page"
    print(f"\nAll test HTML saved to {TEST_HTML_DIR}")


# Only run when this file is run directly, not when it's imported.
if __name__ == "__main__":
    main()
