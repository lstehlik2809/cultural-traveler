from __future__ import annotations

from math import asin, atan2, cos, degrees, radians, sin

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cultural_traveler.data import load_countries, load_geojson, load_provenance
from cultural_traveler.engine import (
    CostPreference,
    DIMENSIONS,
    RecommendationMode,
    RecommendationRequest,
    haversine_km,
    recommend,
)

st.set_page_config(
    page_title="Cultural Traveler",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

MODE_LABELS = {
    "Find a closer cultural twin": RecommendationMode.CULTURAL_TWIN,
    "Experience maximum otherness": RecommendationMode.MAXIMUM_OTHERNESS,
    "Feel at home abroad": RecommendationMode.FEEL_AT_HOME,
}
MODE_HELP = {
    RecommendationMode.CULTURAL_TWIN: (
        "Choose a culture you would love to experience. We will look for its "
        "closest cultural matches inside your travel radius."
    ),
    RecommendationMode.MAXIMUM_OTHERNESS: (
        "Find the countries inside your radius whose cultural profiles differ "
        "most from your home."
    ),
    RecommendationMode.FEEL_AT_HOME: (
        "Find nearby countries whose cultural profiles resemble your home."
    ),
}
COST_LABELS = {
    "Ignore prices": CostPreference.IGNORE,
    "Prefer cheaper": CostPreference.PREFER_CHEAPER,
    "Strongly prefer cheaper": CostPreference.STRONGLY_PREFER_CHEAPER,
}
DIMENSION_LABELS = {
    "pdi": "Hierarchy & power distance",
    "idv": "Individualism",
    "mas": "Competition & achievement",
    "uai": "Comfort with uncertainty",
    "lto": "Long-term orientation",
    "ivr": "Indulgence & restraint",
}
WEIGHT_LABELS = {"Less": 0.5, "Standard": 1.0, "More": 2.0}


@st.cache_data
def app_data() -> tuple[pd.DataFrame, dict, dict]:
    return load_countries(), load_geojson(), load_provenance()


def circle_coordinates(lat: float, lon: float, radius_km: float) -> tuple[list[float], list[float]]:
    angular = radius_km / 6_371.0088
    lat1, lon1 = radians(lat), radians(lon)
    lats: list[float] = []
    lons: list[float] = []
    for bearing_degrees in np.linspace(0, 360, 121):
        bearing = radians(float(bearing_degrees))
        lat2 = asin(
            sin(lat1) * cos(angular)
            + cos(lat1) * sin(angular) * cos(bearing)
        )
        lon2 = lon1 + atan2(
            sin(bearing) * sin(angular) * cos(lat1),
            cos(angular) - sin(lat1) * sin(lat2),
        )
        lats.append(degrees(lat2))
        lons.append((degrees(lon2) + 540) % 360 - 180)
    return lats, lons


def country_row(countries: pd.DataFrame, iso3: str) -> pd.Series:
    return countries.loc[countries["iso3"] == iso3].iloc[0]


def price_phrase(relative_price: float) -> str:
    if pd.isna(relative_price):
        return "Price data unavailable"
    difference = round(relative_price - 100)
    if abs(difference) <= 2:
        return "About the same price as home"
    return f"{abs(difference):.0f}% {'more expensive' if difference > 0 else 'cheaper'} than home"


def price_year_phrase(row: pd.Series) -> str:
    if pd.isna(row.get("price_year")):
        return ""
    return f" ({int(row['price_year'])} data)"


def build_map(
    countries: pd.DataFrame,
    geojson: dict,
    eligible: pd.DataFrame,
    home: pd.Series,
    radius_km: float,
    target: pd.Series | None,
) -> go.Figure:
    figure = go.Figure()
    if not eligible.empty:
        figure.add_trace(
            go.Choropleth(
                geojson=geojson,
                locations=eligible["iso3"],
                z=eligible["ranking_score"],
                featureidkey="id",
                colorscale=[[0, "#E8D7C0"], [1, "#D96C3B"]],
                marker_line_color="#FFFFFF",
                marker_line_width=0.5,
                showscale=True,
                colorbar={
                    "title": {"text": "Recommendation<br>score"},
                    "thickness": 14,
                    "len": 0.55,
                    "x": 1.01,
                    "y": 0.58,
                },
                hovertemplate="<b>%{customdata[0]}</b><br>Recommendation score: %{z:.0f}<extra></extra>",
                customdata=eligible[["country"]].to_numpy(),
            )
        )
        figure.add_trace(
            go.Scattergeo(
                lat=eligible["capital_lat"],
                lon=eligible["capital_lon"],
                text=eligible["country"],
                customdata=np.column_stack(
                    [
                        eligible["distance_km"],
                        eligible["ranking_score"],
                        eligible["coverage"],
                    ]
                ),
                mode="markers",
                marker={"size": 7, "color": "#8B4A30", "line": {"color": "white", "width": 1}},
                hovertemplate=(
                    "<b>%{text}</b><br>%{customdata[0]:,.0f} km from home"
                    "<br>Recommendation score: %{customdata[1]:.0f}"
                    "<br>Culture data: %{customdata[2]:.0f}/6<extra></extra>"
                ),
                name="Candidates",
            )
        )

    circle_lats, circle_lons = circle_coordinates(
        float(home["capital_lat"]), float(home["capital_lon"]), radius_km
    )
    figure.add_trace(
        go.Scattergeo(
            lat=circle_lats,
            lon=circle_lons,
            mode="lines",
            line={"color": "#406B5B", "width": 2, "dash": "dot"},
            hoverinfo="skip",
            name=f"{radius_km:,.0f} km radius",
        )
    )
    figure.add_trace(
        go.Scattergeo(
            lat=[home["capital_lat"]],
            lon=[home["capital_lon"]],
            text=[f"Home: {home['country']}"],
            mode="markers",
            marker={"size": 13, "color": "#183C33", "symbol": "star"},
            hovertemplate="<b>%{text}</b><extra></extra>",
            name="Home",
        )
    )
    if target is not None:
        figure.add_trace(
            go.Scattergeo(
                lat=[target["capital_lat"]],
                lon=[target["capital_lon"]],
                text=[f"Cultural target: {target['country']}"],
                mode="markers",
                marker={"size": 12, "color": "#5968A8", "symbol": "diamond"},
                hovertemplate="<b>%{text}</b><extra></extra>",
                name="Cultural target",
            )
        )
    figure.update_geos(
        projection_type="natural earth",
        showframe=False,
        showcoastlines=True,
        coastlinecolor="#B8B1A5",
        showland=True,
        landcolor="#F2EEE6",
        showocean=True,
        oceancolor="#EAF2F0",
        showcountries=True,
        countrycolor="#FFFFFF",
        lataxis_range=[-60, 85],
    )
    figure.update_layout(
        height=530,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": 0.01, "x": 0.01, "bgcolor": "rgba(255,255,255,.8)"},
    )
    return figure


def profile_chart(reference: pd.Series, results: pd.DataFrame) -> go.Figure:
    selected = results.head(3)
    figure = go.Figure()
    labels = [DIMENSION_LABELS[dimension] for dimension in DIMENSIONS]
    figure.add_trace(
        go.Scatter(
            mode="lines+markers",
            line={"width": 4, "color": "#183C33"},
            marker={"size": 9, "color": "#183C33"},
            connectgaps=False,
            hovertemplate="<b>%{fullData.name}</b><br>%{y}: %{x:.0f}<extra></extra>",
            name=reference["country"],
            x=[reference[dimension] for dimension in DIMENSIONS],
            y=labels,
        )
    )
    palette = ["#D96C3B", "#D9A441", "#6D86A6"]
    for (_, row), color in zip(selected.iterrows(), palette):
        figure.add_trace(
            go.Scatter(
                mode="lines+markers",
                line={"width": 2.5, "color": color},
                marker={"size": 8, "color": color},
                connectgaps=False,
                hovertemplate="<b>%{fullData.name}</b><br>%{y}: %{x:.0f}<extra></extra>",
                name=row["country"],
                x=[row[dimension] for dimension in DIMENSIONS],
                y=labels,
            )
        )
    figure.update_layout(
        height=410,
        xaxis={"range": [0, 105], "title": "Hofstede score"},
        yaxis={"autorange": "reversed"},
        margin={"l": 20, "r": 10, "t": 20, "b": 40},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.55)",
        legend={"orientation": "h", "y": 1.12},
    )
    return figure


