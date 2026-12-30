"""Extract the public v7 reported-crash layer. Run from the repo root with openpyxl."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

EXPECTED = "02ece51f1c04ea44fe3ccbafac150e4c937be79b1d5c1216dc68ab32c66a4228"
DOI = "10.17632/bc5sv6wnd9.7"


def prepare(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("Expected unmodified News Crashes.xlsx from version 7")
    book = load_workbook(source, read_only=True, data_only=True)
    rows = book["Sheet1"].values
    headers = [str(x).strip() for x in next(rows)]
    records = []
    total = city = outside = 0
    cells = set()
    for values in rows:
        if not any(values):
            continue
        total += 1
        row = dict(zip(headers, values))
        is_city = row["Million Plus City"] == "Mumbai"
        city += is_city
        try:
            lat, lon = map(float, row["LatLong"].split(","))
        except (AttributeError, ValueError):
            continue
        if not (18.89 <= lat <= 19.275 and 72.75 <= lon <= 73.05):
            outside += is_city
            continue
        if not isinstance(row["Crash Date"], datetime) or not row["Killed"] >= 1:
            raise ValueError("Review crash date or severity")
        cells.add((lat, lon))
        records.append({
            "id": int(row["S. No."]), "date": row["Crash Date"].date().isoformat(),
            "latitude": lat, "longitude": lon, "severity": "fatal",
            "location": str(row["Location"]).strip(),
            "city": row["Million Plus City"] if is_city else None,
            "collision_type": row["Crash Type"], "road_type": row["Road Type"],
        })
    book.close()
    if len(records) != len({r["id"] for r in records}):
        raise ValueError("Duplicate ID")
    print(f"Nonblank {total}, Mumbai label {city}, outside {outside}, "
          f"in bounds {len(records)}, distinct coordinates {len(cells)}")
    return {"doi": DOI, "license": "CC BY 4.0", "authors": "Ashutosh Ashutosh and Sai Chand",
            "source": "Media Reported Road Traffic Crash Data, v7 (2025)",
            "changes": "Filtered to project bounding box, selected and normalized fields.",
            "reports": sorted(records, key=lambda r: r["date"])}


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/external/News Crashes.xlsx")
    Path("api/media_reports.json").write_text(json.dumps(prepare(path), indent=2) + "\n")
