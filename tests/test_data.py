from cultural_traveler.data import load_countries, load_geojson, load_provenance


def test_bundled_data_is_valid():
    countries = load_countries()
    dimensions = ["pdi", "idv", "mas", "uai", "lto", "ivr"]
    assert len(countries) >= 60
    assert countries["iso3"].is_unique
    assert countries[["capital_lat", "capital_lon"]].notna().all().all()
    assert countries[dimensions].notna().sum(axis=1).min() >= 4
    assert countries[dimensions].stack().between(0, 100).all()
    assert not countries["country"].isin(
        ["Africa East", "Africa West", "Arab countries"]
    ).any()


def test_metadata_and_geometry_are_bundled():
    countries = load_countries()
    geojson = load_geojson()
    provenance = load_provenance()
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) >= len(countries) - 3
    assert provenance["price_primary"]["indicator"] == "PA.NUS.PRVT.PLI"
    assert provenance["price_primary"]["latest_year_in_bundle"] == 2024

