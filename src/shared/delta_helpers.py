"""Delta Lake helpers used in various parts of the project."""

from datetime import date

from delta.tables import DeltaTable
from pyspark.sql import Window
from pyspark.sql import functions as F


def find_new_paths(spark, log_table, source, silver_table) -> list[str]:
    """Return the Bronze paths in the ingest log that aren't in the Silver table yet."""

    # Get the bronze paths from the log table for this source that have a "success" row and a non-null bronze_path.
    result = spark.sql(
        f"SELECT DISTINCT bronze_path FROM {log_table} WHERE source = :source AND status = 'success' AND bronze_path IS NOT NULL",
        args={"source": source},
    )

    # Collect the results into a list of rows
    result_list = result.collect()

    # If the silver table doesn't exist yet, return all the bronze paths from the log.
    if not spark.catalog.tableExists(silver_table):
        return sorted([row.bronze_path for row in result_list])

    # Get the silver paths from the silver table
    silver_result = spark.sql(f"SELECT DISTINCT bronze_path FROM {silver_table}")
    silver_paths = {row.bronze_path for row in silver_result.collect()}

    # Get each bronze path that is not in silver paths
    new_paths = [
        row.bronze_path for row in result_list if row.bronze_path not in silver_paths
    ]

    # Sort and return the new paths list
    return sorted(new_paths)


def ingest_date_from_path(path) -> date:
    """Get the date out of the "ingest_date=YYYY-MM-DD" part of a path."""
    # Split the path into parts by "/"
    folder_path = path.split("/")

    # Loops through each part of the folder path to find the ingest_date
    for part in folder_path:
        if part.startswith("ingest_date="):
            ingest_date_str = part[len("ingest_date=") :]
            return date.fromisoformat(ingest_date_str)

    raise ValueError(f"no ingest_date in {path}")


def merge_or_create(spark, df, table, path, keys):
    """Write df to the table: create it the first time, MERGE after. Returns the row count."""
    # If the df that is being written is empty then we return
    if df.isEmpty():
        print("nothing new")
        return 0

    # Get a window of all the rows using the keys and ingestion date so that newest rows are first.
    window = Window.partitionBy(*keys).orderBy(F.col("ingest_date").desc())
    df = (
        df.withColumn("row_number", F.row_number().over(window))
        .filter(F.col("row_number") == 1)
        .drop("row_number")
    )

    # If the table does not exits yet, then we add the new table.
    if not spark.catalog.tableExists(table):
        df.write.format("delta").mode("overwrite").option("path", path).saveAsTable(
            table
        )
        return df.count()

    # Merge the new rows into the existing table. If a row with the same keys exists, update it; otherwise, insert it.
    DeltaTable.forName(spark, table).alias("t").merge(
        df.alias("s"),
        " AND ".join([f"t.{k} = s.{k}" for k in keys]),
    ).whenMatchedUpdateAll().whenNotMatchedInsertAll().execute()

    # Returns the number of rows this batch wrote.
    return df.count()
