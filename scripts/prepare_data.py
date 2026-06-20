from __future__ import annotations

import argparse
import json
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import shapefile

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

HOFSTEDE_URL = (
    "https://geerthofstede.com/wp-content/uploads/2016/08/"
    "6-dimensions-for-website-2015-12-08-0-100.csv"
)
WORLD_BANK_API = "https://api.worldbank.org/v2/country/all/indicator/{indicator}"
COUNTRIES_ZIP = (
    "https://naturalearth.s3.amazonaws.com/110m_cultural/"
    "ne_110m_admin_0_countries.zip"
)
CAPITALS_ZIP = (
    "https://naturalearth.s3.amazonaws.com/110m_cultural/"
    "ne_110m_populated_places.zip"
)

COUNTRY_CODES = {
    "Argentina": "ARG", "Australia": "AUS", "Austria": "AUT",
    "Bangladesh": "BGD", "Belgium": "BEL", "Brazil": "BRA",
    "Bulgaria": "BGR", "Canada": "CAN", "Chile": "CHL", "China": "CHN",
    "Colombia": "COL", "Costa Rica": "CRI", "Croatia": "HRV",
    "Czech Rep": "CZE", "Denmark": "DNK", "Ecuador": "ECU",
    "El Salvador": "SLV", "Estonia": "EST", "Finland": "FIN",
    "France": "FRA", "Germany": "DEU", "Great Britain": "GBR",
    "Greece": "GRC", "Guatemala": "GTM", "Hong Kong": "HKG",
    "Hungary": "HUN", "India": "IND", "Indonesia": "IDN", "Iran": "IRN",
    "Ireland": "IRL", "Israel": "ISR", "Italy": "ITA", "Jamaica": "JAM",
    "Japan": "JPN", "Korea South": "KOR", "Latvia": "LVA",
    "Lithuania": "LTU", "Luxembourg": "LUX", "Malaysia": "MYS",
    "Malta": "MLT", "Mexico": "MEX", "Morocco": "MAR",
    "Netherlands": "NLD", "New Zealand": "NZL", "Norway": "NOR",
    "Pakistan": "PAK", "Panama": "PAN", "Peru": "PER",
    "Philippines": "PHL", "Poland": "POL", "Portugal": "PRT",
    "Romania": "ROU", "Russia": "RUS", "Serbia": "SRB",
    "Singapore": "SGP", "Slovak Rep": "SVK", "Slovenia": "SVN",
    "Spain": "ESP", "Suriname": "SUR", "Sweden": "SWE",
    "Switzerland": "CHE", "Taiwan": "TWN", "Thailand": "THA",
    "Trinidad and Tobago": "TTO", "Turkey": "TUR", "U.S.A.": "USA",
    "Uruguay": "URY", "Venezuela": "VEN", "Vietnam": "VNM",
}

DISPLAY_NAMES = {
    "Czech Rep": "Czechia", "Great Britain": "United Kingdom",
    "Hong Kong": "Hong Kong", "Korea South": "South Korea",
    "Slovak Rep": "Slovakia", "U.S.A.": "United States",
}

CAPITAL_OVERRIDES = {
    "HKG": ("Hong Kong", 22.3193, 114.1694),
    "ISR": ("Jerusalem", 31.7784, 35.2066),
    "LKA": ("Sri Jayewardenepura Kotte", 6.8941, 79.9025),
    "MYS": ("Kuala Lumpur", 3.1390, 101.6869),
    "NLD": ("Amsterdam", 52.3676, 4.9041),
    "TWN": ("Taipei", 25.0330, 121.5654),
}


def download(url: str) -> bytes:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.content


def extract_zip(url: str, target: Path) -> None:
    archive = target / "source.zip"
    archive.write_bytes(download(url))
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(target)


