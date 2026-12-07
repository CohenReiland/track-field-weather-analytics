# Weather Conditions and Performance in Professional Track and Field

<!-- <Note - Replace all instructions within "<>" with your content. Also delete the "<>"> -->

## Project Overview

### Business Goal

<!-- <This section is the first thing that someone coming to the repo will read, so make a compelling reason why they should be interested in this project. This will likely align with why you are interested in the project. Some questions to think about and answer include:  What is the overall goal of the analysis?  Why are you undertaking it?  What specific questions do you plan to answer with the analysis?> -->

Professional track and field is a sport where results only show as a number. They never take into account the full conditions that the athletes have to perform in. The goal for this project is to measure the impact of weather on professional athletes in track and field. I will be pulling professional results from the Diamond League and World Athletics, and adding the actual weather conditions at that stadium around that time. I will then build a dataset where each resulting time or mark contains the weather and conditions that it was set in.

I enjoy running and know firsthand how much weather can impact a run. So I will primarily focus on distance events, but will also look at some of the other events and how much they are impacted by weather. The main factors that I will be considering include temperature, humidity, and wind.

Questions I want to answer:

1. How much does variation in temperature affect distance times (1500m, 3000m, 5000m, 10000m), and is there a range where times or records are consistently set?
2. Are colder conditions better for distance events, and what temperature starts to negatively impact performance?
3. Are warmer to normal conditions better for sprints, or are colder conditions better for sprints?
4. How much does very high or very low humidity impact performance, and is there a range where times or records are consistently set?
5. Which venues produce the fastest times, and how much does weather contribute to that?
6. Can the weather conditions at a meet help predict whether a world or area record is likely to happen there?

### Analysis Approach

<!-- <What analysis approach will be used to meet your goal / answer your questions? At a base level, it will fall into the lifecycle categories of Analytics, ML, and Reverse ETL. This section should identify the category and provide more details. For example, for an analytics project you could describe an example plot(s) that you think will be useful. For an ML project, you could identify the target variable and features.> -->

This is an Analytics project with possibly a small Machine Learning component if time permits. For the analytics piece, I plan to parse the results into numeric values and then normalize them. The normalization will be my own standardized score for each event and gender, using the median and spread of the scraped marks. Normalizing the results allows for all event scores to be contained in the same table. Then I will use the normalized scores to plot against temperature, humidity, and wind. I will also look at the venues and see if there are any trends in the conditions that produce the best results.

### Data Sources

<!-- <You need at least two data sources. Ideally, all data sources can be accessed via an API or other automated means so that the ingestion can be fully automated. At least one data source should be ‘dynamic’ where it is regularly refreshed with new data that needs to be ingested periodically.> -->

#### World Athletics & Diamond League Results

<!-- <Document your first data source. Include an overview of the data source, the specific location (URL), expected access to the data, how it will be used for your analysis, etc. Some technical content like number of columns and rows, data types, overall size of the data, refresh frequency, etc is appropriate also.> -->

World Athletics is the overseeing organization for professional track and field, and it publishes official results for every sanctioned meet. This project only uses the Diamond League meets from those results. Each result has the athlete, nationality, event, mark, place, round, competition, venue, and date, and outdoor sprints, hurdles, and horizontal jumps also carry an official wind reading.

World Athletics Link: "https://worldathletics.org"
Diamond League Link: "https://www.diamondleague.com"

There is no official API for the results, but the results are published on the World Athletics website. Each page stores its data as embedded JSON, so the scraper saves the page and the JSON is parsed later. The outdoor season runs May through September with meets roughly weekly, so I will have to ingest data weekly during the season. A single meet produces a few hundred results across 10 to 15 fields, so a full season will end up being under a gigabyte once parsed.

The backfill found 262 Diamond League meets, and 232 of them have results from 2010 to 2026. Those meets have 53,565 results across 84 events.

#### Open-Meteo Historical Weather API

<!-- <Document your second data source. Follow the guidance for data source 1.> -->

Open-Meteo provides free weather data which can be useful for many projects. The data source can go back as far as 1940, and covers nearly any latitude and longitude. I am able to request data in hourly segments, which is useful since I can average the weather over the hours each venue usually holds its meet instead of using the daily average. This can be important since some events may be held during different times of the day when the temperature and other variables differ significantly.

