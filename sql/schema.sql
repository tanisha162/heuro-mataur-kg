-- PostgreSQL + PostGIS canonical schema.
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    state_code TEXT NOT NULL,
    district_code TEXT NOT NULL,
    tehsil_code TEXT NOT NULL,
    village_code TEXT NOT NULL UNIQUE,
    village_name TEXT NOT NULL,
    village_name_devanagari TEXT,
    block TEXT,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geom geometry(Point,4326),
    area_hectares DOUBLE PRECISION,
    area_km2 DOUBLE PRECISION,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parcels (
    id TEXT PRIMARY KEY,
    village_code TEXT NOT NULL REFERENCES locations(village_code),
    khasra TEXT NOT NULL,
    owner_name TEXT,
    khata_number TEXT,
    parcel_area REAL,
    unique_gata_code TEXT,
    parcel_area_unit TEXT,
    record_type TEXT,
    retrieved_at DATE,
    geom geometry(Polygon,4326),
    status TEXT NOT NULL,
    UNIQUE (village_code, khasra)
);

ALTER TABLE parcels ADD COLUMN IF NOT EXISTS unique_gata_code TEXT;
ALTER TABLE parcels ADD COLUMN IF NOT EXISTS parcel_area_unit TEXT;
ALTER TABLE parcels ADD COLUMN IF NOT EXISTS record_type TEXT;
ALTER TABLE parcels ADD COLUMN IF NOT EXISTS retrieved_at DATE;

CREATE TABLE IF NOT EXISTS parcel_owners (
    id TEXT PRIMARY KEY,
    parcel_id TEXT NOT NULL REFERENCES parcels(id) ON DELETE CASCADE,
    owner_name TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    status TEXT NOT NULL,
    UNIQUE (parcel_id, ordinal)
);

CREATE TABLE IF NOT EXISTS infrastructure (
    id TEXT PRIMARY KEY,
    osm_id TEXT,
    osm_type TEXT,
    name TEXT,
    ref TEXT,
    feature_type TEXT NOT NULL,
    geom geometry(Point,4326),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    tags_json JSONB,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weather_observations (
    id TEXT PRIMARY KEY,
    village_code TEXT NOT NULL REFERENCES locations(village_code),
    observed_date DATE NOT NULL,
    temperature_2m_c DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    solar_radiation_wm2 DOUBLE PRECISION,
    status TEXT NOT NULL,
    UNIQUE (village_code, observed_date)
);

CREATE TABLE IF NOT EXISTS eo_sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    role TEXT,
    ingestion_status TEXT NOT NULL,
    data_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS provenance (
    id TEXT PRIMARY KEY,
    dataset TEXT NOT NULL,
    source_url TEXT,
    raw_file TEXT NOT NULL,
    status TEXT NOT NULL,
    fetched_at TIMESTAMPTZ
);

INSERT INTO locations (
    id, state_code, district_code, tehsil_code, village_code, village_name,
    village_name_devanagari, block, latitude, longitude, geom,
    area_hectares, area_km2, status
) VALUES (
    'loc-mataur', '09', '138', '00732', '118661', 'Mataur',
    'मटौर', 'Daurala', 29.137756, 77.716220,
    ST_SetSRID(ST_MakePoint(77.716220, 29.137756), 4326),
    489.94, 4.90, 'verified'
) ON CONFLICT (id) DO NOTHING;

CREATE INDEX IF NOT EXISTS idx_locations_geom ON locations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_parcels_geom ON parcels USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_parcel_owners_parcel ON parcel_owners (parcel_id);
CREATE INDEX IF NOT EXISTS idx_infrastructure_geom ON infrastructure USING GIST (geom);

