#!/usr/bin/env python3
"""ASTRA Eye: Tactical Geospatial Analysis & Offline Map Engine.

Generates self-contained, offline-capable tactical mapping dashboards
from ASTRA SQLite geo_records, emergency incidents, and public feed imports.
"""
import argparse
import base64
import html
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_DEVELOPMENT_SERVICES_DIR = ROOT / "applications" / "astra-services"
SERVICES_DIR = Path(os.getenv("ASTRA_SERVICES_DIR", _DEVELOPMENT_SERVICES_DIR))
ASSET_DIR = Path(os.getenv("ASTRA_ASSET_DIR", ROOT / "assets"))
DEFAULT_BACKGROUND = ASSET_DIR / "nasa_blue_marble_2048.jpg"


def load_background_data_uri(image_path=DEFAULT_BACKGROUND):
    """Return a self-contained image URI for an offline dashboard export."""
    path = Path(image_path)
    if not path.is_file():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def export_geojson(store, actor="read-only-user"):
    records = store.db.execute(
        "SELECT record_id, latitude, longitude, category, description, source, occurred_at, confidence, verification_status FROM geo_records"
    ).fetchall()

    incidents = store.db.execute(
        "SELECT incident_id, title, category, severity, status, latitude, longitude, source, created_at FROM emergency_incidents WHERE latitude IS NOT NULL"
    ).fetchall()

    features = []
    for r in records:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [r["longitude"], r["latitude"]],
            },
            "properties": {
                "id": r["record_id"],
                "type": "geo_record",
                "category": r["category"],
                "description": r["description"],
                "source": r["source"],
                "occurred_at": r["occurred_at"],
                "confidence": r["confidence"],
                "verification_status": r["verification_status"],
            }
        })

    for inc in incidents:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [inc["longitude"], inc["latitude"]],
            },
            "properties": {
                "id": inc["incident_id"],
                "type": "emergency_incident",
                "title": inc["title"],
                "category": inc["category"],
                "severity": inc["severity"],
                "status": inc["status"],
                "source": inc["source"],
                "created_at": inc["created_at"],
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


def generate_offline_html(feature_collection, title="ASTRA Tactical Map", background_data_uri=None):
    serialized_geojson = json.dumps(feature_collection)
    background_data_uri = background_data_uri if background_data_uri is not None else load_background_data_uri()
    map_image = (
        f'<image href="{html.escape(background_data_uri, quote=True)}" '
        'x="0" y="50" width="1000" height="500" preserveAspectRatio="none" opacity="0.58" />'
        if background_data_uri else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      --bg: #0b0f14;
      --panel: #141c24;
      --border: #223243;
      --text: #c5d1de;
      --accent: #00ffaa;
      --warn: #ffaa00;
      --danger: #ff4444;
    }}
    body {{
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }}
    header {{
      background: linear-gradient(90deg, #101c27 0%, var(--panel) 48%, #101c27 100%);
      border-bottom: 1px solid var(--border);
      padding: 10px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      box-shadow: 0 2px 20px rgba(0, 255, 170, 0.08);
    }}
    header h1 {{
      margin: 0;
      font-size: 1.1rem;
      letter-spacing: 1px;
      color: var(--accent);
      text-transform: uppercase;
      text-shadow: 0 0 10px rgba(0, 255, 170, 0.45);
    }}
    .eyebrow {{
      color: #7d90a6;
      font-size: 0.62rem;
      letter-spacing: 0.2em;
      margin-bottom: 3px;
    }}
    #stats {{
      display: flex;
      gap: 18px;
      font-size: 0.72rem;
      color: #7d90a6;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}
    .readout {{
      border-left: 1px solid var(--border);
      padding-left: 12px;
    }}
    .readout strong {{
      color: var(--accent);
      display: block;
      font-size: 0.95rem;
      letter-spacing: 0.04em;
    }}
    #workspace {{
      display: flex;
      flex: 1;
      height: calc(100vh - 50px);
    }}
    #map-canvas {{
      flex: 1;
      background: #06090d;
      position: relative;
      cursor: crosshair;
      isolation: isolate;
    }}
    #map-canvas::after {{
      content: "";
      position: absolute;
      inset: 12px;
      pointer-events: none;
      z-index: 2;
      background:
        linear-gradient(var(--accent), var(--accent)) left top / 28px 1px no-repeat,
        linear-gradient(var(--accent), var(--accent)) left top / 1px 28px no-repeat,
        linear-gradient(var(--accent), var(--accent)) right top / 28px 1px no-repeat,
        linear-gradient(var(--accent), var(--accent)) right top / 1px 28px no-repeat,
        linear-gradient(var(--accent), var(--accent)) left bottom / 28px 1px no-repeat,
        linear-gradient(var(--accent), var(--accent)) left bottom / 1px 28px no-repeat,
        linear-gradient(var(--accent), var(--accent)) right bottom / 28px 1px no-repeat,
        linear-gradient(var(--accent), var(--accent)) right bottom / 1px 28px no-repeat;
      opacity: 0.75;
    }}
    #sidebar {{
      width: 380px;
      background: var(--panel);
      border-left: 1px solid var(--border);
      overflow-y: auto;
      padding: 15px;
      box-shadow: -8px 0 24px rgba(0, 0, 0, 0.24);
    }}
    .item {{
      background: #0f161e;
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      padding: 10px;
      margin-bottom: 10px;
      border-radius: 2px;
      font-size: 0.85rem;
      box-shadow: inset 0 0 18px rgba(0, 255, 170, 0.025);
    }}
    .item.danger {{ border-left-color: var(--danger); }}
    .item.warn {{ border-left-color: var(--warn); }}
    .item h4 {{
      margin: 0 0 5px 0;
      font-size: 0.9rem;
      color: #fff;
    }}
    .meta {{
      color: #7d90a6;
      font-size: 0.75rem;
    }}
    svg {{
      width: 100%;
      height: 100%;
    }}
    .grid-line {{
      stroke: #365267;
      stroke-width: 1;
      opacity: 0.42;
    }}
    .point-record {{
      fill: var(--accent);
      cursor: pointer;
      filter: drop-shadow(0 0 5px var(--accent));
    }}
    .point-danger {{
      fill: var(--danger);
      cursor: pointer;
      filter: drop-shadow(0 0 6px var(--danger));
    }}
  </style>
