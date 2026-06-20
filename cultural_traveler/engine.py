from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import asin, cos, radians, sin, sqrt
from typing import Mapping

import numpy as np
import pandas as pd

DIMENSIONS = ("pdi", "idv", "mas", "uai", "lto", "ivr")


class RecommendationMode(str, Enum):
    CULTURAL_TWIN = "cultural_twin"
    MAXIMUM_OTHERNESS = "maximum_otherness"
    FEEL_AT_HOME = "feel_at_home"


class CostPreference(str, Enum):
    IGNORE = "ignore"
    PREFER_CHEAPER = "prefer_cheaper"
    STRONGLY_PREFER_CHEAPER = "strongly_prefer_cheaper"


CULTURE_SHARE = {
    CostPreference.IGNORE: 1.0,
    CostPreference.PREFER_CHEAPER: 0.8,
    CostPreference.STRONGLY_PREFER_CHEAPER: 0.6,
}


@dataclass(frozen=True)
class RecommendationRequest:
    mode: RecommendationMode
    home_iso3: str
    radius_km: float = 2_000
    target_iso3: str | None = None
    cost_preference: CostPreference = CostPreference.PREFER_CHEAPER
    dimension_weights: Mapping[str, float] = field(
        default_factory=lambda: {dimension: 1.0 for dimension in DIMENSIONS}
    )
    limit: int = 10


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6_371.0088
    lat1_r, lon1_r, lat2_r, lon2_r = map(
        radians, (lat1, lon1, lat2, lon2)
    )
    delta_lat = lat2_r - lat1_r
    delta_lon = lon2_r - lon1_r
    a = (
        sin(delta_lat / 2) ** 2
        + cos(lat1_r) * cos(lat2_r) * sin(delta_lon / 2) ** 2
    )
    return 2 * earth_radius_km * asin(sqrt(a))


def cultural_distance(
    left: pd.Series,
    right: pd.Series,
    weights: Mapping[str, float],
    minimum_shared: int = 4,
) -> tuple[float, int]:
    shared = [
        dimension
        for dimension in DIMENSIONS
        if pd.notna(left.get(dimension))
        and pd.notna(right.get(dimension))
        and weights.get(dimension, 1.0) > 0
    ]
    if len(shared) < minimum_shared:
        return np.nan, len(shared)

    active_weights = np.array([weights.get(dimension, 1.0) for dimension in shared])
    deltas = np.array(
        [(float(left[dimension]) - float(right[dimension])) / 100 for dimension in shared]
    )
    normalized = sqrt(float(np.sum(active_weights * deltas**2) / active_weights.sum()))
    return min(100.0, normalized * 100), len(shared)


def affordability_score(home_price: float, destination_price: float) -> float:
    if pd.isna(home_price) or pd.isna(destination_price):
        return np.nan
    denominator = max(float(home_price), float(destination_price))
    if denominator <= 0:
        return np.nan
    return float(
        np.clip(50 + 50 * (float(home_price) - float(destination_price)) / denominator, 0, 100)
    )


def relative_price_percent(home_price: float, destination_price: float) -> float:
    if pd.isna(home_price) or pd.isna(destination_price) or float(home_price) == 0:
        return np.nan
    return 100 * float(destination_price) / float(home_price)


def _country(countries: pd.DataFrame, iso3: str) -> pd.Series:
    matches = countries.loc[countries["iso3"] == iso3]
    if matches.empty:
        raise ValueError(f"Unknown country code: {iso3}")
    return matches.iloc[0]


def recommend(countries: pd.DataFrame, request: RecommendationRequest) -> pd.DataFrame:
    if request.radius_km <= 0:
        raise ValueError("Search radius must be positive.")
    if request.limit <= 0:
        raise ValueError("Result limit must be positive.")
    if request.mode is RecommendationMode.CULTURAL_TWIN and not request.target_iso3:
        raise ValueError("Cultural twin mode requires a target country.")

    home = _country(countries, request.home_iso3)
    comparison = (
        _country(countries, request.target_iso3)
        if request.mode is RecommendationMode.CULTURAL_TWIN
        else home
    )
    target_distance_km = (
        haversine_km(
            float(home["capital_lat"]),
            float(home["capital_lon"]),
            float(comparison["capital_lat"]),
            float(comparison["capital_lon"]),
        )
        if request.mode is RecommendationMode.CULTURAL_TWIN
        else None
    )
    home_price = home.get("price_level", np.nan)
    rows: list[dict[str, object]] = []

    for _, candidate in countries.iterrows():
        iso3 = candidate["iso3"]
        if iso3 == request.home_iso3:
            continue
        if request.mode is RecommendationMode.CULTURAL_TWIN and iso3 == request.target_iso3:
            continue

        distance_km = haversine_km(
            float(home["capital_lat"]),
            float(home["capital_lon"]),
            float(candidate["capital_lat"]),
            float(candidate["capital_lon"]),
        )
        if distance_km > request.radius_km:
            continue
        if target_distance_km is not None and distance_km >= target_distance_km:
            continue

        culture_distance, coverage = cultural_distance(
            comparison, candidate, request.dimension_weights
        )
        if pd.isna(culture_distance):
            continue

        similarity = 100 - culture_distance
        cultural_objective = (
            culture_distance
            if request.mode is RecommendationMode.MAXIMUM_OTHERNESS
            else similarity
        )
        affordability = affordability_score(home_price, candidate.get("price_level", np.nan))
        culture_share = CULTURE_SHARE[request.cost_preference]
        if culture_share == 1 or pd.isna(affordability):
            ranking_score = cultural_objective
        else:
            ranking_score = culture_share * cultural_objective + (1 - culture_share) * affordability

        rows.append(
            {
                **candidate.to_dict(),
                "distance_km": distance_km,
                "culture_distance": culture_distance,
                "similarity_score": similarity,
                "contrast_score": culture_distance,
                "cultural_objective": cultural_objective,
                "affordability_score": affordability,
                "relative_price": relative_price_percent(
                    home_price, candidate.get("price_level", np.nan)
                ),
                "coverage": coverage,
                "ranking_score": ranking_score,
            }
        )

    if not rows:
        return pd.DataFrame()
    results = pd.DataFrame(rows)
    return (
        results.sort_values(
            ["ranking_score", "distance_km", "country"],
            ascending=[False, True, True],
            kind="mergesort",
        )
        .head(request.limit)
        .reset_index(drop=True)
    )
