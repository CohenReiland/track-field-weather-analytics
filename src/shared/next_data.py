"""Pull the __NEXT_DATA__ JSON out of a World Athletics page."""

import json
import re

# The script tag that holds the page's JSON
NEXT_DATA_PATTERN = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>', re.DOTALL)

# Extract the __NEXT_DATA__ JSON from the given HTML.
def extract_next_data(html: str) -> dict:
    """Return the page's embedded __NEXT_DATA__ JSON as a dict.

    Raises ValueError if the page has no __NEXT_DATA__ tag.
    """
    match = NEXT_DATA_PATTERN.search(html)
    if not match:
        raise ValueError(f"No __NEXT_DATA__ tag found. Page starts with: {html[:100]!r}")
    return json.loads(match.group(1))


if __name__ == "__main__":
    from pathlib import Path

    page = Path("tests/test_html/results_7174056_day1.html").read_text(encoding="utf-8")
    data = extract_next_data(page)
    print(data["props"]["pageProps"]["calendarEventsResults"]["competition"]["name"])
