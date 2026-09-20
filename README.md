# Weather Conditions and Performance in Professional Track and Field

<!-- <Note - Replace all instructions within "<>" with your content. Also delete the "<>"> -->

## Project Overview

### Business Goal

<!-- <This section is the first thing that someone coming to the repo will read, so make a compelling reason why they should be interested in this project. This will likely align with why you are interested in the project. Some questions to think about and answer include:  What is the overall goal of the analysis?  Why are you undertaking it?  What specific questions do you plan to answer with the analysis?> -->

Professional track and field is a sport where results only show as a number. They never take into account the full conditions that the athletes have to perform in. The goal for this project is to measure the impact of weather on professional athletes in track and field. I will be pulling professional results from the Diamond League and World Athletics, and adding the actual weather conditions at that stadium around that time. I will then build a dataset where each resulting time or mark contains the weather and conditions that it was set in.

I enjoy running and know firsthand how much weather can impact a run. So I will primarily focus on distance events, but will also look at some of the other events and how much they are impacted by weather. The main factors that I will be considering include temperature, humidity, wind, and altitude.

Questions I want to answer:

1. How much does variation in temperature affect distance times (1500m, 3000m, 5000m, 10000m), and is there a range where times or records are consistently set?
2. Are colder conditions better for distance events, and what temperature starts to negatively impact performance?
3. Are warmer to normal conditions better for sprints, or are colder conditions better for sprints?
4. How much does very high or very low humidity impact performance, and is there a range where times or records are consistently set?
5. Which venues produce the fastest times, and how much does altitude contribute to that?
6. Can the predicted weather conditions at a meet help predict whether a world lead or a meet record is likely to happen there?

### Analysis Approach

<!-- <What analysis approach will be used to meet your goal / answer your quetions? At a base level, it will fall into the lifecycle categories of Analytics, ML, and Reverse ETL. This section should identify the category and provide more details. For example, for an analytics project you could describe an example plot(s) that you think will be useful. For an ML project, you could identify the target variable and features.> -->

This is an Analytics project with possibly a small Machine Learning component if time permits. For the analytics piece, I plan to parse the results into numeric values and then normalize them. The normalization will either done using the scoring tables from World Athletics or calculated as a percentage off the season best or world record. Normalizing the results allows for all event scores to be contained in the same table. Then I will use the normalized scores to plot against temperature, humidity, wind, and altitude. I will also look at the venues and see if there are any trends in the conditions that produce the best results.

### Data Sources

<!-- <You need at least two data sources. Ideally, all data sources can be accessed via an API or other automated means so that the ingestion can be fully automated. At least one data source should be ‘dynamic’ where it is regularly refreshed with new data that needs to be ingested periodically.> -->

#### World Athletics & Diamond League Results

<!-- <Document your first data source. Include an overview of the data source, the specific location (URL), expected access to the data, how it will be used for your analysis, etc. Some technical content like number of columns and rows, data types, overall size of the data, refresh frequency, etc is appropriate also.> -->

World Athletics is the overseeing organization for professional track and field, and it publishes official results for every sanctioned meet. The track and field Diamond League and World Championships are covered in those results. Each result has the athlete, nationality, event, mark, place, round, competition, venue, and date, and outdoor sprints, hurdles, and horizontal jumps also carry an official wind reading.

World Athletics Link: "https://worldathletics.org"
Diamond League Link: "https://www.diamondleague.com"

There is no official API for the results, but the results are published on the World Athletics and Diamond League websites. So to gather this data, I will have to create a web scraper that will parse the results pages and extract the relevant data. The outdoor season runs May through September with meets roughly weekly, so I will have to ingest data weekly during the season. A single meet produces a few hundred results across 10 to 15 fields, so a full season will end up being under a gigabyte once parsed.

#### Open-Meteo Historical Weather API

<!-- <Document your second data source. Follow the guidance for data source 1.> -->

Open-Meteo provides free weather data which can be useful for many projects. The data source can go back as far as 1940, and covers nearly any latitude and longitude. I am able to request data in hourly segments, which will be useful since I will be able to pull the specific time periods events were held instead of using the daily average. This can be important since some events may be held during different times of the day when the temperature and other variables differ significantly.

Open-Meteo Archive API Link: "https://archive-api.open-meteo.com/v1/archive"
Open-Meteo Documentation Link: "https://open-meteo.com/en/docs/historical-weather-api"

Open-Meteo has an API that follows the REST design pattern and returns data in JSON format. The API's free tier allows for more than enough requests for this project, especially since I will only need to call it once per meet and date. The main data that I plan to use is temperature, humidity, dew point, apparent temperature, precipitation, surface pressure, wind speed, and wind direction.

<!-- #### Additional Sources If Added -->

<!-- <Document your additional data source(s) as needed. Follow the guidance for data source 1.> -->

## Design - Data engineering lifecycle details

This project aligns with the data engineering lifecycle. The lifecycle is the foundation of the book, <u>Fundamentals of Data Engineering</u>, by Joe Ries and Matt Hously. A screenshot of the lifecycle from the book is shown below.

![Data Engineering Lifecycle](SupplementaryInfo/DataEngineeringLifecycle.png)

This design section describes how this project implements the data engineering lifecycle.

### Architecture and technology choices

<The default expectation is that you will use a lakehouse architectural approach for this project. In most cases, the medallion architecture pattern will further clarify the data states and how the data is processed. If your approach aligns with these expectations, simply stating that here will provide enough context for most readers (along with the details below). If you are considering a different approach, then more elaboration is required (along with discussion with your instructor) >

### Data storage

<What is your data storage organization? What file format(s) are you using? What are the important considerations for storage in your solution?>

### Ingestion

<Design documentation for ingestion goes here. Where does the data come from? How is it ingested? Where is it stored (be specific)?>

### Transformation - Bronze to Silver

<Design documentation for transformation goes here. What steps are required to transform the data from its original form? Where is it stored (be specific)? Note - a transformation to an efficient data storage format such as delta lake is expected.>

### Serving - Silver to Gold

<Design documentation for serving goes here. What steps are required to transform the initial transformation into a format optimal for your analysis approach? Where is it stored (be specific)? >

## Undercurrents

<The data engineering lifecylce identifies several undercurrents. Identify and document the undercurrents (at least two) that are most relevant to your project. Explain why these are the most relevant. Keep in mind that the people accessing the repo may not know about undercurrents, so provide some context.>

## Implementation

### Navigating the repo

### Reproduction steps

<The spirit of this effort is that someone else could start with this repo and reproduce your analysis.  Outline the steps required to do so in this section.  This should include a description of the repo layout to ease navigation.>