def load_hofstede() -> pd.DataFrame:
    raw = pd.read_csv(HOFSTEDE_URL, sep=";", na_values=["#NULL!"])
    raw = raw[raw["country"].isin(COUNTRY_CODES)].copy()
    raw["iso3"] = raw["country"].map(COUNTRY_CODES)
    raw["country"] = raw["country"].map(lambda name: DISPLAY_NAMES.get(name, name))
    raw = raw.rename(columns={"ltowvs": "lto"})
    dimensions = ["pdi", "idv", "mas", "uai", "lto", "ivr"]
    raw[dimensions] = raw[dimensions].apply(pd.to_numeric, errors="coerce")
    raw["dimensions_available"] = raw[dimensions].notna().sum(axis=1)
    return raw.loc[
        raw["dimensions_available"] >= 4,
        ["iso3", "country", *dimensions, "dimensions_available"],
    ]


def load_world_bank(indicator: str) -> pd.DataFrame:
    response = requests.get(
        WORLD_BANK_API.format(indicator=indicator),
        params={"format": "json", "per_page": 20_000},
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    rows = pd.DataFrame(payload[1])
    rows = rows.loc[rows["value"].notna() & rows["countryiso3code"].ne("")].copy()
    rows["date"] = pd.to_numeric(rows["date"], errors="coerce")
    rows = rows.sort_values("date", ascending=False).drop_duplicates("countryiso3code")
    return rows[["countryiso3code", "value", "date"]].rename(
        columns={"countryiso3code": "iso3"}
    )


def prepare_prices() -> pd.DataFrame:
    household = load_world_bank("PA.NUS.PRVT.PLI").rename(
        columns={"value": "household_price", "date": "household_year"}
    )
    gdp = load_world_bank("PA.NUS.GDP.PLI").rename(
        columns={"value": "gdp_price", "date": "gdp_year"}
    )
    prices = household.merge(gdp, on="iso3", how="outer")
    prices["price_level"] = prices["household_price"].fillna(prices["gdp_price"])
    prices["price_year"] = prices["household_year"].fillna(prices["gdp_year"])
    prices["price_source"] = prices["household_price"].notna().map(
        {True: "Household consumption PLI", False: "GDP PLI fallback"}
    )
    return prices[["iso3", "price_level", "price_year", "price_source"]]


def record_dict(record: shapefile._Record) -> dict[str, object]:
    return record.as_dict()


def prepare_natural_earth() -> tuple[pd.DataFrame, dict[str, object]]:
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        countries_dir, capitals_dir = temp / "countries", temp / "capitals"
        countries_dir.mkdir()
        capitals_dir.mkdir()
        extract_zip(COUNTRIES_ZIP, countries_dir)
        extract_zip(CAPITALS_ZIP, capitals_dir)

        capital_reader = shapefile.Reader(
            str(next(capitals_dir.glob("*.shp"))), encoding="latin1"
        )
        capital_rows = []
        for item in capital_reader.iterShapeRecords():
            props = record_dict(item.record)
            if not str(props.get("FEATURECLA", "")).startswith("Admin-0 capital"):
                continue
            lon, lat = item.shape.points[0]
            iso3 = props.get("ADM0_A3") or props.get("SOV_A3")
            capital_rows.append(
                {
                    "iso3": iso3,
                    "capital": props.get("NAMEPAR") or props.get("NAME"),
                    "capital_lat": lat,
                    "capital_lon": lon,
                    "worldcity": int(props.get("WORLDCITY") or 0),
                }
            )
        capitals = (
            pd.DataFrame(capital_rows)
            .sort_values(["iso3", "worldcity"], ascending=[True, False])
            .drop_duplicates("iso3")
        )
        capital_reader.close()
        for iso3, (name, lat, lon) in CAPITAL_OVERRIDES.items():
            capitals = capitals.loc[capitals["iso3"] != iso3]
            capitals = pd.concat(
                [
                    capitals,
                    pd.DataFrame(
                        [{
                            "iso3": iso3, "capital": name, "capital_lat": lat,
                            "capital_lon": lon, "worldcity": 1,
                        }]
                    ),
                ],
                ignore_index=True,
            )

        country_reader = shapefile.Reader(
            str(next(countries_dir.glob("*.shp"))), encoding="latin1"
        )
        features = []
        wanted = set(COUNTRY_CODES.values())
        for item in country_reader.iterShapeRecords():
            props = record_dict(item.record)
            codes = [props.get("ADM0_A3"), props.get("ISO_A3"), props.get("SOV_A3")]
            iso3 = next((code for code in codes if code in wanted), None)
            if not iso3:
                continue
            features.append(
                {
                    "type": "Feature",
                    "id": iso3,
                    "properties": {"iso3": iso3},
                    "geometry": item.shape.__geo_interface__,
                }
            )
        country_reader.close()
    return capitals.drop(columns="worldcity"), {
        "type": "FeatureCollection",
        "features": features,
    }


def validate(countries: pd.DataFrame, geojson: dict[str, object]) -> None:
    dimensions = ["pdi", "idv", "mas", "uai", "lto", "ivr"]
    if countries["iso3"].duplicated().any():
        raise ValueError("Duplicate ISO-3 codes found.")
    if countries[["capital_lat", "capital_lon"]].isna().any().any():
        missing = countries.loc[
            countries[["capital_lat", "capital_lon"]].isna().any(axis=1), "iso3"
        ].tolist()
        raise ValueError(f"Missing capital coordinates: {missing}")
    if countries[dimensions].notna().sum(axis=1).min() < 4:
        raise ValueError("A country has fewer than four cultural dimensions.")
    values = countries[dimensions].stack()
    if not values.between(0, 100).all():
        raise ValueError("Cultural dimension outside the 0-100 range.")
    geo_ids = {feature["id"] for feature in geojson["features"]}
    # Natural Earth's 1:110m polygons omit a few very small economies. Their
    # capital markers still appear on the map.
    missing_geometry = set(countries["iso3"]) - geo_ids - {"HKG", "MLT", "SGP"}
    if missing_geometry:
        raise ValueError(f"Missing geometry: {sorted(missing_geometry)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare bundled Cultural Traveler data.")
    parser.add_argument("--output", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    hofstede = load_hofstede()
    prices = prepare_prices()
    capitals, geojson = prepare_natural_earth()
    countries = hofstede.merge(capitals, on="iso3", how="left").merge(
        prices, on="iso3", how="left"
    )
    countries["price_year"] = countries["price_year"].astype("Int64")
    validate(countries, geojson)

    countries.sort_values("country").to_csv(
        args.output / "countries.csv", index=False, float_format="%.6f"
    )
    (args.output / "countries.geojson").write_text(
        json.dumps(geojson, separators=(",", ":")), encoding="utf-8"
    )
    provenance = {
        "prepared_on": date.today().isoformat(),
        "hofstede": {
            "title": "Hofstede six cultural dimensions, adjusted 0-100",
            "version": "2015-12-08",
            "url": HOFSTEDE_URL,
        },
        "price_primary": {
            "indicator": "PA.NUS.PRVT.PLI",
            "title": "Price level index (Households and NPISHs Final consumption expenditure)",
            "latest_year_in_bundle": int(countries["price_year"].dropna().max()),
            "url": "https://data.worldbank.org/indicator/PA.NUS.PRVT.PLI",
        },
        "price_fallback": {
            "indicator": "PA.NUS.GDP.PLI",
            "title": "Price level index (GDP)",
            "url": "https://data.worldbank.org/indicator/PA.NUS.GDP.PLI",
        },
        "geography": {
            "title": "Natural Earth 1:110m populated places and admin-0 countries",
            "version": "5.1.2",
            "url": "https://www.naturalearthdata.com/",
        },
        "country_count": len(countries),
    }
    (args.output / "provenance.json").write_text(
        json.dumps(provenance, indent=2), encoding="utf-8"
    )
    print(f"Prepared {len(countries)} countries in {args.output}")


if __name__ == "__main__":
    main()
