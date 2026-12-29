-- Always filter the partition column dt.
SELECT
  event_id,
  event_type,
  occurred_at,
  ship_id,
  port_unlocode,
  reason,
  alternate_unlocode
FROM raw_voyage_events
WHERE dt = '2026-01-01'
LIMIT 20
