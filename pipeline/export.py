"""Export small, web-ready files to web/public/data/.

- listings.geojson        one point per listing with price, prediction and top 3 SHAP factors
- neighbourhoods.geojson  polygons + median price, listing count, median price per guest
- model_summary.json      metrics, global importance, borough medians, headline insights
"""

import json

import geopandas as gpd
import numpy as np
import pandas as pd

from pipeline import config
from pipeline.features import CATEGORICAL, FEATURE_LABELS, FEATURES

BINARY = {c for c in FEATURES if c.startswith(("has_", "is_"))} | {"host_is_superhost"}


def effect_pct(shap_value):
    """Log-space SHAP -> approximate % effect on price."""
    return (np.exp(shap_value) - 1) * 100


def value_display(feature, value):
    if feature in CATEGORICAL:
        return str(value)
    if pd.isna(value):
        return "No reviews" if feature.startswith(("review_scores", "reviews_per")) else "Unknown"
    if feature in BINARY:
        return "Yes" if value else "No"
    if feature.endswith("_km"):
        return f"{value:.1f} km"
    if feature in ("latitude", "longitude"):
        return f"{value:.4f}"
    if feature == "minimum_nights":
        return f"{int(value)} night" + ("s" if value != 1 else "")
    if feature == "host_tenure_years":
        return f"{int(value)} yr"
    if feature == "reviews_per_month":
        return f"{value:.1f} / month"
    if feature.startswith("review_scores"):
        return f"{value:.2f} / 5"
    return f"{value:g}"


def top_factors(feat_row, shap_row, k=3):
    idx = np.argsort(-np.abs(shap_row))[:k]
    return [{
        "feature_label": FEATURE_LABELS[FEATURES[i]],
        "value_display": value_display(FEATURES[i], feat_row[FEATURES[i]]),
        "effect_pct": round(float(effect_pct(shap_row[i])), 1),
    } for i in idx]


def clean_num(x, nd=None):
    if pd.isna(x):
        return None
    return round(float(x), nd) if nd is not None else int(x)


def export_listings(df, shap_vals):
    feats = df[FEATURES].to_dict("records")
    features = []
    for i, r in enumerate(df.itertuples(index=False)):
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(r.longitude, 5), round(r.latitude, 5)]},
            "properties": {
                "id": str(r.id),  # string: Airbnb ids exceed JavaScript's safe integer range
                "name": (r.name or "")[:60],
                "price": round(float(r.price)),
                "predicted_price": round(float(r.predicted_price)),
                "room_type": r.room_type,
                "borough": r.neighbourhood_group,
                "neighbourhood": r.neighbourhood,
                "accommodates": int(r.accommodates),
                "review_scores_rating": clean_num(r.review_scores_rating, 2),
                "url": f"https://www.airbnb.com/rooms/{r.id}",
                "top_factors": top_factors(feats[i], shap_vals[i]),
            },
        })
    path = config.WEB_DATA_DIR / "listings.geojson"
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f,
                  separators=(",", ":"), ensure_ascii=False)
    return path


def export_neighbourhoods(df):
    stats = (df.assign(price_per_guest=df.price / df.accommodates)
             .groupby("neighbourhood", observed=True)
             .agg(median_price=("price", "median"), listing_count=("price", "size"),
                  median_price_per_guest=("price_per_guest", "median")))
    gdf = gpd.read_file(config.RAW_NEIGHBOURHOODS).merge(stats, how="left", left_on="neighbourhood",
                                                         right_index=True)
    gdf["listing_count"] = gdf["listing_count"].fillna(0).astype(int)
    gdf["median_price"] = gdf["median_price"].round(0)
    gdf["median_price_per_guest"] = gdf["median_price_per_guest"].round(0)
    path = config.WEB_DATA_DIR / "neighbourhoods.geojson"
    path.write_text(gdf.to_json(na="null", drop_id=True), encoding="utf-8")
    return path, gdf


