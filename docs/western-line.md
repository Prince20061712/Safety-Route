# Western Line classroom examples

## Source and scope

The [India_GTFS Mumbai directory](https://github.com/reclaimchennai/India_GTFS/tree/main/maharashtra/mumbai)
contains suburban-rail.zip from [TracksideTransport](https://github.com/TracksideTransport/Mumbai-Suburban-Rail-GTFS).
The inspected feed is msr-20261128.6. Its metadata lists 28 November 2026 to 31 May 2027.
The source names Western Railway public timetable 79 effective 1 September 2026.
These dates describe a community snapshot. They do not establish today's service.
The railways have not verified or endorsed this compilation. No live status, departures,
arrivals, rail duration, total journey time, safety score or transfer advice is provided.

The feed covers multiple lines. Only two all-stop Western patterns between Dadar
and Borivali are extracted. The 14 stations include four example boarding and exit
points. The app shows one direct pattern in the requested direction. It does not
infer services between arbitrary places, search for connections or choose a fastest train.

## Derivation and checks

- Northbound trip WR_WESTERN_90011_DAILY uses shape WR_WESTERN_CCG_VR_74088526.
- Southbound trip WR_WESTERN_90004_DAILY uses shape WR_WESTERN_BVI_CCG_76d5b455.
- The extractor checks stop order and matches stop_times distances to actual
  shapes.txt vertices. Rail distances use the difference in shape distances in km.
  Geometry retains the source simplification. It is unsuitable for identifying platforms.
- api/station_walks.json contains eight saved [FOSSGIS OSRM](https://routing.openstreetmap.de/about.html)
  foot routes. Each direction was requested separately between the corresponding
  public preset and GTFS station coordinate. Estimates use only the returned walking
  durations, rounded to minutes. No OSRM response supplies any rail geometry.
- The walking network snaps endpoints to paths. Landmark offsets reach about 59 m
  at Juhu Beach. Borivali's mapped track point differs from its station coordinate
  by about 108 m. The UI leaves gaps between paths. Tests check for endpoint
  mismatches above 65 m at landmarks or 120 m between walking and train geometry.
  Those are regression tolerances, not proof of walkable connections.
- With the matching archive, run
  `python3 scripts/prepare_western.py path/to/suburban-rail.zip` from the project root
  then `npm run test:demo`. The extractor checks the original SHA-256. For a newer
  feed review licensing, patterns, station positions and walking links before updating.
  Rail examples require no online queries at runtime. The street basemap still needs tiles.

## Attribution and licensing

The derived databases [western.json](../api/western.json) and
[station_walks.json](../api/station_walks.json) are provided under
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Station names, codes and line order are drawn from Wikipedia contributors under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) via the
[upstream attribution and license notes](https://github.com/TracksideTransport/Mumbai-Suburban-Rail-GTFS/blob/main/DATA_LICENSE.md).
This project selected a subset, converted it to JSON and associated the stations
with four landmarks. Retain these credits and the applicable share-alike terms.