Open-Meteo Archive API Link: "https://archive-api.open-meteo.com/v1/archive"
Open-Meteo Documentation Link: "https://open-meteo.com/en/docs/historical-weather-api"

Open-Meteo has an API that follows the REST design pattern and returns data in JSON format. The API's free tier allows for more than enough requests for this project, especially since I will only need to call it once per meet. The main data that I plan to use is temperature, humidity, dew point, apparent temperature, precipitation, surface pressure, wind speed, and wind direction.

The API needs a latitude and longitude for each meet, and the results do not have them. So I made a lookup table by hand, `src/IngestToBronze/common/venues.csv`. It has a row for each of the 29 venues with the coordinates, elevation, time zone, and the hours the meet usually runs.

<!-- #### Additional Sources If Added -->

<!-- <Document your additional data source(s) as needed. Follow the guidance for data source 1.> -->

## Design - Data engineering lifecycle details

This project aligns with the data engineering lifecycle. The lifecycle is the foundation of the book, <u>Fundamentals of Data Engineering</u>, by Joe Reis and Matt Housley. A screenshot of the lifecycle from the book is shown below.

![Data Engineering Lifecycle](SupplementaryInfo/DataEngineeringLifecycle.png)

This design section describes how this project implements the data engineering lifecycle.

### Architecture and technology choices

<!-- <The default expectation is that you will use a lakehouse architectural approach for this project. In most cases, the medallion architecture pattern will further clarify the data states and how the data is processed. If your approach aligns with these expectations, simply stating that here will provide enough context for most readers (along with the details below). If you are considering a different approach, then more elaboration is required (along with discussion with your instructor) > -->

This project will follow the lakehouse architecture using the medallion pattern. All storage will be in Azure Data Lake Storage, and all processing will be done in Azure Databricks using Python and PySpark. The ingestion logic will be written as a small python module in the repo instead of in the notebook cells. The Databricks notebooks will import that module and run it. This keeps the notebooks short, lets me test the scraper locally, and makes it easier to add unit tests later.

The notebooks run on serverless compute. Unity Catalog connects Databricks to the storage account, with one external location for each container.

### Data storage

<!-- <What is your data storage organization? What file format(s) are you using? What are the important considerations for storage in your solution?> -->

The storage account has three containers, one for each layer of the medallion architecture. Splitting the layers into separate containers keeps each stage clearly separated.

```
bronze/
    raw/
        worldathletics/calendar_raw/ingest_date=(Date)/offset=(N).html.gz
        worldathletics/results_raw/ingest_date=(Date)/competition_id=(ID)/day=(N).html.gz
        openmeteo/hourly_raw/ingest_date=(Date)/competition_id=(ID)/weather.json
        reference/venues.csv
    _ingest_log/
silver/
    competitions/
    results/
    venues/
    weather_hourly/
gold/
    event_baselines/
    performance_weather/
```

The Bronze container holds the data exactly as it was scraped. For World Athletics it is stored as the raw HTML for each result page. It will be compressed with gzip and will also contain a small JSON file with the URL, fetch time, and HTTP status. For Open-Meteo, it will be the JSON response saved as is, with one file per meet. Bronze will also hold a copy of `venues.csv` and the ingest log. It is split using the date the data was ingested, so a run on a later day will land in a different folder instead of overwriting anything.

The raw files are under `bronze/raw/`, which is a Unity Catalog volume. The ingest log is a Delta table next to it at `bronze/_ingest_log/`. Unity Catalog does not let a volume and a table share a folder, so they are kept separate.

The Silver and Gold containers will store data in Delta Lake format. It makes it easy to enforce schema, have ACID writes, and time travel, so I can trace back to earlier versions if the transformation script breaks.

### Ingestion

<!-- <Design documentation for ingestion goes here. Where does the data come from? How is it ingested? Where is it stored (be specific)?> -->

The code runs as a notebook in `src/IngestToBronze` that imports the Python ingestion code. I can also run the code locally, but that is only for testing. Neither source needs an API key.

The notebook has two settings. The mode is `weekly` for the current season or `backfill` for every season, and the limit caps how many meets a run fetches. All requests go through one client that waits about one second between requests. It also retries with a backoff when the site returns a 429 or 5xx error.

Each run is tracked in an ingest log at `bronze/_ingest_log/`. It records the source, the item fetched, the status, the Bronze path, and the time. The job skips anything that already has a successful row, so it can run multiple times without duplicating data or adding extra load on the site. If one meet fails, it is logged as failed and the run moves on. The next run will try that meet again.

