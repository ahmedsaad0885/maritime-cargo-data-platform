# Generator

The generator writes a deterministic synthetic history. The same seed produces the same bytes.

## Presets

These presets stay configurable. Ahmed has not confirmed them.

| Scale | Ships | Ports | Days | CI |
| --- | --- | --- | --- | --- |
| small | 12 | 16 | 2 | yes |
| medium | 80 | 50 | 14 | no |
| mega | 5000 | 200 | 730 | no |

Override with `--ships`, `--ports`, `--days`, or the environment variables `MARITIME_SHIPS`, `MARITIME_PORTS`, and `MARITIME_DAYS`.

## Commands

Linux:

```bash
python3 -m pipelines.datasets maritime --scale small --seed 42 --all-days --output data/generated/maritime
```

Windows:

```bat
py -3.10 -m pipelines.datasets maritime --scale small --seed 42 --all-days --output data/generated/maritime
```

One day:

```bash
python3 -m pipelines.datasets maritime --scale small --seed 42 --date 2026-01-01 --skip-reference --output data/generated/maritime-day
```

Mega writes one day at a time. Pass `--date`, `--day-index`, `--all-days`, or `--reference-only`.

## Layout

```text
raw/reference/ports/part-00000.ndjson
raw/ais_positions/dt=2026-01-01/part-00000.ndjson
```

Event streams: `ais_positions` (hourly pings), `voyage_events`, `port_calls`, `cargo_manifests`, `bunkering`, `incidents`, `weather_events`, `chokepoint_status`.

## Rules the generator applies

- A ship type may carry only the cargoes in the compatibility matrix.
- A flag ban or cargo-origin ban refuses the intended port. The ship reroutes to an allowed port.
- Changing cargo can require cleaning days. Sugar to grain is 10 days.
- Fuel, water, and food fall while the ship is under way and are restored at a bunkering port.
- An incident can divert the ship to the nearest suitable repair port.
- Day 1 of every scale closes Suez and Bab el-Mandeb so a detour is present.
- The small preset always includes an Iranian-flagged ship aimed at a US port, a bulk ship that cleans from sugar to grain, and an engine-failure diversion.

JSON Schemas live in `data/schemas/json/`. Tests validate generated rows against those schemas.

## Small-run size

A seed-42 small run is the CI preset. One measured run wrote 26,547 rows and 3,090,493 bytes. Most of those bytes are the sea-lane graph: 9,733 nodes and 15,992 edges. The two event days together were 579 rows and 139,139 bytes.

## Mega estimate

Mega is a placeholder: 5,000 ships, 200 ports, 730 days, hourly AIS. AIS alone is about 5,000 × 730 × 24 = 87.6 million rows. At roughly 240 bytes a row that is about 21 GB of AIS NDJSON, plus the other streams. Treat that as an order-of-magnitude estimate, not a confirmed size. Do not generate mega in CI.
