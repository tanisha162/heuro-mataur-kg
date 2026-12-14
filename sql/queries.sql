-- Canonical village hierarchy
SELECT village_code, village_name, district_code, tehsil_code,
       latitude, longitude, area_hectares, area_km2, status
FROM locations
WHERE village_code = '118661';

-- Parcel and recorded account holders
SELECT p.khasra, p.unique_gata_code, p.khata_number, p.parcel_area,
       p.parcel_area_unit, p.record_type, p.retrieved_at, p.status,
       array_agg(po.owner_name ORDER BY po.ordinal)
         FILTER (WHERE po.owner_name IS NOT NULL) AS owner_names
FROM parcels p
LEFT JOIN parcel_owners po ON po.parcel_id = p.id
WHERE p.village_code = '118661'
GROUP BY p.id;

-- PostGIS nearby features within 3 km
SELECT name, ref, feature_type, status,
       ST_Distance(
         geom::geography,
         ST_SetSRID(ST_MakePoint(77.716220, 29.137756), 4326)::geography
       ) AS distance_meters
FROM infrastructure
WHERE geom IS NOT NULL
  AND ST_DWithin(
    geom::geography,
    ST_SetSRID(ST_MakePoint(77.716220, 29.137756), 4326)::geography,
    3000
  )
ORDER BY distance_meters;

-- Weather by date
SELECT observed_date, temperature_2m_c, precipitation_mm,
       solar_radiation_wm2, status
FROM weather_observations
WHERE village_code = '118661'
ORDER BY observed_date;

-- Provenance for every dataset
SELECT dataset, source_url, raw_file, status, fetched_at
FROM provenance
ORDER BY dataset;