def tradeoff_chart(results: pd.DataFrame, mode: RecommendationMode) -> go.Figure | None:
    priced = results.dropna(subset=["relative_price"])
    if priced.empty:
        return None
    y_column = "contrast_score" if mode is RecommendationMode.MAXIMUM_OTHERNESS else "similarity_score"
    y_title = "Cultural contrast" if mode is RecommendationMode.MAXIMUM_OTHERNESS else "Cultural similarity"
    figure = go.Figure(
        go.Scatter(
            x=priced["relative_price"],
            y=priced[y_column],
            text=priced["country"],
            customdata=priced[["distance_km", "ranking_score"]].to_numpy(),
            mode="markers+text",
            textposition="top center",
            marker={
                "size": np.clip(24 - priced["distance_km"] / 400, 8, 22),
                "color": priced["ranking_score"],
                "colorscale": [[0, "#E8D7C0"], [1, "#D96C3B"]],
                "line": {"color": "white", "width": 1},
                "showscale": True,
                "colorbar": {
                    "title": {"text": "Recommendation<br>score"},
                    "thickness": 14,
                    "len": 0.65,
                    "x": 1.02,
                },
            },
            hovertemplate=(
                "<b>%{text}</b><br>Price vs home: %{x:.0f}%"
                f"<br>{y_title}: %{{y:.0f}}"
                "<br>Distance: %{customdata[0]:,.0f} km"
                "<br>Recommendation score: %{customdata[1]:.0f}<extra></extra>"
            ),
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            marker={"size": 20, "color": "#9B9B9B", "line": {"color": "white", "width": 1}},
            name="Closer to home",
            hoverinfo="skip",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            marker={"size": 9, "color": "#9B9B9B", "line": {"color": "white", "width": 1}},
            name="Farther from home",
            hoverinfo="skip",
        )
    )
    figure.add_vline(x=100, line_dash="dot", line_color="#406B5B")
    figure.update_layout(
        height=420,
        xaxis_title="Price level relative to home (home = 100%)",
        yaxis_title=y_title,
        yaxis_range=[0, 105],
        margin={"l": 20, "r": 15, "t": 15, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.55)",
        legend={
            "title": {"text": "Bubble size = distance"},
            "orientation": "h",
            "y": 1.18,
            "x": 0,
        },
    )
    return figure


