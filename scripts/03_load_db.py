from pathlib import Path
import argparse
from contextlib import contextmanager
import json
import os
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DEFAULT_DB = ROOT / "data" / "mataur.sqlite"

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS locations (
  id TEXT PRIMARY KEY, state_code TEXT, district_code TEXT, tehsil_code TEXT,
  village_code TEXT UNIQUE, village_name TEXT, village_name_devanagari TEXT,
  block TEXT, latitude REAL, longitude REAL, area_hectares REAL,
  area_km2 REAL, status TEXT
);
CREATE TABLE IF NOT EXISTS parcels (
  id TEXT PRIMARY KEY, village_code TEXT, khasra TEXT, owner_name TEXT,
  khata_number TEXT, parcel_area REAL, status TEXT,
  unique_gata_code TEXT, parcel_area_unit TEXT, record_type TEXT, retrieved_at TEXT
);
CREATE TABLE IF NOT EXISTS parcel_owners (
  id TEXT PRIMARY KEY,
  parcel_id TEXT NOT NULL REFERENCES parcels(id) ON DELETE CASCADE,
  owner_name TEXT NOT NULL,
  ordinal INTEGER NOT NULL,
  status TEXT NOT NULL,
  UNIQUE (parcel_id, ordinal)
);
CREATE TABLE IF NOT EXISTS infrastructure (
  id TEXT PRIMARY KEY, osm_id TEXT, osm_type TEXT, name TEXT, ref TEXT,
  feature_type TEXT, latitude REAL, longitude REAL, tags_json TEXT, status TEXT
);
CREATE TABLE IF NOT EXISTS weather (
  id TEXT PRIMARY KEY, date TEXT, temperature_2m_c REAL,
  precipitation_mm REAL, solar_radiation_wm2 REAL, status TEXT
);
CREATE TABLE IF NOT EXISTS eo_sources (
  id TEXT PRIMARY KEY, name TEXT, url TEXT, role TEXT,
  ingestion_status TEXT, data_status TEXT
);
CREATE TABLE IF NOT EXISTS provenance (
  id TEXT PRIMARY KEY, dataset TEXT, source_url TEXT, raw_file TEXT, status TEXT
);
"""


def load_json(name):
    return json.loads((PROCESSED / name).read_text(encoding="utf-8"))


@contextmanager
def postgres_connection(psycopg2, db_url):
    conn = psycopg2.connect(db_url)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def load_sqlite(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SQLITE_SCHEMA)
    parcel_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(parcels)").fetchall()
    }
    for column in ("unique_gata_code", "parcel_area_unit", "record_type", "retrieved_at"):
        if column not in parcel_columns:
            conn.execute(f"ALTER TABLE parcels ADD COLUMN {column} TEXT")
    conn.execute("DELETE FROM provenance")
    conn.execute("DELETE FROM eo_sources")
    conn.execute("DELETE FROM weather")
    conn.execute("DELETE FROM infrastructure")
    conn.execute("DELETE FROM parcel_owners")
    conn.execute("DELETE FROM parcels")
    conn.execute("DELETE FROM locations")

    location = load_json("location.json")
    conn.execute(
        "INSERT INTO locations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "loc-mataur", location["state_code"], location["district_code"],
            location["tehsil_code"], location["village_code"], location["village_name"],
            location["village_name_devanagari"], location["block"], location["latitude"],
            location["longitude"], location["recorded_area_hectares"],
            location["recorded_area_km2"], location["status"],
        ),
    )
    for index, parcel in enumerate(load_json("parcels.json")):
        parcel_id = f"parcel-{parcel['khasra'] or index}"
        conn.execute(
            """
            INSERT INTO parcels (
                id, village_code, khasra, owner_name, khata_number,
                parcel_area, status, unique_gata_code, parcel_area_unit,
                record_type, retrieved_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                parcel_id, parcel["village_code"], parcel["khasra"],
                parcel["owner_name"], parcel["khata_number"],
                parcel["parcel_area"], parcel["status"],
                parcel.get("unique_gata_code"), parcel.get("parcel_area_unit"),
                parcel.get("record_type"), parcel.get("retrieved_at"),
            ),
        )
        for owner_index, owner_name in enumerate(parcel.get("owner_names", []), start=1):
            conn.execute(
                """
                INSERT INTO parcel_owners (id, parcel_id, owner_name, ordinal, status)
                VALUES (?,?,?,?,?)
                """,
                (
                    f"{parcel_id}-owner-{owner_index}", parcel_id, owner_name,
                    owner_index, parcel["status"],
                ),
            )
    for index, item in enumerate(load_json("infrastructure.json")):
        conn.execute(
            "INSERT INTO infrastructure VALUES (?,?,?,?,?,?,?,?,?,?)",
            (f"infra-{index}", str(item.get("osm_id")) if item.get("osm_id") is not None else None,
             item.get("osm_type"), item.get("name"), item.get("ref"), item["type"],
             item.get("latitude"), item.get("longitude"), json.dumps(item.get("tags", {})),
             item["status"]),
        )
    for index, item in enumerate(load_json("weather.json")):
        conn.execute(
            "INSERT INTO weather VALUES (?,?,?,?,?,?)",
            (f"weather-{index}", item["date"], item["temperature_2m_c"],
             item["precipitation_mm"], item["solar_radiation_wm2"], item["status"]),
        )
    eo = load_json("eo_reference.json")
    for index, source in enumerate(eo.get("sources", [])):
        conn.execute(
            "INSERT INTO eo_sources VALUES (?,?,?,?,?,?)",
            (f"eo-{index}", source["name"], source["url"], source["role"],
             source["ingestion_status"], source["data_status"]),
        )
    for index, item in enumerate(load_json("provenance.json")):
        conn.execute(
            "INSERT INTO provenance VALUES (?,?,?,?,?)",
            (f"prov-{index}", item["dataset"], item.get("source_url"),
             item["raw_file"], item["status"]),
        )
    conn.commit()
    counts = {
        "weather_records": conn.execute("SELECT COUNT(*) FROM weather").fetchone()[0],
        "parcels": conn.execute("SELECT COUNT(*) FROM parcels").fetchone()[0],
        "parcel_owners": conn.execute("SELECT COUNT(*) FROM parcel_owners").fetchone()[0],
        "infrastructure_features": conn.execute("SELECT COUNT(*) FROM infrastructure").fetchone()[0],
    }
    conn.close()
    return db_path, counts


