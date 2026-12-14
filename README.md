# Heuro Data Normalization & Knowledge Graph Challenge

End-to-end, reproducible pipeline for Mataur, District Meerut, Uttar Pradesh.

## Developer

Tanisha Gupta (`gtanisha162@gmail.com`, GitHub: `tanisha162`)

## AI assistance

AI assistance (GitHub Copilot) was used to scaffold and refine parts of the Python
pipeline, ontology, SQL schema, documentation, and to help debug execution issues.
Live source data was fetched from the documented public APIs. Khasra 798's account
holders, Khata number, and area were transcribed from the official public Khatauni
page, which labels the displayed copy uncertified.

## Reproducible setup

```powershell
cd C:\Users\Dell\OneDrive\Desktop\h\heuro-mataur-kg
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run the complete pipeline

```powershell
python scripts\01_fetch_raw.py
python scripts\02_normalize.py
python scripts\03_load_db.py
python scripts\04_build_kg.py
python scripts\05_answer_queries.py all
```

NASA POWER values are fetched live and preserved as raw JSON. The current Overpass
query succeeded through a public mirror and returned 44 raw OSM elements; normalization
retained 37 in-radius road, station, railway-line, and waterway representative points.
The response includes Daurala station (DRLA) and NH334 segments. Its waterways are
tagged as ditches or drains; no named Mataur Canal feature was returned, so none is
asserted. The fetch script tries multiple Overpass endpoints and uses the explicitly
labeled deterministic fallback only if all are unavailable. OSM data © OpenStreetMap
contributors, available under the ODbL. The UP Bhulekh record is labeled an uncertified
public copy. Sixteen recorded account-holder names are modeled separately;
parent/guardian names, addresses, caste, age, Aadhaar, and PAN details are not copied.

## Outputs

- `data/raw/nasa_power_mataur_raw.json`
- `data/raw/overpass_mataur_raw.json`
- `data/raw/bhulekh_798_raw.json`
- `data/raw/eo_reference.json`
- `data/processed/*.json`
- `data/mataur.sqlite`
- `data/processed/mataur_knowledge_graph.ttl`
- `data/processed/mataur_networkx.graphml`
- `data/processed/mataur_knowledge_graph.png`

## SQLite fallback

The default database is SQLite and requires no GIS extension. Coordinates are stored
as latitude/longitude columns and feature geometry is available in the JSON/RDF outputs.

## PostgreSQL + PostGIS

Provision PostgreSQL and run:

```powershell
$env:DATABASE_URL="postgresql://USER:PASSWORD@localhost:5432/DBNAME"
python scripts\03_load_db.py --postgres
```

The loader applies `sql/schema.sql` (including PostGIS extension/table creation) and
loads all normalized datasets in one transaction. The database role must be allowed
to create the PostGIS extension, or an administrator must enable it first.
`sql/schema.sql` also contains the complete canonical PostGIS schema for manual use.

## Query examples

```powershell
python scripts\05_answer_queries.py village
python scripts\05_answer_queries.py parcel
python scripts\05_answer_queries.py weather
python scripts\05_answer_queries.py infrastructure
python scripts\05_answer_queries.py provenance
python scripts\05_answer_queries.py all
```

For PostgreSQL, set `DATABASE_URL` as above and add `--postgres`, for example:

```powershell
python scripts\05_answer_queries.py all --postgres
python scripts\05_answer_queries.py parcel --postgres
```

For custom PostGIS queries, execute `sql/queries.sql` with `psql`.

## Integrity and provenance

- `verified`: live API result or explicitly pre-verified brief value
- `estimated`: geospatial/fallback interpretation, never presented as an official parcel value
- `unavailable_pending_portal`: reserved for official portal fields that remain inaccessible or unextracted; no Khasra 798 fields are currently pending
- `reference_metadata`: source metadata only, no extraction claim

Government portal data is not inferred. The recorded Khatauni page is not a certified
copy and should not be treated as legal proof of ownership.