**World Athletics (Diamond League)**

There is no official API, so results will be gathered using web scraping with the Python `requests`. Each page stores its data as embedded JSON in a tag, so the scraper only needs to save the HTML. Two pages are used:

1. Calendar: `https://worldathletics.org/competition/calendar-results?competitionGroupId=627` lists every Diamond League meet. The backfill will page through it, and weekly runs filter it with start and end dates.
2. Results: `https://worldathletics.org/competition/calendar-results/results/(competitionId)?day=(N)` is requested for each day of every meet that is not in the ingest log.

No transformation is done before saving other than gzip. Calendar pages go to `bronze/raw/worldathletics/calendar_raw/` and results pages go to `bronze/raw/worldathletics/results_raw/` along with their metadata file. Parsing the JSON into rows happens in the Bronze to Silver step.

The backfill is a one time run of the same code over every Diamond League meet since 2010. It ran once over all 232 meets with results, with no errors.

**Open-Meteo Weather Data**

Open-Meteo is accessed through its REST API, with one call per meet to `https://archive-api.open-meteo.com/v1/archive`. Each call passes the venue's latitude and longitude, the meet's start and end date, the hourly variables, and the venue's time zone.

The dates come from the calendar, and the venue details come from `src/IngestToBronze/common/venues.csv`. It has a row for each of the 29 venues with coordinates, elevation, time zone, and a typical session window. Each run copies it to `bronze/raw/reference/venues.csv`. If a venue is missing from the file, the run should log a warning and skip that meet's weather until it is added.

No transformation is done before saving. Each response is written as is to `bronze/raw/openmeteo/hourly_raw/`, and averaging over the session window happens later in Silver to Gold.

### Transformation - Bronze to Silver

<!-- <Design documentation for transformation goes here. What steps are required to transform the data from its original form? Where is it stored (be specific)? Note - a transformation to an efficient data storage format such as delta lake is expected.> -->

The bronze to silver transformation is four notebooks in `src/BronzeToSilver`, one for each Silver table. The parsing for each table is in its notebook. The code that every notebook needs is in `src/shared/`. Each table is an external Delta table in the `fall2026_abd.trackfield` schema, stored in the `silver` container:

```
silver/
    competitions/       # silver_competitions: one row per meet, from the calendar pages
    results/            # silver_results: one row per athlete per race
    venues/             # silver_venues: copy of venues.csv from bronze
    weather_hourly/     # silver_weather_hourly: one row per hour of each meet, in local time
```

The competition is in bronze as embedded JSON, which will get pulled out and put into rows. The event marks in `bronze` are text, so times will be converted into seconds and distances into meters. Also statuses related to the results like DNF, DNS, DQ, and NM will be put into another column. Lastly, each result will get date stamped so that multi date meets will get their compete date for weather matching.

Tables will be written / inserted into using merge so that multiple runs of the notebook does not create duplicates.

### Serving - Silver to Gold

<!-- <Design documentation for serving goes here. What steps are required to transform the initial transformation into a format optimal for your analysis approach? Where is it stored (be specific)? > -->

The silver to gold step is one notebook, `src/SilverToGold/gold_performance_weather`. It builds two Delta tables, stored in the `gold` container:

```
gold/
    event_baselines/        # one row per event and gender, with the median and MAD used for scoring
    performance_weather/    # one row per scored result, with the meet, venue, score, and weather
```

Since there are only two sources, the analysis uses one wide table instead of a star schema. Each row has the meet, venue, result, score, and the weather during the session.

**Filtering.** A result is kept when it is in a Diamond Discipline event, is not a relay, has a valid mark, is a time or a distance, is not hand timed, and is not the One Hour run. Each event also gets an `event_family` (sprint, hurdles, middle, distance, jumps, throws) so results can be grouped when they are charted.

**Scoring.** Each mark gets a standardized score within its event and gender, using the median and the median absolute deviation (MAD) of every kept mark across all seasons:

- Track events: `(median - mark) / (1.4826 × MAD)`
- Field events: `(mark - median) / (1.4826 × MAD)`

A higher score is always better. A score of 0 is a typical Diamond League mark for that event, and +1 is about one standard deviation better.