</head>
<body>
  <header>
    <div>
      <div class="eyebrow">ASTRA EYE / OFFLINE GEOSPATIAL ENGINE</div>
      <h1>{html.escape(title)}</h1>
    </div>
    <div id="stats">
      <div class="readout">Features<strong id="count">0</strong></div>
      <div class="readout">Records<strong id="records-count">0</strong></div>
      <div class="readout">Incidents<strong id="incidents-count">0</strong></div>
    </div>
  </header>
  <div id="workspace">
    <div id="map-canvas">
      <svg id="svg-map" viewBox="0 0 1000 600">
        {map_image}
        <!-- Geographic reference grid over NASA Blue Marble imagery -->
        <rect x="0" y="50" width="1000" height="500" fill="none" stroke="#365267" opacity="0.65" />
        <line x1="0" y1="300" x2="1000" y2="300" class="grid-line" stroke-dasharray="4" />
        <line x1="500" y1="0" x2="500" y2="600" class="grid-line" stroke-dasharray="4" />
        <g id="features-layer"></g>
      </svg>
    </div>
    <div id="sidebar">
      <h3 style="margin-top:0; color:var(--text); font-size:1rem;">Feature Ledger</h3>
      <div id="ledger"></div>
      <p class="meta" style="margin-top: 18px;">Base imagery: NASA Blue Marble (offline embedded copy).</p>
    </div>
  </div>
  <script>
    const geoData = {serialized_geojson};
    const features = geoData.features || [];
    document.getElementById('count').textContent = features.length;
    document.getElementById('records-count').textContent = features.filter(f => f.properties.type === 'geo_record').length;
    document.getElementById('incidents-count').textContent = features.filter(f => f.properties.type === 'emergency_incident').length;

    const layer = document.getElementById('features-layer');
    const ledger = document.getElementById('ledger');

    function lonToX(lon) {{
      return ((lon + 180) / 360) * 1000;
    }}
    function latToY(lat) {{
      return 50 + ((90 - lat) / 180) * 500;
    }}

    features.forEach((f, idx) => {{
      const coords = f.geometry.coordinates;
      const x = lonToX(coords[0]);
      const y = latToY(coords[1]);
      const isIncident = f.properties.type === 'emergency_incident';
      const isExtreme = f.properties.severity === 'high' || f.properties.severity === 'Extreme';

      // SVG circle marker
      const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      circle.setAttribute('cx', x);
      circle.setAttribute('cy', y);
      circle.setAttribute('r', isIncident ? '6' : '4');
      circle.setAttribute('class', isExtreme ? 'point-danger' : 'point-record');
      const titleEl = document.createElementNS('http://www.w3.org/2000/svg', 'title');
      titleEl.textContent = (f.properties.title || f.properties.category || 'Point') + ` [${{coords[1].toFixed(2)}}, ${{coords[0].toFixed(2)}}]`;
      circle.appendChild(titleEl);
      layer.appendChild(circle);

      // Ledger Card
      const card = document.createElement('div');
      card.className = 'item' + (isExtreme ? ' danger' : (isIncident ? ' warn' : ''));
      const heading = f.properties.title || (f.properties.category ? f.properties.category.toUpperCase() : 'FEATURE #' + (idx+1));
      const desc = f.properties.description || f.properties.category || 'N/A';
      const source = f.properties.source || 'Local Store';
      const date = f.properties.occurred_at || f.properties.created_at || '';
      card.innerHTML = `
        <h4>${{heading}}</h4>
        <div>${{desc}}</div>
        <div class="meta">Coords: ${{coords[1].toFixed(3)}}, ${{coords[0].toFixed(3)}} | Source: ${{source}}</div>
        ${{date ? `<div class="meta">Time: ${{date}}</div>` : ''}}
      `;
      ledger.appendChild(card);
    }});
  </script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="ASTRA Eye Tactical Map Engine")
    parser.add_argument("--store", help="Path to ASTRA state directory (default: runtime/store)")
    parser.add_argument("--output", default="tactical_map.html", help="Output HTML file path")
    parser.add_argument("--geojson-out", help="Optional path to dump GeoJSON")
    args = parser.parse_args()

    sys.path.insert(0, str(SERVICES_DIR))
    import astra_services

    default_store = os.getenv("ASTRA_STATE_DIR", str(ROOT / "runtime" / "store"))
    store_dir = Path(args.store) if args.store else Path(default_store)
    store = astra_services.AstraStore(store_dir)
    store.initialize()

    collection = export_geojson(store)
    store.close()

    if args.geojson_out:
        with open(args.geojson_out, "w", encoding="utf-8") as f:
            json.dump(collection, f, indent=2)
        print(f"[+] Exported GeoJSON to {args.geojson_out}")

    html_content = generate_offline_html(collection, background_data_uri=load_background_data_uri())
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"[+] Generated offline tactical map dashboard: {args.output} ({len(collection['features'])} features)")


if __name__ == "__main__":
    main()
