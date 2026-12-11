"""Build the model-ready feature table from the cleaned listings.

Writes data/processed/features.parquet with id/meta columns, features and the
target `log_price = log1p(price)`.
"""

import json

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from pipeline import config

EARTH_RADIUS_KM = 6371.0
SUBWAY_STATIONS = config.ROOT / "data" / "reference" / "subway_stations.csv"

# Amenity flags: regexes matched case-insensitively against each amenity string.
# Lookbehinds avoid false hits such as "dishwasher", "hair dryer" or "pool table".
AMENITY_PATTERNS = {
    "has_air_conditioning": r"air conditioning",
    "has_washer": r"(?<!dish)washer",
    "has_dryer": r"(?<!hair )dryer",
    "has_workspace": r"dedicated workspace",
    "has_free_parking": r"free parking",
    "has_gym": r"\bgym\b",
    "has_pool": r"\bpool\b(?! table)",
    "has_hot_tub": r"hot tub",
    "has_elevator": r"\belevator\b",
    "has_doorman": r"\bdoorman\b",
    "has_self_checkin": r"self check-in",
}

# Feature groups used by train.py / export.py
CATEGORICAL = ["neighbourhood_group", "neighbourhood", "room_type", "property_type"]
NUMERIC = [
    "latitude", "longitude", "dist_times_square_km", "dist_nearest_subway_km",
    "accommodates", "bedrooms", "beds", "bathrooms", "is_shared_bath",
    "amenity_count", *AMENITY_PATTERNS,
    "host_is_superhost", "host_listings_count", "host_tenure_years",
    "number_of_reviews", "reviews_per_month", "review_scores_rating",
    "review_scores_location", "has_reviews",
    "minimum_nights", "is_30plus_min_nights",
]
FEATURES = CATEGORICAL + NUMERIC
TARGET = "log_price"
META = ["id", "name", "price"]

RARE_PROPERTY_SHARE = 0.01  # property types below 1% of listings -> "Other"

# Human-readable labels for charts and the web app
FEATURE_LABELS = {
    "neighbourhood_group": "Borough",
    "neighbourhood": "Neighbourhood",
    "room_type": "Room type",
    "property_type": "Property type",
    "latitude": "Latitude",
    "longitude": "Longitude",
    "dist_times_square_km": "Distance to Times Square",
    "dist_nearest_subway_km": "Distance to nearest subway",
    "accommodates": "Guests accommodated",
    "bedrooms": "Bedrooms",
    "beds": "Beds",
    "bathrooms": "Bathrooms",
    "is_shared_bath": "Shared bathroom",
    "amenity_count": "Number of amenities",
    "has_air_conditioning": "Air conditioning",
    "has_washer": "Washer",
    "has_dryer": "Dryer",
    "has_workspace": "Dedicated workspace",
    "has_free_parking": "Free parking",
    "has_gym": "Gym",
    "has_pool": "Pool",
    "has_hot_tub": "Hot tub",
    "has_elevator": "Elevator",
    "has_doorman": "Doorman",
    "has_self_checkin": "Self check-in",
    "host_is_superhost": "Superhost",
    "host_listings_count": "Host's listing count",
    "host_tenure_years": "Host tenure (years)",
    "number_of_reviews": "Number of reviews",
    "reviews_per_month": "Reviews per month",
    "review_scores_rating": "Review rating",
    "review_scores_location": "Location rating",
    "has_reviews": "Has reviews",
    "minimum_nights": "Minimum nights",
    "is_30plus_min_nights": "30+ night minimum stay",
}


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def nearest_subway_km(lat, lon):
    """Distance to the nearest MTA subway stop (NY Open Data station list)."""
    st = pd.read_csv(SUBWAY_STATIONS)
    tree = BallTree(np.radians(st[["lat", "lon"]].to_numpy()), metric="haversine")
    dist, _ = tree.query(np.radians(np.column_stack([lat, lon])), k=1)
    return dist[:, 0] * EARTH_RADIUS_KM


def amenity_features(amenities: pd.Series) -> pd.DataFrame:
    lists = amenities.map(lambda s: [a.lower() for a in json.loads(s)] if isinstance(s, str) else [])
    joined = lists.map(lambda xs: "\n".join(xs))
    out = pd.DataFrame({"amenity_count": lists.map(len)}, index=amenities.index)
    for col, pat in AMENITY_PATTERNS.items():
        out[col] = joined.str.contains(pat, regex=True).astype(int)
    return out


def main():
    df = pd.read_parquet(config.CLEAN_LISTINGS)

    # Location
    df["dist_times_square_km"] = haversine_km(df.latitude, df.longitude, *config.TIMES_SQUARE)
    df["dist_nearest_subway_km"] = nearest_subway_km(df.latitude, df.longitude)

    # Property: collapse rare property types
    share = df["property_type"].value_counts(normalize=True)
    rare = share[share < RARE_PROPERTY_SHARE].index
    df["property_type"] = df["property_type"].where(~df["property_type"].isin(rare), "Other")

    # Amenities
    df = df.join(amenity_features(df["amenities"]))

    # Host ('host_since' is empty in this snapshot; Inside Airbnb now ships tenure directly)
    df["host_is_superhost"] = (df["host_is_superhost"] == "t").astype(int)
    df["host_tenure_years"] = df["hosts_time_as_host_years"]

    # Reviews (NaN scores are kept on purpose: LightGBM handles missing values)
    df["has_reviews"] = (df["number_of_reviews"] > 0).astype(int)

    # Policy: NYC Local Law 18 (2023) effectively bans most stays under 30 nights
    df["is_30plus_min_nights"] = (df["minimum_nights"] >= 30).astype(int)

    df[TARGET] = np.log1p(df["price"])

    for c in CATEGORICAL:
        df[c] = df[c].astype("category")
    out = df[META + FEATURES + [TARGET]]

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out.to_parquet(config.FEATURES, index=False)

    print(f"Feature table: {out.shape[0]:,} rows x {len(FEATURES)} features")
    print(f"  property types kept: {df.property_type.nunique()} (rare -> 'Other': {len(rare)})")
    print(f"  median distance to Times Square {df.dist_times_square_km.median():.1f} km, "
          f"to nearest subway {df.dist_nearest_subway_km.median():.2f} km")
    print(f"  share with 30+ min nights: {df.is_30plus_min_nights.mean():.0%}, "
          f"with reviews: {df.has_reviews.mean():.0%}")
    rates = df[list(AMENITY_PATTERNS)].mean().sort_values(ascending=False)
    print("  amenity prevalence: " + ", ".join(f"{k[4:]} {v:.0%}" for k, v in rates.items()))
    print(f"  saved {config.FEATURES.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
