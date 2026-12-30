# Mumbai historical reports layer

## Source and use

Ashutosh Ashutosh and Sai Chand (2025), [Media Reported Road Traffic Crash Data, version 7](https://doi.org/10.17632/bc5sv6wnd9.7), Mendeley Data, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The authors describe extracting Times of India coverage using crash-related keywords. This is a media sample, with coverage shaped by editorial decisions and extraction quality. The map provides historical context only.

The input is the processed News Crashes.xlsx workbook. Use the Data Dictionary.xlsx field descriptions. No monthly files or raw articles are appended. The source files remain unmodified under data/external and are excluded from Git and the Docker image. The map uses only api/media_reports.json, attributed and transformed by scripts/prepare_media_reports.py.

## Checks and transformations

- The source worksheet has 2,898 nonblank data rows plus 1,000 blank rows. An exact Million Plus City match gives 59 Mumbai labels. Nine lie outside the configured rectangle. One is Mumbai Naka near latitude 19.99.
- Independently parse LatLong as latitude then longitude. Apply the inclusive project rectangle 18.89–19.275° N, 72.75–73.05° E. This rectangle differs from a municipal jurisdiction. A coordinate match does not establish city membership.
- 53 rows qualify, with 50 labeled Mumbai and three marked Nil. Store Nil as null. There are 53 distinct source IDs and coordinate pairs. Repeated news coverage or coordinate inaccuracies may still exist.
- Dates range from 1 January 2022 through 27 December 2023. There are 28 reports in 2022 and 25 in 2023. All selected rows have dates, coordinates and a positive Killed field. Convert crash dates to ISO dates. Trim Location and retain the source crash and road categories. Exclude victim details. No time, road segment, exposure or risk value is imputed.
- 48 distinct H3 resolution 8 cells contain the 53 reports. Empty cells have no observed reports in this sample. Exposure, traffic volume, direction of travel, and complete capture of crashes are unavailable.

## Independent context

Mumbai Traffic Police recorded 351 fatal crashes and 365 deaths in [2022, pp. 10 and 14](https://cdnbbsr.s3waas.gov.in/s3d827f12e35eae370ba9c65b7f6026695/uploads/2025/02/20250221790585547.pdf) and 351 fatal crashes and 374 deaths in [2023, pp. 10–11](https://cdnbbsr.s3waas.gov.in/s3d827f12e35eae370ba9c65b7f6026695/uploads/2025/02/202502212128182597.pdf). Comparing those totals to the media sample illustrates its limited scope. Different boundaries and lack of incident matching preclude a reporting-rate calculation. No police counts were converted into coordinates.

## Reproduce

Download version 7 from the DOI above, then place News Crashes.xlsx in data/external/. The script checks the publisher's SHA-256 before reading it. With the project environment installed:

```sh
uv pip install --python .venv/bin/python openpyxl==3.1.5
.venv/bin/python scripts/prepare_media_reports.py
npm run test:demo
```

## Modeling decision

No risk model was fitted. Keep the separate 1,500 synthetic records out of this layer. The older metrics do not evaluate these real reports. Before modeling, obtain authorized geocoded police records with consistent boundaries and reporting periods, verify locations and duplicates, and obtain exposure by segment. Compare against simple baselines on spatial and temporal holdouts, report uncertainty and calibration, and retain unknown results outside validated coverage.
