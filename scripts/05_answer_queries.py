from pathlib import Path
import argparse
from contextlib import contextmanager
import json
import os
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "mataur.sqlite"


@contextmanager
def postgres_connection(psycopg2, db_url):
    conn = psycopg2.connect(db_url)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def query_database(db_path: Path, query_name: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    if query_name == "village":
        rows = conn.execute("SELECT * FROM locations").fetchall()
    elif query_name == "parcel":
        rows = conn.execute("SELECT * FROM parcels").fetchall()
    elif query_name == "weather":
        rows = conn.execute("SELECT * FROM weather ORDER BY date").fetchall()
    elif query_name == "infrastructure":
        rows = conn.execute("SELECT * FROM infrastructure").fetchall()
    elif query_name == "provenance":
        rows = conn.execute("SELECT * FROM provenance").fetchall()
    else:
        conn.close()
        raise SystemExit("Unknown query. Choose village, parcel, weather, infrastructure, or provenance.")
    result = [dict(row) for row in rows]
    if query_name == "parcel":
        for parcel in result:
            parcel["owner_names"] = [
                row["owner_name"]
                for row in conn.execute(
                    """
                    SELECT owner_name FROM parcel_owners
                    WHERE parcel_id = ?
                    ORDER BY ordinal
                    """,
                    (parcel["id"],),
                ).fetchall()
            ]
    conn.close()
    return result


def query_postgres(db_url: str, query_name: str):
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
    except ImportError as exc:
        raise SystemExit(
            "Install project dependencies before using --postgres: "
            "python -m pip install -r requirements.txt"
        ) from exc

    queries = {
        "village": "SELECT * FROM locations ORDER BY village_code",
        "parcel": """
            SELECT p.id, p.village_code, p.khasra, p.owner_name,
                   p.khata_number, p.parcel_area, p.parcel_area_unit,
                   p.unique_gata_code, p.record_type, p.retrieved_at, p.status,
                   COALESCE(
                     array_agg(po.owner_name ORDER BY po.ordinal)
                       FILTER (WHERE po.owner_name IS NOT NULL),
                     ARRAY[]::TEXT[]
                   ) AS owner_names
            FROM parcels p
            LEFT JOIN parcel_owners po ON po.parcel_id = p.id
            GROUP BY p.id
            ORDER BY p.village_code, p.khasra
        """,
        "weather": """
            SELECT id, village_code, observed_date AS date, temperature_2m_c,
                   precipitation_mm, solar_radiation_wm2, status
            FROM weather_observations
            ORDER BY observed_date
        """,
        "infrastructure": """
            SELECT id, osm_id, osm_type, name, ref, feature_type, latitude,
                   longitude, tags_json, status
            FROM infrastructure
            ORDER BY id
        """,
        "provenance": "SELECT * FROM provenance ORDER BY dataset",
    }
    query_names = (
        ("village", "parcel", "weather", "infrastructure", "provenance")
        if query_name == "all"
        else (query_name,)
    )
    output = {}
    with postgres_connection(psycopg2, db_url) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            for name in query_names:
                cursor.execute(queries[name])
                rows = cursor.fetchall()
                output[name] = [
                    {
                        key: value.isoformat() if hasattr(value, "isoformat") else value
                        for key, value in row.items()
                    }
                    for row in rows
                ]
    return output if query_name == "all" else output[query_name]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", default="all",
                        choices=["all", "village", "parcel", "weather", "infrastructure", "provenance"])
    parser.add_argument("--sqlite-db", default=str(DEFAULT_DB))
    parser.add_argument("--postgres", action="store_true")
    args = parser.parse_args()
    if args.postgres:
        db_url = os.getenv("DATABASE_URL")
        if not db_url:
            raise SystemExit("Set DATABASE_URL before using --postgres.")
        output = query_postgres(db_url, args.query)
    else:
        if not Path(args.sqlite_db).exists():
            raise SystemExit("Database not found. Run 02_normalize.py then 03_load_db.py.")
        if args.query == "all":
            output = {name: query_database(Path(args.sqlite_db), name)
                      for name in ("village", "parcel", "weather", "infrastructure", "provenance")}
        else:
            output = query_database(Path(args.sqlite_db), args.query)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
