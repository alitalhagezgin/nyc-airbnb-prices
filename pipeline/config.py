"""Central configuration: snapshot URLs, paths and cleaning thresholds."""

from pathlib import Path

# --- Inside Airbnb snapshot --------------------------------------------------
# Snapshot URLs are dated and change over time. Update SNAPSHOT_DATE to the
# latest date listed at https://insideairbnb.com/get-the-data/ (New York City).
SNAPSHOT_DATE = "2026-09-14"
_BASE = f"https://data.insideairbnb.com/united-states/ny/new-york-city/{SNAPSHOT_DATE}"
LISTINGS_URL = f"{_BASE}/data/listings.csv.gz"
NEIGHBOURHOODS_URL = f"{_BASE}/visualisations/neighbourhoods.geojson"

# --- Paths -------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
IMG_DIR = ROOT / "docs" / "img"
WEB_DATA_DIR = ROOT / "web" / "public" / "data"

RAW_LISTINGS = RAW_DIR / "listings.csv.gz"
RAW_NEIGHBOURHOODS = RAW_DIR / "neighbourhoods.geojson"
CLEAN_LISTINGS = INTERIM_DIR / "listings_clean.parquet"
FEATURES = PROCESSED_DIR / "features.parquet"
SHAP_VALUES = PROCESSED_DIR / "shap_values.parquet"
PREDICTIONS = PROCESSED_DIR / "predictions.parquet"
MODEL_METRICS = PROCESSED_DIR / "model_metrics.json"

# --- Cleaning ----------------------------------------------------------------
MIN_PRICE = 20.0          # USD per night
MAX_PRICE_QUANTILE = 0.99  # upper cutoff, computed on the data

# Rough NYC bounding box (lon/lat) used before the polygon check.
NYC_BBOX = {"min_lon": -74.27, "max_lon": -73.68, "min_lat": 40.49, "max_lat": 40.92}

# Reference points
TIMES_SQUARE = (40.7580, -73.9855)  # (lat, lon)

RANDOM_STATE = 42
