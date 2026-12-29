-- Always filter the partition column dt.
SELECT
  chokepoint,
  status,
  occurred_at,
  detour
FROM raw_chokepoint_status
WHERE dt = '2026-01-01'
LIMIT 20
