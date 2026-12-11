# What makes an Airbnb expensive? — NYC

**An interactive map of 19,210 New York City Airbnb listings, with a model that predicts each nightly price and explains *why* using SHAP.**

**[Open the live demo →](https://alitalhagezgin.github.io/nyc-airbnb-prices/)** It runs in the browser, with nothing to install.

[![Live demo](https://img.shields.io/badge/demo-live-2370cd?logo=githubpages&logoColor=white)](https://alitalhagezgin.github.io/nyc-airbnb-prices/)
[![Deploy](https://github.com/alitalhagezgin/nyc-airbnb-prices/actions/workflows/deploy.yml/badge.svg)](https://github.com/alitalhagezgin/nyc-airbnb-prices/actions/workflows/deploy.yml)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-02569B)
![SHAP](https://img.shields.io/badge/SHAP-explainability-FF0D57)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![MapLibre](https://img.shields.io/badge/MapLibre_GL-396CB2?logo=maplibre&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

[![Interactive map: a West Village listing priced 31% above what the model expects, with its top three price factors](docs/img/app_listing.jpg)](https://alitalhagezgin.github.io/nyc-airbnb-prices/)

Click any listing to see its actual price, the price the model expects, and the three factors that push it up or down the most. Switch to the neighbourhood view for median prices (total or per guest), and open **What drives price?** for the global picture.

## Key findings

*Inside Airbnb snapshot of 14 September 2026, 19,210 listings after cleaning. All numbers come from [`model_summary.json`](web/public/data/model_summary.json) and the [EDA notebook](notebooks/eda.ipynb).*

- **Location sets the baseline.** Manhattan's median listing costs **$258/night**, 2.4× the Bronx ($107) and Staten Island ($106). Brooklyn ($156) and Queens ($125) sit in between. Listings within 2 km of Times Square have a median of **$369**, against **$124** for those 10+ km away.
- **Local Law 18 has split the market.** **74%** of listings now require stays of 30+ nights. The entire homes that still allow shorter stays are priced **2.2× higher**, which makes *minimum nights* the model's single most important feature (mean |SHAP| 0.26 in log price, ahead of property type at 0.15 and neighbourhood at 0.14).
- **A shared bathroom costs about 19%.** With everything else held equal, a shared bath lowers the expected price by ~19% (median SHAP effect). It is the 4th most important feature.
- **Size matters, but less than you'd think.** Median price climbs from $73 for 1-guest listings to $340 for 6 guests. Once location and property type are accounted for, *guests accommodated* ranks only 5th.
- **The model explains ~83% of the variance in log price** (LightGBM, random 5-fold CV, MAE **$69**/night). When whole neighbourhoods are held out (spatial CV), R² drops to **0.73** and MAE rises to **$94**. Part of the random-split score comes from having already seen nearby listings.

## Charts

| SHAP summary (final model) | Median price by borough |
|---|---|
| ![SHAP beeswarm](docs/img/shap_summary.png) | ![Borough medians](docs/img/borough_prices.png) |

| Listings by price quintile | Neighbourhood choropleth (web app) |
|---|---|
| ![Price map](docs/img/price_map.png) | ![Neighbourhood view](docs/img/app_neighbourhoods.jpg) |

More charts in [`docs/img/`](docs/img/): SHAP importance bar, and dependence plots for minimum nights, guests, distance to Times Square and room type.

## Method

1. **Data.** [Inside Airbnb](https://insideairbnb.com/get-the-data/) NYC `listings.csv.gz` (detailed) and `neighbourhoods.geojson`. The snapshot date lives in [`pipeline/config.py`](pipeline/config.py).
2. **Cleaning** ([`clean.py`](pipeline/clean.py)). Parse `"$1,200.00"` prices. Drop listings without a price (35% of this snapshot: inactive or unpriced listings). Keep prices between **$20 and the 99th percentile ($2,000)**. Keep only points inside an NYC neighbourhood polygon. Parse `bathrooms_text` into a number plus a shared-bath flag. Result: 29,918 → 19,210 rows.
3. **Features** ([`features.py`](pipeline/features.py)), 35 in total:
   - **Location:** borough, neighbourhood, lat/lon, haversine distance to Times Square, and distance to the nearest of 496 MTA subway stops ([NY Open Data](https://data.ny.gov/Transportation/MTA-Subway-Stations/39hk-dx4f)).
   - **Property:** room/property type (types under 1% of listings collapsed to "Other"), capacity, bedrooms, beds, baths.
   - **Amenities:** total count plus 11 flags such as washer, gym, doorman and self check-in. Matched with regexes, so "dishwasher" and "hair dryer" don't count as a washer or dryer.
   - **Host:** superhost, listing count, tenure.
   - **Reviews:** count, rate, scores. Missing scores stay NaN.
   - **Policy:** minimum nights and a 30+ night flag.
   - **Target:** `log1p(price)`.
4. **Model** ([`train.py`](pipeline/train.py)). A Ridge regression baseline (one-hot + scaled features), compared with a LightGBM regressor. Both are scored with **GroupKFold by neighbourhood** as well as a random KFold:

   | Model | Spatial CV R² (log) | Spatial CV MAE | Random CV R² (log) | Random CV MAE |
   |---|---|---|---|---|
   | Ridge (baseline) | 0.71 | $95 | 0.75 | $87 |
   | **LightGBM** | **0.73** | **$94** | **0.83** | **$69** |

   *Why spatial CV?* Listings in the same neighbourhood are very similar. A random split lets the model "peek" at a test listing's neighbours, which inflates the score. Holding out whole neighbourhoods measures how well the model generalises to an area it has never seen. LightGBM's lead over Ridge mostly comes from learning local price structure. That advantage is real for known areas but shrinks for unseen ones.
5. **Explanation.**
   - **Global plots.** SHAP `TreeExplainer` on the final model, trained on all data, gives the summary, importance and dependence plots.
   - **Per-listing numbers.** The map uses **out-of-fold** predictions and SHAP values: each listing is explained by a model that never saw its price. Otherwise "priced X% above what the model expects" would be close to zero for every listing.
   - **Converting SHAP values.** They are in log-price space; the app shows them as an approximate % effect, `exp(shap) − 1`, relative to a typical listing (~$190).
6. **Export** ([`export.py`](pipeline/export.py)). Writes a 12 MB `listings.geojson` (coordinates rounded to 5 decimals, top 3 factors per listing), neighbourhood polygons with median price/count/price per guest, and `model_summary.json`.

### Adapting to the current snapshot

A few columns are empty in the 2026-09 snapshot, so the pipeline works around them:
- `instant_bookable` is entirely missing, so it is dropped.
- `host_since` is missing, so host tenure comes from `hosts_time_as_host_years`.
- `bathrooms` is empty, so it is parsed from `bathrooms_text`.
- `price_quote_*` duplicates `price`, so it is ignored.

## Limitations

- **Listed price ≠ booked price.** These are asking prices on the scrape date. Discounts, fees, seasonality and actual occupancy are not captured.
- **One snapshot.** Everything describes the market on 14 September 2026. Prices and the listing mix change month to month.
- **Local Law 18 effects.** Since September 2023, NYC requires hosts to register for stays under 30 nights, so most listings switched to 30-night minimums and many short-stay listings left the platform. The remaining short-stay listings are a selected group (registered hosts and hotel-style units), and the model's "minimum nights" effect partly reflects *who* is still offering short stays, not just the policy itself.
- **Outlier cutoffs.** Prices under $20 and above $2,000 (the 99th percentile) are excluded, so the model says nothing about luxury listings.
- **Correlation, not causation.** SHAP explains the model, not the world. A doorman or a gym flags a premium building, and the model can't fully separate that from the location.
- **Missing prices.** 35% of listings have no price and are dropped, and they may differ systematically (for example, inactive listings).

## How to run

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.11 for you) and Node 20.19+ / 22.12+.

```bash
# Data + model pipeline: download -> clean -> features -> train -> export
make all                 # Windows without GNU make: mingw32-make all, or run the steps below
#   uv run python -m pipeline.download
#   uv run python -m pipeline.clean
#   uv run python -m pipeline.features
#   uv run python -m pipeline.train
#   uv run python -m pipeline.export

make eda                 # optional: re-run the EDA notebook (charts -> docs/img/)

# Web app
cd web && npm install && npm run dev
```

If the download fails (the snapshot URLs are dated and get retired), the script prints instructions to fetch `listings.csv.gz` and `neighbourhoods.geojson` manually into `data/raw/`. Update `SNAPSHOT_DATE` in `pipeline/config.py` to use a newer snapshot.

**Deployment.** [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) builds `web/` and publishes it to GitHub Pages on every push to `main` that touches `web/`. Enable it once under *Settings → Pages → Source: GitHub Actions*. The Vite `base` in `web/vite.config.js` must match the repository name.

## Project structure

```
pipeline/          config, download, clean, features, train, export
notebooks/eda.ipynb
data/raw|interim/  not committed
data/processed/    model_metrics.json (model tables are regenerated)
data/reference/    MTA subway station coordinates
docs/img/          charts and screenshots
web/               Vite + React + MapLibre app; web/public/data holds the exported files
```

## Credits & license

- Listing data: [Inside Airbnb](https://insideairbnb.com/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Subway stations: [MTA Subway Stations](https://data.ny.gov/Transportation/MTA-Subway-Stations/39hk-dx4f), NY Open Data.
- Basemap: [OpenFreeMap](https://openfreemap.org/), © OpenMapTiles, © OpenStreetMap contributors.
- Code: [MIT](LICENSE).
