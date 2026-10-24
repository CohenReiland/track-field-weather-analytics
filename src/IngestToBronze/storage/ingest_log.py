"""Ingest log: a Delta table that records every item each run fetched, skipped, or failed.

A run reads which items already succeeded and only fetches the rest, so running twice
does nothing new. The log is append-only: old rows are never changed.

This module needs Spark, so it only runs in Databricks. It has no pyspark imports,
so the rest of the pipeline can still import it locally.
"""

from datetime import datetime, timezone

# Column order and types of the log table. Rows are passed to Spark in this order.
LOG_COLUMNS = ["source", "item_key", "status", "bronze_path", "message", "ingested_at"]
LOG_SCHEMA = (
    "source STRING, item_key STRING, status STRING, "
    "bronze_path STRING, message STRING, ingested_at TIMESTAMP"
)


def make_row(
    source: str,
    item_key: str,
    status: str,
    bronze_path: str | None = None,
    message: str | None = None,
) -> dict:
    """Build one log row. ingested_at is set to the current UTC time.

    source:      "wa_calendar", "wa_results", or "openmeteo"
    item_key:    what was fetched
    status:      "success", "failed", or "skipped"
    bronze_path: where the file landed
    message:     error text for failures
    """
    return {
        "source": source,
        "item_key": item_key,
        "status": status,
        "bronze_path": bronze_path,
        "message": message,
        "ingested_at": datetime.now(timezone.utc),
    }


def create_log_table(spark, table: str, location: str) -> None:
    """Create the log table as an external Delta table at location, if it doesn't exist yet.

    Safe to call at the start of every run.
    """
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {table} ({LOG_SCHEMA}) USING DELTA LOCATION '{location}'"
    )


def successful_keys(spark, table: str, source: str) -> set[str]:
    """Return the item_keys of one source that already have a "success" row."""
    result = spark.sql(
        f"SELECT DISTINCT item_key FROM {table} WHERE source = :source AND status = 'success'",
        args={"source": source},
    )

    return {row.item_key for row in result.collect()}


def append(spark, table: str, rows: list[dict]) -> None:
    """Append log rows to the table. Does nothing if rows is empty."""
    # Return early if there are no rows
    if not rows:
        return
    # Turn each dict into a tuple in LOG_COLUMNS order
    tuples = [tuple(row[col] for col in LOG_COLUMNS) for row in rows]

    # Append the rows to the Delta table. Spark will convert the tuples to a DataFrame with LOG_SCHEMA.
    (
        spark.createDataFrame(tuples, schema=LOG_SCHEMA)
        .write.format("delta")
        .mode("append")
        .saveAsTable(table)
    )


# Local check: run from the repo root with  python src/IngestToBronze/storage/ingest_log.py
# Only make_row runs locally. The Spark functions are checked in Databricks.
if __name__ == "__main__":
    ok = make_row(
        "wa_results",
        "7214029/day=1",
        "success",
        bronze_path="data/bronze/.../day=1.html.gz",
    )
    bad = make_row(
        "openmeteo", "7214029", "failed", message="HTTP 503 from archive-api"
    )

    print("1. Success row:", ok)
    print("2. Failed row: ", bad)
    print("3. Keys match LOG_COLUMNS:", list(ok) == LOG_COLUMNS)
    print(
        "4. ingested_at is timezone-aware UTC:",
        ok["ingested_at"].tzinfo == timezone.utc,
    )
