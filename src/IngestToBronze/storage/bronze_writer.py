"""Write raw pages to Bronze: gzipped HTML plus a small metadata JSON next to each.

base_path is the Bronze root:
  locally     data/bronze
  Databricks  /Volumes/fall2026_abd/trackfield/raw

Layout under base_path:
  worldathletics/calendar_raw/ingest_date=(Date)/offset=(N).html.gz
  worldathletics/results_raw/ingest_date=(Date)/competition_id=(ID)/day=(N).html.gz
  openmeteo/hourly_raw/ingest_date=(Date)/competition_id=(ID)/weather.json
"""

import gzip
import json
from pathlib import Path


def _write_page(folder: Path, name: str, page: dict) -> str:
    """Save one raw page as <name>.html.gz plus <name>.json metadata in folder.

    The metadata is every key of the page except "html".
    Returns the path of the .html.gz file as a string with forward slashes.
    """
    # Make sure the folder exists
    folder.mkdir(parents=True, exist_ok=True)

    html_path = folder / f"{name}.html.gz"
    # gzip the page's html and write it to the folder
    with gzip.open(html_path, "wt", encoding="utf-8") as f:
        f.write(page["html"])

    # build the metadata with every key except "html" and write it to the folder
    metadata = {k: v for k, v in page.items() if k != "html"}
    with open(folder / f"{name}.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # Return the .html.gz path
    return (html_path).as_posix()


def save_calendar_page(base_path: str, ingest_date: str, page: dict) -> str:
    """Save one calendar page from wa_calendar.fetch_calendar. Returns the .html.gz path."""
    folder = (
        Path(base_path)
        / "worldathletics"
        / "calendar_raw"
        / f"ingest_date={ingest_date}"
    )

    name = f"offset={page['offset']}"
    return _write_page(folder, name, page)


def save_results_page(base_path: str, ingest_date: str, page: dict) -> str:
    """Save one results page from wa_results.fetch_results. Returns the .html.gz path."""
    folder = (
        Path(base_path)
        / "worldathletics"
        / "results_raw"
        / f"ingest_date={ingest_date}"
        / f"competition_id={page['competition_id']}"
    )

    name = f"day={page['day']}"
    return _write_page(folder, name, page)


def save_weather(
    base_path: str, ingest_date: str, competition_id: int, raw_json: str
) -> str:
    """Save one Open-Meteo response exactly as it came back. Returns its path."""
    folder = (
        Path(base_path)
        / "openmeteo"
        / "hourly_raw"
        / f"ingest_date={ingest_date}"
        / f"competition_id={competition_id}"
    )
    # Write raw_json to weather.json
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "weather.json", "w", encoding="utf-8") as f:
        f.write(raw_json)

    return (folder / "weather.json").as_posix()


# Check: run from the repo root with  python src/IngestToBronze/storage/bronze_writer.py
# Uses the saved test pages, so no network. Writes to data/bronze (git-ignored).
if __name__ == "__main__":
    from datetime import date

    base_path = "data/bronze"
    ingest_date = date.today().isoformat()
    test_html = Path("tests/test_html")

    # Fake raw pages shaped like the ones fetch_calendar and fetch_results return.
    calendar_page = {
        "offset": 0,
        "url": "https://example/calendar?offset=0",
        "fetched_at": "2026-10-22T12:00:00+00:00",
        "status": 200,
        "html": (test_html / "calendar_offset0.html").read_text(encoding="utf-8"),
    }
    results_pages = [
        {
            "competition_id": 7214029,
            "day": day,
            "url": f"https://example/results/7214029?day={day}",
            "fetched_at": "2026-10-22T12:00:00+00:00",
            "status": 200,
            "html": (test_html / f"results_7214029_day{day}.html").read_text(
                encoding="utf-8"
            ),
        }
        for day in (1, 2)
    ]

    # Save them.
    written = [save_calendar_page(base_path, ingest_date, calendar_page)]
    written += [save_results_page(base_path, ingest_date, p) for p in results_pages]
    written.append(
        save_weather(
            base_path, ingest_date, 7214029, '{"hourly": {"temperature_2m": [18.5]}}'
        )
    )
    print("1. Wrote:")
    for path in written:
        print("  ", path)

    # Read each .html.gz back. It should match the original exactly, and be much smaller.
    print("\n2. Round trip:")
    for path, page in zip(written, [calendar_page] + results_pages):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            same = f.read() == page["html"]
        raw_kb = len(page["html"].encode("utf-8")) / 1024
        gz_kb = Path(path).stat().st_size / 1024
        print(
            f"   {Path(path).name:18} matches original: {same}   {raw_kb:6.0f} KB -> {gz_kb:4.0f} KB"
        )

    # The metadata file should have every key except html.
    meta_path = Path(written[1]).with_name("day=1.json")
    print(f"\n3. {meta_path.as_posix()}:")
    print("  ", json.loads(meta_path.read_text(encoding="utf-8")))

    # Everything under today's ingest_date folders.
    print("\n4. Files on disk:")
    for p in sorted(Path(base_path).rglob("*")):
        if p.is_file() and f"ingest_date={ingest_date}" in p.as_posix():
            print("  ", p.as_posix())
