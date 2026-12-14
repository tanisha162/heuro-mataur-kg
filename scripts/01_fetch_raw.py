from pathlib import Path
import json
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

LAT = 29.137756
LON = 77.716220
POWER_URL = (
    "https://power.larc.nasa.gov/api/temporal/daily/point"
    "?parameters=T2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN&community=AG"
    f"&longitude={LON}&latitude={LAT}&start=20261001&end=20261031&format=JSON"
)
OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def fetch_json(url: str, destination: Path, timeout: int = 60):
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"status": "verified_live_api", "path": str(destination)}
    except Exception as exc:
        payload = {
            "status": "unavailable_network",
            "url": url,
            "error": f"{type(exc).__name__}: {exc}",
        }
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"status": "unavailable_network", "path": str(destination)}


def fetch_overpass():
    query = f"""
[out:json][timeout:60];
(
  way["highway"](around:3000,{LAT},{LON})["ref"~"NH[- ]?(58|334)",i];
  node["railway"="station"](around:3000,{LAT},{LON});
  way["railway"](around:3000,{LAT},{LON});
  way["waterway"](around:3000,{LAT},{LON});
  relation["waterway"](around:3000,{LAT},{LON});
);
out center tags;
"""
    destination = RAW / "overpass_mataur_raw.json"
    try:
        response = requests.post(
            OVERPASS_URL,
            data=query,
            timeout=90,
            headers={"User-Agent": "Heuro-Mataur-KG/1.0 tanisha162"},
        )
        response.raise_for_status()
        payload = response.json()
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"status": "verified_live_api", "path": str(destination)}
    except Exception as exc:
        payload = {
            "status": "estimated_deterministic_fallback",
            "reason": f"{type(exc).__name__}: {exc}",
            "study_point": {"latitude": LAT, "longitude": LON},
            "radius_m": 3000,
            "requested_features": [
                {"name": "NH-58 / NH-334", "status": "reference_only"},
                {"name": "Daurala Railway Station (DRLA)", "status": "reference_only"},
                {"name": "Mataur Canal / Daurala Distributary", "status": "reference_only"},
            ],
            "provenance": {
                "coordinates": "pre_verified_brief",
                "geometry_status": "point_only_no_claimed_feature_geometry",
            },
        }
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"status": "estimated_deterministic_fallback", "path": str(destination)}


def main():
    power_result = fetch_json(
        POWER_URL,
        RAW / "nasa_power_mataur_raw.json",
    )
    overpass_result = fetch_overpass()
    manifest = {
        "power": power_result,
        "overpass": overpass_result,
        "bhulekh": str(RAW / "bhulekh_798_raw.json"),
        "eo_reference": str(RAW / "eo_reference.json"),
    }
    (RAW / "fetch_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

