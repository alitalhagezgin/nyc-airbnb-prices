"""Clean the raw Inside Airbnb listings.

Steps: parse price -> drop missing/zero price -> drop price outliers ->
keep listings inside NYC -> parse bathrooms. Writes data/interim/listings_clean.parquet.
"""

import re

import geopandas as gpd
import numpy as np
import pandas as pd

from pipeline import config

# Only the columns we need downstream (keeps memory and the parquet small).
KEEP_COLS = [
    "id", "name", "neighbourhood_cleansed", "neighbourhood_group_cleansed",
    "latitude", "longitude", "property_type", "room_type", "accommodates",
    "bathrooms_text", "bedrooms", "beds", "amenities", "price",
    "host_is_superhost", "host_listings_count", "hosts_time_as_host_years",
    "number_of_reviews", "reviews_per_month", "review_scores_rating",
    "review_scores_location", "minimum_nights",
]


def parse_price(s: pd.Series) -> pd.Series:
    """'$1,200.00' -> 1200.0"""
    return pd.to_numeric(s.astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")


def parse_bathrooms(text) -> float:
    """'1.5 shared baths' -> 1.5, 'Half-bath' -> 0.5, missing -> NaN."""
    if not isinstance(text, str):
        return np.nan
    t = text.lower()
    if "half-bath" in t:
        return 0.5
    m = re.search(r"\d+(\.\d+)?", t)
    return float(m.group()) if m else np.nan


def main():
    df = pd.read_csv(config.RAW_LISTINGS, usecols=KEEP_COLS, low_memory=False)
    steps = [("raw listings", len(df))]

    # 1. Price
    df["price"] = parse_price(df["price"])
    df = df[df["price"].notna() & (df["price"] > 0)]
    steps.append(("missing/zero price", len(df)))

    # 2. Outliers: $20 <= price <= 99th percentile
    upper = df["price"].quantile(config.MAX_PRICE_QUANTILE)
    print(f"Price cutoffs: min ${config.MIN_PRICE:.0f}, max ${upper:,.0f} "
          f"(p{config.MAX_PRICE_QUANTILE * 100:.0f})")
    df = df[df["price"].between(config.MIN_PRICE, upper)]
    steps.append(("price outside cutoffs", len(df)))

    # 3. Location: valid coordinates inside the NYC bounding box and a neighbourhood polygon
    b = config.NYC_BBOX
    df = df[df["longitude"].between(b["min_lon"], b["max_lon"])
            & df["latitude"].between(b["min_lat"], b["max_lat"])]
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude), crs=4326)
    nbhd = gpd.read_file(config.RAW_NEIGHBOURHOODS)[["geometry"]]
    inside = gpd.sjoin(pts, nbhd, how="inner", predicate="within").index.unique()
    df = df.loc[df.index.isin(inside)]
    steps.append(("outside NYC", len(df)))

    # 4. Bathrooms ('bathrooms' is empty in recent snapshots; parse the text field)
    df["bathrooms"] = df["bathrooms_text"].map(parse_bathrooms)
    df["is_shared_bath"] = df["bathrooms_text"].str.contains("shared", case=False, na=False).astype(int)

    df = df.rename(columns={
        "neighbourhood_cleansed": "neighbourhood",
        "neighbourhood_group_cleansed": "neighbourhood_group",
    }).drop(columns=["bathrooms_text"]).reset_index(drop=True)

    config.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(config.CLEAN_LISTINGS, index=False)

    print("\nCleaning summary")
    print(f"  {steps[0][0]:<24}{steps[0][1]:>8,}")
    for (_, prev), (reason, n) in zip(steps, steps[1:]):
        print(f"  - {reason:<22}{prev - n:>8,} removed")
    print(f"  {'clean listings':<24}{len(df):>8,}")
    print(f"  median price ${df.price.median():.0f}, saved {config.CLEAN_LISTINGS.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
