"""Run the whole ingestion: calendar -> results pages -> weather -> Bronze, with the ingest log."""

import logging
import shutil
from collections import Counter
from datetime import date
from pathlib import Path

from common.http_client import HttpClient
from common.venues import VENUES_CSV, load_venues
from sources import openmeteo
from sources.wa_calendar import fetch_calendar
from sources.wa_results import fetch_results
from storage import bronze_writer
from storage import ingest_log

logger = logging.getLogger(__name__)

USER_AGENT = "CSCI422-student-project (NDSU)"


def _ingest_calendar(
    client: HttpClient, base_path: str, ingest_date: str, mode: str
) -> tuple[list[dict], list[dict]]:
    """Fetch and save the calendar. Returns (meets with results, log rows).

    The calendar is fetched on every run.
    """
    rows = []

    # Pick the date range using mode
    if mode == "backfill":
        start_date = None
        end_date = None
    else:
        year = date.today().year
        start_date = f"{year}-01-01"
        end_date = f"{year}-12-31"

    # Fetch the calendar and save each page to Bronze, logging each page as a success.
    raw_pages, meets = fetch_calendar(client, start_date, end_date)
    for page in raw_pages:
        path = bronze_writer.save_calendar_page(base_path, ingest_date, page)
        rows.append(
            ingest_log.make_row(
                "wa_calendar",
                f"{ingest_date}/offset={page['offset']}",
                "success",
                bronze_path=path,
            )
        )

    # Keep only meets that have results and sort by startDate
    meets = [m for m in meets if m.get("hasResults") is True]
    meets.sort(key=lambda m: m["startDate"])

    return meets, rows


def _ingest_results(
    client: HttpClient,
    base_path: str,
    ingest_date: str,
    meets: list[dict],
    done: set[str],
    limit: int | None,
) -> list[dict]:
    """Fetch and save every day's results page for meets not already done. Returns log rows.

    One log row per meet. It's successful only if every day of the meet was saved,
    so a meet with a failed day is retried next run.
    """
    rows = []

    # Determine which meets need to be processed
    todo = [m for m in meets if str(m["id"]) not in done]
    if limit is not None:
        todo = todo[:limit]

    # Log how many of this run's meets are already done and how many will be fetched
    already_done = sum(1 for m in meets if str(m["id"]) in done)
    logger.info("Results: %d meets already done, fetching %d.", already_done, len(todo))

    # Fetch and save results for each meet, logging success or failure
    for meet in todo:
        try:
            pages = fetch_results(client, meet["id"])
            last_path = None
            for page in pages:
                last_path = bronze_writer.save_results_page(
                    base_path, ingest_date, page
                )
            rows.append(
                ingest_log.make_row(
                    "wa_results",
                    str(meet["id"]),
                    "success",
                    bronze_path=(
                        Path(last_path).parent.as_posix() if last_path else None
                    ),
                )
            )
        except Exception as e:
            logger.warning("Failed to fetch results for meet %s: %s", meet["id"], e)
            rows.append(
                ingest_log.make_row(
                    "wa_results",
                    str(meet["id"]),
                    "failed",
                    message=str(e),
                )
            )

    return rows


def _ingest_weather(
    client: HttpClient,
    base_path: str,
    ingest_date: str,
    meets: list[dict],
    venues: dict[str, dict],
    done: set[str],
    limit: int | None,
) -> list[dict]:
    """Fetch and save one weather response per meet not already done. Returns log rows."""
    rows = []

    # Determine which meets need to be processed
    todo = [m for m in meets if str(m["id"]) not in done]
    if limit is not None:
        todo = todo[:limit]

    # Process each meet, logging success or failure. If the venue is not in venues.csv, skip it.
    for meet in todo:
        venue = venues.get(meet["venue"])
        if venue is None:
            logger.warning(
                "Venue %s not found for meet %s. Skipping.", meet["venue"], meet["id"]
            )
            rows.append(
                ingest_log.make_row(
                    "openmeteo",
                    str(meet["id"]),
                    "skipped",
                    message="venue not in venues.csv",
                )
            )
            continue

        try:
            raw = openmeteo.fetch_weather(
                client, venue, meet["startDate"], meet["endDate"]
            )
            if not openmeteo.is_complete(raw):
                logger.warning("Incomplete weather data for meet %s.", meet["id"])
                rows.append(
                    ingest_log.make_row(
                        "openmeteo",
                        str(meet["id"]),
                        "failed",
                        message="incomplete weather",
                    )
                )
                continue

            path = bronze_writer.save_weather(base_path, ingest_date, meet["id"], raw)
            rows.append(
                ingest_log.make_row(
                    "openmeteo",
                    str(meet["id"]),
                    "success",
                    bronze_path=path,
                )
            )
        except Exception as e:
            logger.warning("Failed to fetch weather for meet %s: %s", meet["id"], e)
            rows.append(
                ingest_log.make_row(
                    "openmeteo",
                    str(meet["id"]),
                    "failed",
                    message=str(e),
                )
            )

    return rows