countries, geojson, provenance = app_data()
country_names = countries.sort_values("country")["country"].tolist()
name_to_iso3 = dict(zip(countries["country"], countries["iso3"]))

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; max-width: 1450px;}
    .hero {padding: .8rem 0 1rem;}
    .hero h1 {font-size: 2.75rem; letter-spacing: -.04em; margin-bottom: .25rem;}
    .hero p {font-size: 1.08rem; color: #516159; max-width: 760px;}
    .result-card {background: rgba(255,255,255,.76); border: 1px solid #e8dfd2;
      border-radius: 14px; padding: 1rem 1.1rem; min-height: 164px; box-shadow: 0 5px 16px rgba(50,45,35,.06);}
    .result-rank {font-size: .78rem; color: #8b6d5b; text-transform: uppercase; letter-spacing: .08em;}
    .result-name {font-size: 1.35rem; font-weight: 700; margin: .15rem 0 .45rem;}
    .result-score {font-size: 1.8rem; font-weight: 750; color: #D96C3B;}
    .result-meta {font-size: .87rem; color: #58645e; margin-top: .35rem;}
    </style>
    <div class="hero">
      <h1>🧭 Cultural Traveler</h1>
      <p>Find a culturally surprising—or reassuringly familiar—trip closer to home.
      Recommendations combine national culture profiles, capital-to-capital distance,
      and optional price-level comparisons.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Shape your trip")
    mode_label = st.radio("What are you looking for?", list(MODE_LABELS))
    mode = MODE_LABELS[mode_label]
    st.caption(MODE_HELP[mode])

    default_home = country_names.index("Czechia") if "Czechia" in country_names else 0
    home_name = st.selectbox("Home country", country_names, index=default_home)
    home_iso3 = name_to_iso3[home_name]
    home = country_row(countries, home_iso3)

    target = None
    target_iso3 = None
    if mode is RecommendationMode.CULTURAL_TWIN:
        target_options = [name for name in country_names if name != home_name]
        default_target = target_options.index("Japan") if "Japan" in target_options else 0
        target_name = st.selectbox(
            "Culture you want to experience", target_options, index=default_target
        )
        target_iso3 = name_to_iso3[target_name]
        target = country_row(countries, target_iso3)

    radius_km = st.slider(
        "Search radius from your capital",
        min_value=250,
        max_value=10_000,
        value=2_000,
        step=250,
        format="%d km",
    )
    home_has_price = pd.notna(home["price_level"])
    cost_label = st.selectbox(
        "How much should local prices matter?",
        list(COST_LABELS),
        index=1 if home_has_price else 0,
        disabled=not home_has_price,
        help="The comparison covers broad household prices, not airfare or a trip quote.",
    )
    cost_preference = COST_LABELS[cost_label] if home_has_price else CostPreference.IGNORE
    if not home_has_price:
        st.caption("Price preferences are unavailable because your home has no price-level data.")

    with st.expander("What matters culturally?", expanded=False):
        st.caption("All dimensions count equally by default.")
        weights = {}
        for dimension in DIMENSIONS:
            choice = st.select_slider(
                DIMENSION_LABELS[dimension],
                options=list(WEIGHT_LABELS),
                value="Standard",
                key=f"weight_{dimension}",
            )
            weights[dimension] = WEIGHT_LABELS[choice]

request = RecommendationRequest(
    mode=mode,
    home_iso3=home_iso3,
    target_iso3=target_iso3,
    radius_km=radius_km,
    cost_preference=cost_preference,
    dimension_weights=weights,
    limit=len(countries),
)
eligible = recommend(countries, request)
results = eligible.head(10).copy()
target_distance_km = (
    haversine_km(
        float(home["capital_lat"]),
        float(home["capital_lon"]),
        float(target["capital_lat"]),
        float(target["capital_lon"]),
    )
    if target is not None
    else None
)
effective_radius_km = min(float(radius_km), target_distance_km) if target_distance_km else radius_km

st.subheader("Your search area")
st.plotly_chart(
    build_map(countries, geojson, eligible, home, effective_radius_km, target),
    width="stretch",
    config={"displayModeBar": False, "scrollZoom": False},
)
st.caption(
    "The dotted circle is a capital-to-capital search radius. It is a rough travel-distance "
    "and environmental proxy—not a route or carbon-emissions estimate."
)
if target_distance_km is not None:
    st.caption(
        f"Cultural-twin candidates must also be closer to {home_name} than "
        f"{target['country']} is ({target_distance_km:,.0f} km). "
        f"The effective maximum candidate distance is {effective_radius_km:,.0f} km."
    )

if results.empty:
    if mode is RecommendationMode.CULTURAL_TWIN:
        st.warning(
            "No culturally comparable country is both inside your selected radius "
            "and closer to home than the target. Try choosing a more distant cultural "
            "target, increasing the radius if it is currently smaller than the target "
            "distance, or changing the dimension priorities."
        )
    else:
        st.warning(
            "No culturally comparable countries were found inside this radius. "
            "Try increasing the search radius or choosing a different home country."
        )
    st.stop()

if len(results) < 5:
    st.info(
        f"Only {len(results)} comparable destination{'s' if len(results) != 1 else ''} "
        "fit this radius. Increase it to broaden the choice."
    )

st.subheader("Best matches")
card_columns = st.columns(min(3, len(results)))
score_name = "Contrast" if mode is RecommendationMode.MAXIMUM_OTHERNESS else "Similarity"
for index, (_, row) in enumerate(results.head(3).iterrows()):
    with card_columns[index]:
        st.markdown(
            f"""
            <div class="result-card">
              <div class="result-rank">Recommendation #{index + 1}</div>
              <div class="result-name">{row['country']}</div>
              <div><span class="result-score">{row['ranking_score']:.0f}</span> / 100 overall</div>
              <div class="result-meta">{score_name}: {row['cultural_objective']:.0f} ·
              {row['distance_km']:,.0f} km<br>{price_phrase(row['relative_price'])}{price_year_phrase(row)} ·
              Culture data {int(row['coverage'])}/6</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

table = results[
    [
        "country",
        "ranking_score",
        "cultural_objective",
        "distance_km",
        "relative_price",
        "price_year",
        "coverage",
    ]
].copy()
table.insert(0, "Rank", range(1, len(table) + 1))
table = table.rename(
    columns={
        "country": "Country",
        "ranking_score": "Overall",
        "cultural_objective": score_name,
        "distance_km": "Distance (km)",
        "relative_price": "Price vs home (%)",
        "price_year": "Price data year",
        "coverage": "Culture data",
    }
)
table["Culture data"] = table["Culture data"].map(lambda value: f"{int(value)}/6")
st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    column_config={
        "Overall": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
        score_name: st.column_config.NumberColumn(format="%.0f"),
        "Distance (km)": st.column_config.NumberColumn(format="%.0f"),
        "Price vs home (%)": st.column_config.NumberColumn(format="%.0f"),
        "Price data year": st.column_config.NumberColumn(format="%d"),
    },
)

reference = target if mode is RecommendationMode.CULTURAL_TWIN else home
left, right = st.columns([1.15, 1])
with left:
    st.subheader("Cultural profiles")
    st.plotly_chart(
        profile_chart(reference, results),
        width="stretch",
        config={"displayModeBar": False},
    )
with right:
    st.subheader("Culture and price trade-off")
    tradeoff = tradeoff_chart(results, mode)
    if tradeoff is None:
        st.info("Price-level data are unavailable for these destinations.")
    else:
        st.plotly_chart(
            tradeoff, width="stretch", config={"displayModeBar": False}
        )

with st.expander("How recommendations are calculated"):
    st.markdown(
        """
        Cultural profiles use six Hofstede dimensions on a 0–100 scale. A destination
        needs at least four dimensions shared with the comparison country. The app
        calculates the weighted profile difference and turns it into similarity or
        contrast; missing dimensions are excluded and the remaining weights are
        rebalanced.

        Local prices use the World Bank household-consumption price-level index,
        with the GDP price-level index as fallback. “Prefer cheaper” gives culture
        80% of the overall score and affordability 20%; “Strongly prefer cheaper”
        uses 60% and 40%. Destinations without a price value keep their culture-only
        score.

        In the cultural-twin mode, every recommendation must be strictly closer
        to your home capital than the selected target capital is. The effective
        distance limit is therefore the smaller of your chosen radius and the
        target's distance.

        These are national averages and analytical clues—not predictions about
        individuals, neighborhoods, safety, transport access, or your personal trip cost.
        """
    )

st.divider()
st.caption(
    f"Bundled offline data · Hofstede version {provenance['hofstede']['version']} · "
    f"World Bank price data through {provenance['price_primary']['latest_year_in_bundle']} · "
    f"Natural Earth {provenance['geography']['version']} · Prepared "
    f"{provenance['prepared_on']}. Non-commercial educational use."
)