def headline_insights(df, shap_df, boroughs, importance):
    """A few data-derived sentences for the web app and README."""
    eff = lambda col, mask=None: float(np.median(effect_pct(shap_df.loc[mask if mask is not None else slice(None), col])))
    man, bronx = boroughs.loc["Manhattan", "median_price"], boroughs.loc["Bronx", "median_price"]

    entire = df.room_type == "Entire home/apt"
    short = df.minimum_nights < 30
    short_premium = df[entire & short].price.median() / df[entire & ~short].price.median()

    near = df.loc[df.dist_times_square_km <= 2, "price"].median()
    far = df.loc[df.dist_times_square_km >= 10, "price"].median()

    shared = df.is_shared_bath == 1
    top = importance[0]["label"]

    return [
        f"Manhattan's median listing costs ${man:.0f}/night, {man / bronx:.1f}x the Bronx (${bronx:.0f}).",
        f"{(~short).mean():.0%} of listings now require 30+ night stays (Local Law 18). Entire homes that "
        f"still allow shorter stays are priced {short_premium:.1f}x higher, making '{top}' the model's top feature.",
        f"Listings within 2 km of Times Square have a median price of ${near:.0f}, vs ${far:.0f} for those 10+ km away.",
        f"A shared bathroom lowers the expected price by about {abs(eff('is_shared_bath', shared)):.0f}% "
        f"(median SHAP effect), holding everything else equal.",
    ]


def main():
    config.WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    feat = pd.read_parquet(config.FEATURES)
    pred = pd.read_parquet(config.PREDICTIONS)
    shap_df = pd.read_parquet(config.SHAP_VALUES)
    metrics = json.loads(config.MODEL_METRICS.read_text())
    assert (feat.id.values == pred.id.values).all() and (feat.id.values == shap_df.id.values).all()

    df = feat.assign(predicted_price=np.expm1(pred.pred_log_price.values))
    for c in CATEGORICAL:
        df[c] = df[c].astype(str)
    shap_vals = shap_df[FEATURES].to_numpy()

    listings_path = export_listings(df, shap_vals)
    nbhd_path, _ = export_neighbourhoods(df)

    boroughs = (df.groupby("neighbourhood_group")
                .agg(median_price=("price", "median"), listing_count=("price", "size"))
                .sort_values("median_price", ascending=False))
    importance = metrics["feature_importance"][:15]
    lgbm = metrics["models"]["lightgbm"]

    summary = {
        "snapshot_date": config.SNAPSHOT_DATE,
        "n_listings": int(len(df)),
        "price_cutoffs": {"min": config.MIN_PRICE, "max": float(df.price.max())},
        "price_quantiles": [round(float(q)) for q in df.price.quantile([0.2, 0.4, 0.6, 0.8])],
        # SHAP base value (average log price) back-transformed: the "typical listing" effects start from
        "baseline_price": round(float(np.expm1(pred.base_value.mean()))),
        "metrics": {
            "lightgbm_spatial_cv": lgbm["spatial_cv"],
            "lightgbm_random_cv": lgbm["random_cv"],
            "ridge_spatial_cv": metrics["models"]["ridge"]["spatial_cv"],
            "ridge_random_cv": metrics["models"]["ridge"]["random_cv"],
        },
        "feature_importance": [
            {"feature": r["feature"], "label": r["label"], "mean_abs_shap": r["mean_abs_shap"]}
            for r in importance
        ],
        "borough_medians": [
            {"borough": b, "median_price": round(float(r.median_price)), "listing_count": int(r.listing_count)}
            for b, r in boroughs.iterrows()
        ],
        "insights": headline_insights(df, shap_df, boroughs, importance),
    }
    summary_path = config.WEB_DATA_DIR / "model_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    for p in (listings_path, nbhd_path, summary_path):
        print(f"  {p.relative_to(config.ROOT)}  {p.stat().st_size / 1e6:.2f} MB")
    print("\nInsights:")
    for s in summary["insights"]:
        print(f"  - {s}")


if __name__ == "__main__":
    main()
