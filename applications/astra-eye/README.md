# ASTRA Eye

ASTRA Eye is an offline-first geospatial intelligence and tactical mapping module.

## Capabilities

- Queries the local SQLite `geo_records` and `emergency_incidents` tables.
- Exports standards-compliant GeoJSON FeatureCollections.
- Generates fully self-contained offline HTML/SVG dashboards with zero external CDN dependencies.
- Visualizes incident severity, coordinates, and provenance metadata.

## Usage

```bash
python applications/astra-eye/astra_eye.py --output runtime/tactical_map.html
```