**Checks.** The last cell of the notebook checks that the keys in both tables are unique, that no score or weather value is null, and that every weather window has 3 hours. If a check fails, the notebook fails.

The Gold table is connected to Power BI to visualize the results and answer the questions in the business goals.

### Serving - Power BI

The report is a Power BI Desktop file, `trackfield_weather_report.pbix`. Power BI reads the `gold/performance_weather` data straight from the storage account.

The report has five pages:

1. Overview: General summary of the data, the results, and the number of results.
2. Temperature: Display the average score by temperature for distance, middle, and sprint events.
3. Humidity: Display the impacts of humidity on performance.
4. Venues: Show the average score for each venue.
5. Records: Show the average values for records to help identify which conditions lead to the best performances.

## Results

The report covers 33,027 scored results from 224 meets at 28 venues over 16 seasons.

1. Temperature has very little effect on distance times. The average score stays relatively flat, and most records were set near our average temperature.
2. Colder conditions are not clearly better for distance events, and there is no temperature where performance starts to drop. My idea was not strongly supported.
3. Sprints performed a little better in warmer conditions. The average score is about 0.2 to 0.3 higher than average.
4. Humidity has very little effect between 30 and 80 %. Most records were set between near the average.
5. The some of the fastest venues include Chorzów, Eugene, and Monaco.
6. On average record meets were warmer, drier, and had more tailwind than the average result. However, there are only 53 records, so the weather is a weak signal and not enough to predict a record.

Overall, the weather has a smaller effect than I expected, and the venue matters more than its weather.

## Undercurrents

<!-- <The data engineering lifecylce identifies several undercurrents. Identify and document the undercurrents (at least two) that are most relevant to your project. Explain why these are the most relevant. Keep in mind that the people accessing the repo may not know about undercurrents, so provide some context.> -->

Since undercurrents apply to all stages of the lifecycle, I will focus on the two that are the most relevant to this project.

**Orchestration** - It is the running of each pipeline in the correct order and on time. For this project it matters since new results are published weekly during the season, and each layer of the project relies on the previous layer. A Databricks Job runs IngestToBronze, BronzeToSilver, and SilverToGold in order. The ingest task runs first, then the four Silver notebooks, and the Gold notebook runs after all four finish. It is scheduled every Monday at 8 AM, but the schedule is paused outside of the season. The job definition is saved in `job.yaml` so it can be rebuilt.

![Databricks Job Structure](SupplementaryInfo/serve/DatabricksJobStructure.png)

**Software Engineering** - This undercurrent is about applying good practices like version control, reusable code, and testing. This is especially relevant to my project since the track data does not have an API, so the data is relying on the scraper and parser to work correctly. All code is in GitHub. The ingestion logic is in Python modules that are imported into a notebook. The Silver parsing is in one notebook per table, and the code they share for finding new files and merging is in `src/shared/`. Saved test pages are used to test the parser without calling the website.

## Implementation

### Navigating the repo

```
src/
    IngestToBronze/     # Ingest notebook and the Python modules it imports
    BronzeToSilver/     # One notebook for each Silver table
    SilverToGold/       # Notebook that builds the baselines and the Gold table
    shared/             # Shared code for Silver and Gold notebooks
    Orchestration/      # Databricks Job definition
    Serving/            # Power BI report
tests/                  # Script to save test pages and the HTML used to test the parser
SupplementaryInfo/      # Extra information for the project
requirements.txt        # Python packages for running the code
```

### Reproduction steps

<!-- <The spirit of this effort is that someone else could start with this repo and reproduce your analysis.  Outline the steps required to do so in this section.  This should include a description of the repo layout to ease navigation.> -->

1. Create an Azure storage account with hierarchical namespace turned on, and add three containers for `bronze`, `silver`, and `gold`.
2. Create an Azure Databricks workspace. Add a storage credential and one external location for each container.
3. Add this code to the workspace. If the storage account has a different name, update the paths at the top of each notebook.
4. Run ingest notebook once with the mode set to `backfill` to pull every Diamond League meet.
5. Run the four `BronzeToSilver` notebooks, then `SilverToGold` notebooks. The first Gold run builds the baselines.
6. Create the Databricks Job from `job.yaml` for the weekly runs.
7. Open `trackfield_weather_report.pbix` in Power BI Desktop. Update the storage account URL in the query if needed, sign in with the storage account key, and click Refresh.
