-- Always filter the partition column dt. A query without dt can scan every landed day.
SELECT
  ping_id,
  occurred_at,
  ship_id,
  latitude,
  longitude,
  status,
  fuel_t
FROM raw_ais_positions
WHERE dt = '2026-01-01'
LIMIT 20
