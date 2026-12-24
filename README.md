# Cultural Traveler

Cultural Traveler is a small, fully offline-at-runtime Streamlit app for finding
nearby cultural twins, maximum cultural contrast, or reassuringly familiar
destinations. It combines Hofstede national culture profiles, capital-to-capital
great-circle distance, and optional World Bank price-level comparisons.

## Browser version

[Open Cultural Traveler](https://lstehlik2809.github.io/cultural-traveler/) or open
`docs/index.html` directly from a local checkout. The browser version includes
the 69 country profiles, capital coordinates, prices and country polygons.
Calculations and chart rendering work offline. Select **World** to see a
distant target, or **Fit radius** to return to the search area. The table
opens with the ten best matches, can show and search all candidates and exports
the full ranking to CSV. Hold Ctrl or ⌘ while scrolling to zoom the map.

GitHub Pages serves `main/docs`. The data in `docs/data.js` are a snapshot
of the original CSV and GeoJSON, with Natural Earth 1:110m national borders
as a background. Refresh this snapshot separately if the source files change.
The map uses a local D3 Geo bundle (see `docs/LICENSES.txt`).

## Run Streamlit locally

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

The app reads only the files in `data/`; it makes no runtime network requests.

## Refresh the bundled data

Data preparation is deliberately separate from the deployed app:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/prepare_data.py
pytest
```

The preparation script downloads the official Hofstede 0–100 file, World Bank
price-level indicators, and Natural Earth capital/country files, joins them by
explicit ISO-3 mappings, validates the result, and writes:

- `data/countries.csv`
- `data/countries.geojson`
- `data/provenance.json`

## Method in brief

- Cultural difference is weighted normalized profile distance across at least
  four shared dimensions.
- Similarity is `100 - difference`; maximum-otherness uses the difference itself.
- Capital distance uses the haversine formula.
- Price preference blends affordability with the cultural objective at 20% or
  40%. It is ignored by default, and missing price data leaves the destination
  culture-only.
- Results are national-level analytical clues, not predictions about individuals
  or complete trip-cost estimates.

## Deployment

Push the repository to GitHub and deploy `app.py` on Streamlit Community Cloud.
Pinning in `requirements.txt` keeps cloud builds reproducible. The bundled
runtime data is small and requires no secrets or external services.

This project is intended for non-commercial educational/public-interest use.
Hofstede data and visualizations should be attributed to their source; obtain
permission before any commercial use.