def load_postgres(db_url):
    try:
        import psycopg2
        from psycopg2.extras import Json
    except ImportError as exc:
        raise SystemExit(
            "Install project dependencies before using --postgres: "
            "python -m pip install -r requirements.txt"
        ) from exc

    location = load_json("location.json")
    parcels = load_json("parcels.json")
    infrastructure = load_json("infrastructure.json")
    weather = load_json("weather.json")
    eo = load_json("eo_reference.json")
    provenance = load_json("provenance.json")
    schema = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")

    with postgres_connection(psycopg2, db_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute(schema)

            cursor.execute(
                """
                INSERT INTO locations (
                    id, state_code, district_code, tehsil_code, village_code,
                    village_name, village_name_devanagari, block, latitude,
                    longitude, geom, area_hectares, area_km2, status
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s, %s
                )
                ON CONFLICT (village_code) DO UPDATE SET
                    state_code = EXCLUDED.state_code,
                    district_code = EXCLUDED.district_code,
                    tehsil_code = EXCLUDED.tehsil_code,
                    village_name = EXCLUDED.village_name,
                    village_name_devanagari = EXCLUDED.village_name_devanagari,
                    block = EXCLUDED.block,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude,
                    geom = EXCLUDED.geom,
                    area_hectares = EXCLUDED.area_hectares,
                    area_km2 = EXCLUDED.area_km2,
                    status = EXCLUDED.status
                """,
                (
                    "loc-mataur", location["state_code"], location["district_code"],
                    location["tehsil_code"], location["village_code"],
                    location["village_name"], location["village_name_devanagari"],
                    location["block"], location["latitude"], location["longitude"],
                    location["longitude"], location["latitude"],
                    location["recorded_area_hectares"], location["recorded_area_km2"],
                    location["status"],
                ),
            )

            cursor.execute("DELETE FROM infrastructure")
            cursor.execute("DELETE FROM weather_observations")
            cursor.execute("DELETE FROM parcels WHERE village_code = %s", (location["village_code"],))
            cursor.execute("DELETE FROM eo_sources")
            cursor.execute("DELETE FROM provenance")

            for index, parcel in enumerate(parcels):
                cursor.execute(
                    """
                    INSERT INTO parcels (
                        id, village_code, khasra, owner_name, khata_number,
                        parcel_area, status, unique_gata_code, parcel_area_unit,
                        record_type, retrieved_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (village_code, khasra) DO UPDATE SET
                        owner_name = EXCLUDED.owner_name,
                        khata_number = EXCLUDED.khata_number,
                        parcel_area = EXCLUDED.parcel_area,
                        status = EXCLUDED.status,
                        unique_gata_code = EXCLUDED.unique_gata_code,
                        parcel_area_unit = EXCLUDED.parcel_area_unit,
                        record_type = EXCLUDED.record_type,
                        retrieved_at = EXCLUDED.retrieved_at
                    """,
                    (
                        f"parcel-{parcel['khasra'] or index}",
                        parcel["village_code"],
                        parcel["khasra"],
                        parcel["owner_name"],
                        parcel["khata_number"],
                        parcel["parcel_area"],
                        parcel["status"],
                        parcel.get("unique_gata_code"),
                        parcel.get("parcel_area_unit"),
                        parcel.get("record_type"),
                        parcel.get("retrieved_at"),
                    ),
                )
                parcel_id = f"parcel-{parcel['khasra'] or index}"
                for owner_index, owner_name in enumerate(parcel.get("owner_names", []), start=1):
                    cursor.execute(
                        """
                        INSERT INTO parcel_owners (
                            id, parcel_id, owner_name, ordinal, status
                        ) VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            f"{parcel_id}-owner-{owner_index}",
                            parcel_id,
                            owner_name,
                            owner_index,
                            parcel["status"],
                        ),
                    )

            for index, item in enumerate(infrastructure):
                latitude = item.get("latitude")
                longitude = item.get("longitude")
                geom_sql = (
                    "ST_SetSRID(ST_MakePoint(%s, %s), 4326)"
                    if latitude is not None and longitude is not None
                    else "NULL"
                )
                parameters = [
                    f"osm-{item['osm_type']}-{item['osm_id']}"
                    if item.get("osm_type") is not None and item.get("osm_id") is not None
                    else f"infra-{index}",
                    str(item["osm_id"]) if item.get("osm_id") is not None else None,
                    item.get("osm_type"),
                    item.get("name"),
                    item.get("ref"),
                    item["type"],
                ]
                if latitude is not None and longitude is not None:
                    parameters.extend((longitude, latitude))
                parameters.extend(
                    (
                        latitude,
                        longitude,
                        Json(item.get("tags", {})),
                        item["status"],
                    )
                )
                cursor.execute(
                    f"""
                    INSERT INTO infrastructure (
                        id, osm_id, osm_type, name, ref, feature_type, geom,
                        latitude, longitude, tags_json, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, {geom_sql}, %s, %s, %s, %s)
                    """,
                    tuple(parameters),
                )

            for item in weather:
                cursor.execute(
                    """
                    INSERT INTO weather_observations (
                        id, village_code, observed_date, temperature_2m_c,
                        precipitation_mm, solar_radiation_wm2, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (village_code, observed_date) DO UPDATE SET
                        temperature_2m_c = EXCLUDED.temperature_2m_c,
                        precipitation_mm = EXCLUDED.precipitation_mm,
                        solar_radiation_wm2 = EXCLUDED.solar_radiation_wm2,
                        status = EXCLUDED.status
                    """,
                    (
                        f"weather-{item['date']}",
                        location["village_code"],
                        item["date"],
                        item["temperature_2m_c"],
                        item["precipitation_mm"],
                        item["solar_radiation_wm2"],
                        item["status"],
                    ),
                )

            for index, source in enumerate(eo.get("sources", [])):
                cursor.execute(
                    """
                    INSERT INTO eo_sources (
                        id, name, url, role, ingestion_status, data_status
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        f"eo-{index}", source["name"], source["url"], source["role"],
                        source["ingestion_status"], source["data_status"],
                    ),
                )

            for index, item in enumerate(provenance):
                cursor.execute(
                    """
                    INSERT INTO provenance (
                        id, dataset, source_url, raw_file, status
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        f"prov-{index}", item["dataset"], item.get("source_url"),
                        item["raw_file"], item["status"],
                    ),
                )

            counts = {}
            for table, count_query in (
                ("locations", "SELECT COUNT(*) FROM locations WHERE village_code = %s"),
                ("parcels", "SELECT COUNT(*) FROM parcels WHERE village_code = %s"),
                ("parcel_owners", """
                    SELECT COUNT(*) FROM parcel_owners
                    WHERE parcel_id IN (SELECT id FROM parcels WHERE village_code = %s)
                """),
                ("infrastructure", "SELECT COUNT(*) FROM infrastructure"),
                ("weather_observations", "SELECT COUNT(*) FROM weather_observations WHERE village_code = %s"),
                ("eo_sources", "SELECT COUNT(*) FROM eo_sources"),
                ("provenance", "SELECT COUNT(*) FROM provenance"),
            ):
                if "%s" in count_query:
                    cursor.execute(count_query, (location["village_code"],))
                else:
                    cursor.execute(count_query)
                counts[table] = cursor.fetchone()[0]

    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--postgres", action="store_true")
    parser.add_argument("--sqlite-db", default=str(DEFAULT_DB))
    args = parser.parse_args()
    if args.postgres:
        db_url = os.getenv("DATABASE_URL")
        if not db_url:
            raise SystemExit("Set DATABASE_URL for PostgreSQL/PostGIS loading")
        counts = load_postgres(db_url)
        print(json.dumps({"database": "PostgreSQL/PostGIS", "loaded": counts}, indent=2))
    else:
        db_path, counts = load_sqlite(args.sqlite_db)
        print(json.dumps({"database": str(db_path), "loaded": counts}, indent=2))


if __name__ == "__main__":
    main()
