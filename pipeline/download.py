"""Download the Inside Airbnb NYC snapshot into data/raw/."""

import sys

import requests

from pipeline import config

FILES = [
    (config.LISTINGS_URL, config.RAW_LISTINGS),
    (config.NEIGHBOURHOODS_URL, config.RAW_NEIGHBOURHOODS),
]


def download(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  already present: {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
        return
    print(f"  downloading {url}")
    with requests.get(url, stream=True, timeout=60, headers={"User-Agent": "nyc-airbnb-prices"}) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
        tmp.replace(dest)
    print(f"  saved {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")


def main():
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Inside Airbnb NYC snapshot {config.SNAPSHOT_DATE}")
    failed = []
    for url, dest in FILES:
        try:
            download(url, dest)
        except Exception as exc:  # network errors, 404 for stale snapshot, ...
            print(f"  FAILED: {exc}")
            failed.append((url, dest))

    if failed:
        print(
            "\nSome files could not be downloaded. Please download them manually:\n"
            "  1. Open https://insideairbnb.com/get-the-data/ and find 'New York City'.\n"
            "  2. Download 'listings.csv.gz' (detailed listings) and 'neighbourhoods.geojson'.\n"
            f"  3. Save them as:\n"
            + "".join(f"       {dest}\n" for _, dest in failed)
            + "  4. If the snapshot date changed, update SNAPSHOT_DATE in pipeline/config.py."
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
