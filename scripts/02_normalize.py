from pathlib import Path
import json
from datetime import datetime
import math
import re

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
STUDY_LATITUDE = 29.137756
STUDY_LONGITUDE = 77.716220
STUDY_RADIUS_METERS = 3000


def load_json(name: str, default=None):
    path = RAW / name
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_weather(payload):
    result = []
    if not payload or payload.get("status") in {"unavailable_network", "estimated_deterministic_fallback"}:
        return result
    parameters = payload.get("properties", {}).get("parameter", {})
    dates = sorted(set().union(*(set(values.keys()) for values in parameters.values())))
    for date in dates:
        record = {
            "date": datetime.strptime(date, "%Y%m%d").date().isoformat(),
            "temperature_2m_c": parameters.get("T2M", {}).get(date),
            "precipitation_mm": parameters.get("PRECTOTCORR", {}).get(date),
            "solar_radiation_wm2": parameters.get("ALLSKY_SFC_SW_DWN", {}).get(date),
            "status": "verified",
        }
        result.append(record)
    return result


def classify_overpass_element(element):
    tags = element.get("tags", {})
    element_type = element.get("type")
    road_identifier = f"{tags.get('ref', '')} {tags.get('name', '')}"
    if element_type == "node" and tags.get("railway") == "station":
        return "RailwayStation"
    if element_type == "way" and tags.get("railway") == "station":
        return "RailwayStation"
    if element_type == "way" and tags.get("railway"):
        return "RailwayLine"
    if element_type in {"way", "relation"} and tags.get("waterway"):
        return "Waterway"
    if (
        element_type == "way"
        and tags.get("highway")
        and re.search(r"NH[- ]?(58|334)", road_identifier, re.IGNORECASE)
    ):
        return "Road"
    return None


def distance_meters(latitude, longitude):
    earth_radius_meters = 6_371_000
    lat1 = math.radians(STUDY_LATITUDE)
    lat2 = math.radians(latitude)
    delta_lat = lat2 - lat1
    delta_lon = math.radians(longitude - STUDY_LONGITUDE)
    haversine = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )
    return 2 * earth_radius_meters * math.asin(math.sqrt(haversine))


def overpass_status(payload):
    status = payload.get("status")
    if status == "estimated_deterministic_fallback":
        return status
    if status == "unavailable_network":
        return status
    if payload.get("version") == 0.6 and isinstance(payload.get("elements"), list):
        return "verified"
    return "unavailable_network"


def normalize_overpass(payload):
    features = []
    if not payload:
        return features
    if payload.get("status") == "estimated_deterministic_fallback":
        for feature in payload.get("requested_features", []):
            features.append({
                "name": feature["name"],
                "type": "ReferenceFeature",
                "latitude": payload["study_point"]["latitude"],
                "longitude": payload["study_point"]["longitude"],
                "status": "estimated",
                "geometry_status": "no_claimed_feature_geometry",
            })
        return features
    if overpass_status(payload) != "verified":
        return features
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        feature_type = classify_overpass_element(element)
        if feature_type is None:
            continue
        lat = element.get("lat")
        lon = element.get("lon")
        if lat is None or lon is None:
            center = element.get("center")
            if center:
                lat, lon = center.get("lat"), center.get("lon")
        if lat is None or lon is None:
            continue
        if distance_meters(lat, lon) > STUDY_RADIUS_METERS:
            continue
        features.append({
            "osm_id": element.get("id"),
            "osm_type": element.get("type"),
            "name": tags.get("name"),
            "ref": tags.get("ref"),
            "type": feature_type,
            "latitude": lat,
            "longitude": lon,
            "tags": tags,
            "status": "verified",
        })
    return features


def write_json(name, payload):
    (OUT / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main():
    power = load_json("nasa_power_mataur_raw.json", {})
    overpass = load_json("overpass_mataur_raw.json", {})
    fetch_manifest = load_json("fetch_manifest.json", {})
    bhulekh = load_json("bhulekh_798_raw.json", {})
    eo = load_json("eo_reference.json", {})

    location = {
        "state_code": "09",
        "district_code": "138",
        "tehsil_code": "00732",
        "village_code": "118661",
        "village_name": "Mataur",
        "village_name_devanagari": "मटौर",
        "block": "Daurala",
        "latitude": 29.137756,
        "longitude": 77.716220,
        "recorded_area_hectares": 489.94,
        "recorded_area_km2": 4.90,
        "status": "verified",
    }
    parcel_source = bhulekh.get("parcel", {})
    parcel = {
        "khasra": parcel_source.get("khasra", "798"),
        "unique_gata_code": parcel_source.get("unique_gata_code"),
        "village_code": "118661",
        "owner_name": parcel_source.get("owner_name"),
        "owner_names": parcel_source.get("owner_names", []),
        "khata_number": parcel_source.get("khata_number"),
        "parcel_area": parcel_source.get("parcel_area"),
        "parcel_area_unit": parcel_source.get("parcel_area_unit"),
        "record_type": parcel_source.get("record_type"),
        "retrieved_at": parcel_source.get("retrieved_at"),
        "status": parcel_source.get("status", "unavailable_pending_portal"),
    }
    weather = normalize_weather(power)
    infrastructure = normalize_overpass(overpass)
    overpass_source_url = (
        fetch_manifest.get("overpass", {}).get("url")
        or "https://overpass-api.de/api/interpreter"
    )

    provenance = [
        {
            "dataset": "nasa_power",
            "source_url": "https://power.larc.nasa.gov/api/temporal/daily/point",
            "raw_file": "nasa_power_mataur_raw.json",
            "status": "verified" if weather else "unavailable_network",
        },
        {
            "dataset": "openstreetmap_overpass",
            "source_url": overpass_source_url,
            "raw_file": "overpass_mataur_raw.json",
            "status": overpass_status(overpass),
        },
        {
            "dataset": "up_bhulekh_geodashboard",
            "source_url": bhulekh.get("geodashboard_record", {}).get("source_url"),
            "raw_file": "bhulekh_798_raw.json",
            "status": bhulekh.get("geodashboard_record", {}).get("status", "unavailable_network"),
        },
        {
            "dataset": "up_bhulekh_parcel",
            "source_url": parcel_source.get("source_url"),
            "raw_file": "bhulekh_798_raw.json",
            "status": parcel["status"],
        },
        {
            "dataset": "eo_reference",
            "raw_file": "eo_reference.json",
            "status": "reference_metadata",
        },
    ]

    write_json("location.json", location)
    write_json("parcels.json", [parcel])
    write_json("weather.json", weather)
    write_json("infrastructure.json", infrastructure)
    write_json("eo_reference.json", eo)
    write_json("provenance.json", provenance)
    print("Normalized:", {
        "weather_records": len(weather),
        "infrastructure_features": len(infrastructure),
        "pending_parcel_fields": len(bhulekh.get("pending_fields", {})),
    })


if __name__ == "__main__":
    main()
