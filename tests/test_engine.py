import math

import numpy as np
import pandas as pd
import pytest

from cultural_traveler.engine import (
    CostPreference,
    RecommendationMode,
    RecommendationRequest,
    affordability_score,
    cultural_distance,
    haversine_km,
    recommend,
)


def row(**overrides):
    values = {
        "pdi": 50,
        "idv": 50,
        "mas": 50,
        "uai": 50,
        "lto": 50,
        "ivr": 50,
    }
    values.update(overrides)
    return pd.Series(values)


def countries():
    return pd.DataFrame(
        [
            {
                "iso3": "HOM", "country": "Home", "capital_lat": 0, "capital_lon": 0,
                "price_level": 100, "pdi": 50, "idv": 50, "mas": 50,
                "uai": 50, "lto": 50, "ivr": 50,
            },
            {
                "iso3": "NEA", "country": "Near", "capital_lat": 0, "capital_lon": 1,
                "price_level": 80, "pdi": 50, "idv": 50, "mas": 50,
                "uai": 50, "lto": 50, "ivr": 50,
            },
            {
                "iso3": "FAR", "country": "Far", "capital_lat": 0, "capital_lon": 10,
                "price_level": 120, "pdi": 100, "idv": 100, "mas": 100,
                "uai": 100, "lto": 100, "ivr": 100,
            },
            {
                "iso3": "TGT", "country": "Target", "capital_lat": 30, "capital_lon": 30,
                "price_level": np.nan, "pdi": 100, "idv": 100, "mas": 100,
                "uai": 100, "lto": 100, "ivr": 100,
            },
        ]
    )


def test_known_capital_distance():
    # Prague to Vienna is roughly 251 km by great-circle distance.
    assert haversine_km(50.0755, 14.4378, 48.2082, 16.3738) == pytest.approx(
        251, abs=3
    )


def test_cultural_distance_identical_and_opposite():
    weights = {dimension: 1 for dimension in ["pdi", "idv", "mas", "uai", "lto", "ivr"]}
    assert cultural_distance(row(), row(), weights) == (0, 6)
    distance, coverage = cultural_distance(row(), row(**{key: 100 for key in weights}), weights)
    assert distance == pytest.approx(50)
    assert coverage == 6


def test_missing_dimensions_require_four_and_reweight():
    weights = {dimension: 1 for dimension in ["pdi", "idv", "mas", "uai", "lto", "ivr"]}
    distance, coverage = cultural_distance(
        row(), row(lto=np.nan, ivr=np.nan), weights
    )
    assert distance == 0
    assert coverage == 4
    distance, coverage = cultural_distance(
        row(), row(uai=np.nan, lto=np.nan, ivr=np.nan), weights
    )
    assert math.isnan(distance)
    assert coverage == 3


def test_dimension_weight_changes_distance():
    standard = {dimension: 1 for dimension in ["pdi", "idv", "mas", "uai", "lto", "ivr"]}
    emphasized = {**standard, "pdi": 2}
    candidate = row(pdi=100)
    assert cultural_distance(row(), candidate, emphasized)[0] > cultural_distance(
        row(), candidate, standard
    )[0]


def test_affordability_is_neutral_at_equal_prices():
    assert affordability_score(100, 100) == 50
    assert affordability_score(100, 50) == 75
    assert affordability_score(100, 200) == 25


def test_mode_rankings_and_radius():
    data = countries()
    familiar = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.FEEL_AT_HOME,
            home_iso3="HOM",
            radius_km=2_000,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert familiar.iloc[0]["iso3"] == "NEA"

    other = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.MAXIMUM_OTHERNESS,
            home_iso3="HOM",
            radius_km=2_000,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert other.iloc[0]["iso3"] == "FAR"

    close_only = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.FEEL_AT_HOME,
            home_iso3="HOM",
            radius_km=500,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert close_only["iso3"].tolist() == ["NEA"]


def test_twin_excludes_home_and_target():
    results = recommend(
        countries(),
        RecommendationRequest(
            mode=RecommendationMode.CULTURAL_TWIN,
            home_iso3="HOM",
            target_iso3="TGT",
            radius_km=10_000,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert "HOM" not in results["iso3"].tolist()
    assert "TGT" not in results["iso3"].tolist()
    assert results.iloc[0]["iso3"] == "FAR"


def test_twin_excludes_candidates_farther_than_target():
    data = countries()
    data.loc[data["iso3"] == "TGT", ["capital_lat", "capital_lon"]] = [0, 5]
    results = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.CULTURAL_TWIN,
            home_iso3="HOM",
            target_iso3="TGT",
            radius_km=10_000,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert "FAR" not in results["iso3"].tolist()
    assert all(results["distance_km"] < haversine_km(0, 0, 0, 5))


def test_ties_break_by_distance_then_name():
    data = countries()
    data.loc[data["iso3"] == "FAR", ["pdi", "idv", "mas", "uai", "lto", "ivr"]] = 50
    results = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.FEEL_AT_HOME,
            home_iso3="HOM",
            radius_km=2_000,
            cost_preference=CostPreference.IGNORE,
        ),
    )
    assert results["iso3"].tolist()[:2] == ["NEA", "FAR"]


def test_missing_price_keeps_culture_only_score():
    data = countries()
    data.loc[data["iso3"] == "NEA", "price_level"] = np.nan
    results = recommend(
        data,
        RecommendationRequest(
            mode=RecommendationMode.FEEL_AT_HOME,
            home_iso3="HOM",
            radius_km=500,
            cost_preference=CostPreference.STRONGLY_PREFER_CHEAPER,
        ),
    )
    assert results.iloc[0]["ranking_score"] == results.iloc[0]["cultural_objective"]
