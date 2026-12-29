-- Reference ports. This table is not partitioned.
-- An empty prefix returns zero rows until data is landed.
SELECT
  unlocode,
  name,
  country_iso2,
  latitude,
  longitude,
  container,
  bulk,
  tanker
FROM raw_ports
LIMIT 20
