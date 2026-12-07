"""Build compact, WGS84 map layers and seed tables from official boundary data.

Sources:
  - LGD state/district boundaries via Bharatlas (derived from Government of India LGD).
  - National Dam Safety Authority dam inventory via NWDP.
"""

import csv
import json
import math
import re
from pathlib import Path

import ijson
from shapely.geometry import mapping, shape
from shapely.validation import make_valid

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "boundaries"
OUT = ROOT / "data" / "geojson"
PROC = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
PROC.mkdir(parents=True, exist_ok=True)

UT_NAMES = {
    "ANDAMAN AND NICOBAR ISLANDS",
    "CHANDIGARH",
    "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DELHI",
    "JAMMU AND KASHMIR",
    "LADAKH",
    "LAKSHADWEEP",
    "PUDUCHERRY",
}


def round_coords(obj, ndigits=5):
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, (list, tuple)):
        return [round_coords(v, ndigits) for v in obj]
    if isinstance(obj, dict):
        return {k: round_coords(v, ndigits) for k, v in obj.items()}
    return obj


def simplify_geometry(geom, tolerance):
    if geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = make_valid(geom)
    simplified = geom.simplify(tolerance, preserve_topology=True)
    if simplified.is_empty:
        simplified = geom
    return simplified


def build_states():
    features = []
    rows = []
    with open(RAW / "LGD_States.geojson", "rb") as fh:
        for feat in ijson.items(fh, "features.item"):
            props = feat.get("properties", {})
            name = (props.get("STNAME") or props.get("Remarks") or "").strip().title()
            code = props.get("State_LGD") or props.get("STCODE11")
            if not name or code is None:
                continue
            geom = simplify_geometry(shape(feat["geometry"]), 0.02)
            features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "lgd_code": int(code),
                        "name": name,
                        "type": "Union Territory" if name.upper() in UT_NAMES else "State",
                    },
                    "geometry": round_coords(mapping(geom)),
                }
            )
            rows.append({"lgd_code": int(code), "name": name, "type": features[-1]["properties"]["type"]})
    with open(OUT / "states_simplified.geojson", "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": features}, fh, separators=(",", ":"))
    with open(PROC / "states.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["lgd_code", "name", "type"])
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["lgd_code"]))
    print("states", len(features))


def build_districts():
    mh_features = []
    rows = []
    with open(RAW / "LGD_Districts.geojson", "rb") as fh:
        for feat in ijson.items(fh, "features.item"):
            props = feat.get("properties", {})
            state_lgd = props.get("state_lgd")
            if state_lgd is None:
                continue
            name = (props.get("dtname") or props.get("Dist") or "").strip().title()
            code = props.get("dist_lgd")
            if not name or code is None:
                continue
            state_name = (props.get("stname") or "").strip().title()
            row = {
                "lgd_code": int(code),
                "name": name,
                "state_lgd": int(state_lgd),
                "state_name": state_name,
                "centroid_lat": "",
                "centroid_lon": "",
            }
            if int(state_lgd) == 27:
                geom = shape(feat["geometry"])
                if not geom.is_valid:
                    geom = make_valid(geom)
                point = geom.representative_point()
                row["centroid_lat"] = round(point.y, 5)
                row["centroid_lon"] = round(point.x, 5)
                simplified = simplify_geometry(geom, 0.004)
                mh_features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "lgd_code": int(code),
                            "name": name,
                            "state_lgd": 27,
                            "state_name": "Maharashtra",
                            "centroid_lat": row["centroid_lat"],
                            "centroid_lon": row["centroid_lon"],
                        },
                        "geometry": round_coords(mapping(simplified)),
                    }
                )
            rows.append(row)
    with open(OUT / "districts_maharashtra.geojson", "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": mh_features}, fh, separators=(",", ":"))
    with open(PROC / "districts.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["lgd_code", "name", "state_lgd", "state_name", "centroid_lat", "centroid_lon"]
        )
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["state_lgd"], r["lgd_code"])))
    print("districts", len(rows), "maharashtra", len(mh_features))


DMS_RE = re.compile(
    r"""(?P<deg>\d+)\s*[^\d]+\s*(?P<min>\d+)\s*[^\d]+\s*(?P<sec>[\d.]+)\s*[^\d]*?(?P<hemi>[NSEW])""",
    re.IGNORECASE,
)


def dms_to_decimal(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("\u00b0", " ").replace("\u2032", " ").replace("'", " ")
    match = DMS_RE.search(text)
    if not match:
        try:
            return float(text)
        except ValueError:
            return None
    deg = float(match.group("deg"))
    minutes = float(match.group("min"))
    seconds = float(match.group("sec"))
    decimal = deg + minutes / 60.0 + seconds / 3600.0
    if match.group("hemi").upper() in {"S", "W"}:
        decimal = -decimal
    return round(decimal, 6)


def build_dams():
    with open(RAW / "dam.geojson", encoding="utf-8") as fh:
        data = json.load(fh)
    features = []
    rows = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        state = (props.get("state") or "").strip()
        if "maharashtra" not in state.lower():
            continue
        lat = dms_to_decimal(props.get("latitude"))
        lon = dms_to_decimal(props.get("longitude"))
        if lat is None or lon is None or not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            continue
        name = (props.get("dm_name") or "").strip()
        if not name:
            continue
        district = (props.get("district") or "").strip().title() or None
        gross = props.get("gs_st_cap")
        try:
            gross = float(gross) if gross is not None else None
        except (TypeError, ValueError):
            gross = None
        row = {
            "dam_pic": props.get("PIC"),
            "name": name,
            "district": district,
            "river": props.get("river"),
            "purpose": props.get("purpose"),
            "gross_capacity_mcm": gross,
            "latitude": lat,
            "longitude": lon,
        }
        rows.append(row)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "dam_pic": row["dam_pic"],
                    "name": name,
                    "district": district,
                    "river": row["river"],
                    "purpose": row["purpose"],
                    "gross_capacity_mcm": gross,
                    "latitude": lat,
                    "longitude": lon,
                },
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
            }
        )
    with open(OUT / "dams_maharashtra.geojson", "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": features}, fh, separators=(",", ":"))
    with open(PROC / "dams_maharashtra.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else [])
        writer.writeheader()
        writer.writerows(rows)
    print("maharashtra dams", len(rows))


if __name__ == "__main__":
    build_states()
    build_districts()
    build_dams()
    for path in sorted(OUT.glob("*.geojson")):
        print(path.name, f"{path.stat().st_size / 1024:.0f} KB")
