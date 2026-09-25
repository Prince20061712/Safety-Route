"""Generate synthetic yet geographically realistic Mumbai/MMR accident dataset.

Used for local development, testing, and validation of the SafeRoute
Mumbai pipeline when production police/transport records are pending ingestion.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# Key corridors and accident blackspots across Mumbai / MMR
MUMBAI_CORRIDORS = [
    # Western Express Highway (WEH)
    {"name": "Western Express Highway - Bandra", "lat": 19.0596, "lng": 72.8446, "weight": 0.12},
    {"name": "Western Express Highway - Andheri", "lat": 19.1197, "lng": 72.8530, "weight": 0.14},
    {"name": "Western Express Highway - Goregaon", "lat": 19.1663, "lng": 72.8576, "weight": 0.10},
    {"name": "Western Express Highway - Borivali", "lat": 19.2288, "lng": 72.8601, "weight": 0.08},
    # Eastern Express Highway (EEH)
    {"name": "Eastern Express Highway - Chembur", "lat": 19.0522, "lng": 72.8995, "weight": 0.10},
    {"name": "Eastern Express Highway - Ghatkopar", "lat": 19.0864, "lng": 72.9181, "weight": 0.09},
    {"name": "Eastern Express Highway - Vikhroli", "lat": 19.1118, "lng": 72.9324, "weight": 0.07},
    # LBS Marg
    {"name": "LBS Marg - Kurla", "lat": 19.0726, "lng": 72.8845, "weight": 0.08},
    {"name": "LBS Marg - Bhandup", "lat": 19.1458, "lng": 72.9348, "weight": 0.05},
    # SV Road
    {"name": "SV Road - Santacruz", "lat": 19.0831, "lng": 72.8402, "weight": 0.06},
    {"name": "SV Road - Malad", "lat": 19.1860, "lng": 72.8485, "weight": 0.05},
    # South Mumbai Corridors
    {"name": "Dr. Annie Besant Road - Worli", "lat": 19.0166, "lng": 72.8182, "weight": 0.04},
    {"name": "Dadar TT Circle", "lat": 19.0178, "lng": 72.8478, "weight": 0.05},
    # Sion-Panvel Highway
    {"name": "Sion-Panvel Highway - Mankhurd", "lat": 19.0435, "lng": 72.9317, "weight": 0.06},
    # Thane / Navi Mumbai
    {"name": "Ghodbunder Road - Thane", "lat": 19.2458, "lng": 72.9734, "weight": 0.05},
    {"name": "Palm Beach Road - Vashi", "lat": 19.0712, "lng": 72.9982, "weight": 0.04},
]

SEVERITY_LEVELS = [
    ("minor", 0.50),
    ("injury", 0.30),
    ("grievous_injury", 0.15),
    ("fatal", 0.05),
]

LIGHTING_CONDITIONS = ["daylight", "street_light_on", "darkness", "dusk_dawn"]
COLLISION_TYPES = [
    "rear_end",
    "pedestrian_hit",
    "two_wheeler_skid",
    "side_swipe",
    "head_on",
    "fixed_object",
]


def generate_synthetic_accidents(num_records: int = 1500, random_seed: int = 42) -> pd.DataFrame:
    """Generate realistic accident records clustered around major MMR accident blackspots."""
    random.seed(random_seed)
    np.random.seed(random_seed)

    records = []
    start_date = datetime(2022, 1, 1)
    end_date = datetime(2024, 6, 30)
    total_days = (end_date - start_date).days

    corridor_weights = [c["weight"] for c in MUMBAI_CORRIDORS]
    corridor_indices = list(range(len(MUMBAI_CORRIDORS)))

    sev_labels, sev_weights = zip(*SEVERITY_LEVELS)

    for i in range(1, num_records + 1):
        # Pick corridor hotspot
        corridor_idx = random.choices(corridor_indices, weights=corridor_weights, k=1)[0]
        corridor = MUMBAI_CORRIDORS[corridor_idx]

        # Add Gaussian noise around hotspot (~150m to 500m spread)
        lat = corridor["lat"] + np.random.normal(0, 0.0035)
        lng = corridor["lng"] + np.random.normal(0, 0.0035)

        # Date & time
        day_offset = random.randint(0, total_days)
        acc_date = start_date + timedelta(days=day_offset)

        # Time clustering around rush hours (8-11 AM, 6-10 PM, plus late night 11 PM-2 AM)
        hour_weights = [
            1, 2, 2, 1, 1, 1, 2, 4, 8, 9, 8, 5,  # 00:00 - 11:00
            5, 5, 4, 4, 5, 7, 9, 10, 9, 7, 5, 3  # 12:00 - 23:00
        ]
        hour = random.choices(list(range(24)), weights=hour_weights, k=1)[0]
        minute = random.randint(0, 59)
        second = random.randint(0, 59)
        time_str = f"{hour:02d}:{minute:02d}:{second:02d}"

        # Severity
        severity = random.choices(sev_labels, weights=sev_weights, k=1)[0]

        # Monsoon effect: July/August/September has slightly higher frequency & wet conditions
        is_monsoon = acc_date.month in [6, 7, 8, 9]
        weather = "rain" if is_monsoon and random.random() < 0.45 else "clear"

        lighting = (
            "daylight" if 6 <= hour <= 18
            else ("darkness" if random.random() < 0.25 else "street_light_on")
        )

        records.append({
            "accident_id": f"MUM-{acc_date.year}-{i:05d}",
            "latitude": round(lat, 6),
            "longitude": round(lng, 6),
            "date": acc_date.strftime("%Y-%m-%d"),
            "time": time_str,
            "severity": severity,
            "road_name": corridor["name"].split(" - ")[0],
            "landmark": corridor["name"],
            "collision_type": random.choice(COLLISION_TYPES),
            "weather": weather,
            "lighting": lighting,
        })

    return pd.DataFrame(records)


def main() -> None:
    output_dir = Path("data/india/mumbai/raw")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "sample_accidents_mumbai.csv"

    print(f"Generating synthetic Mumbai accident dataset...")
    df = generate_synthetic_accidents(num_records=1500)
    df.to_csv(output_file, index=False)
    print(f"Saved {len(df)} records to {output_file}")


if __name__ == "__main__":
    main()