def run_ingest(
    base_path: str,
    mode: str = "weekly",
    limit: int | None = None,
    spark=None,
    log_table: str | None = None,
    log_location: str | None = None,
) -> Counter:
    """Run one ingestion. Returns counts of log rows by (source, status).

    base_path:     Bronze root (data/bronze locally, the volume path in Databricks)
    mode:          "weekly" (this season) or "backfill" (every season)
    limit:         fetch at most this many meets per source (for testing); None = all
    spark, log_table, log_location:
                   pass all three to use the Delta ingest log; leave them None locally
    """
    if mode not in ("weekly", "backfill"):
        raise ValueError(f"mode must be 'weekly' or 'backfill', got {mode!r}")

    # One ingest_date for the whole run, so every file of this run lands under the same date.
    ingest_date = date.today().isoformat()
    client = HttpClient(USER_AGENT)
    use_log = spark is not None
    rows = []

    # If using the ingest log, create the table if it doesn't exist and read the set of already-done IDs for each source.
    if use_log:
        ingest_log.create_log_table(spark, log_table, log_location)
        done_results = ingest_log.successful_keys(spark, log_table, "wa_results")
        done_weather = ingest_log.successful_keys(spark, log_table, "openmeteo")
    else:
        done_results = set()
        done_weather = set()

    try:
        # Verify and copy venues.csv to Bronze/reference. This is needed for weather ingestion.
        ref = Path(base_path) / "reference"
        ref.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(VENUES_CSV, ref / "venues.csv")

        # Ingest calendar, results, and weather. Each returns log rows, which are collected in rows.
        meets, calendar_rows = _ingest_calendar(client, base_path, ingest_date, mode)
        rows += calendar_rows

        # Ingest results and weather for meets that have results, skipping meets already done according to the ingest log.
        rows += _ingest_results(
            client, base_path, ingest_date, meets, done_results, limit
        )

        # Ingest weather for meets that have results, skipping meets already done according to the ingest log.
        rows += _ingest_weather(
            client,
            base_path,
            ingest_date,
            meets,
            load_venues(),
            done_weather,
            limit,
        )
    finally:
        # finally runs even if something above raised, so rows already collected still get logged.
        if use_log:
            ingest_log.append(spark, log_table, rows)

    summary = Counter((row["source"], row["status"]) for row in rows)
    logger.info("Ingest %s (%s) finished: %s", ingest_date, mode, dict(summary))
    return summary


# Local check: run from the repo root with  python src/IngestToBronze/run_ingest.py
# Weekly mode, 2 meets per source, no Spark. About 7 requests. Writes to data/bronze.
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    summary = run_ingest("data/bronze", mode="weekly", limit=2)

    print("\nSummary (source, status) -> count:")
    for key, count in sorted(summary.items()):
        print(f"   {key}: {count}")
    print(
        "   expect: calendar 1 success, results 2 success, weather 2 success, nothing failed"
    )

    today = date.today().isoformat()
    print("\nFiles written this run:")
    for p in sorted(Path("data/bronze").rglob("*")):
        if p.is_file() and (
            f"ingest_date={today}" in p.as_posix() or "reference" in p.parts
        ):
            print("  ", p.as_posix())
