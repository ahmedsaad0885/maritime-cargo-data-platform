# Reference data

Ports are real. Ships are synthetic. Country rules are a simplified teaching model and are not legal advice.

## Ports

File: [data/reference/ports.csv](../data/reference/ports.csv). Default 200 rows, configurable by rebuilding with `scripts/build_ports.py --limit`.

Source: NGA World Port Index, Publication 150. The official CSV is `UpdatedPub150.csv` from [NGA Maritime Safety Information](https://msi.nga.mil/Publications/WPI). That publication is a US government work and is in the public domain under 17 U.S.C. § 105.

The official download returned HTTP 503 while this repository was built. The curated CSV was built from the public ArcGIS copy of the same World Port Index item (`b04b76b94059436e93757c301c10026c`), which republishes the NGA table and marks it public domain. Rebuild from a local official CSV when NGA is reachable:

```bash
python3 scripts/build_ports.py --wpi path/to/UpdatedPub150.csv --limit 200 --output data/reference/ports.csv
```

Each row has UN/LOCODE, name, ISO country, latitude, longitude, and facility flags: container, bulk, tanker, repair yard, bunkering, and supplies. UN/LOCODE is the United Nations Code for Trade and Transport Locations.

World Port Index facility fields are often `Unknown` on large harbours. For a Large harbour, this project treats container, bulk, tanker, repair, bunkering, and supplies as present unless the source field is explicitly `No`. That inference is a teaching convenience.

Singapore appears as `SGKEP` (Keppel / East Singapore) because that is the UN/LOCODE on the World Port Index row used here. Shanghai appears as `CNSGH`.

## Countries and rules

Files: [data/reference/countries.csv](../data/reference/countries.csv) and [data/reference/country_rules.csv](../data/reference/country_rules.csv).

Countries use ISO 3166-1 alpha-2 codes. The World Port Index stores country names, not ISO codes. [data/reference/country_iso.csv](../data/reference/country_iso.csv) is the mapping used by the port builder.

Rules are effective-dated with `valid_from` and `valid_to`. `rule_type` is `flag_ban` or `cargo_origin_ban`. Every seeded row has `simplified_model=true`. Example: an Iranian-flagged ship cannot dock at a US port in this model, and cargo whose origin is Iran is refused at a US port. Custom rules can be appended to the CSV. A fictional flag `ZZ` rule exists so custom effective dating can be tested.

These rows are inspired by real sanctions programs. They are not a compliance system and they are not legal advice. `config/platform.json` leaves sanctions realism pending.

## Sea-lane network

File: [data/reference/sea_lanes.json](../data/reference/sea_lanes.json). Built by [scripts/build_sealane_graph.py](../scripts/build_sealane_graph.py) from the open-source `searoute` package, version 1.7.1.

`searoute` is Apache-2.0. Its maritime network, marnet, is derived from the Oak Ridge National Laboratory Global Shipping Lane Network, later enriched by Eurostat and by the searoute project. Those underlying datasets keep their own terms. The graph stores nodes and undirected edges with `distance_nm`.

Chokepoint tags:

| Teaching name | searoute passage |
| --- | --- |
| hormuz | ormuz |
| suez | suez |
| bab_el_mandeb | babalmandab |
| gibraltar | gibraltar |
| panama | panama |
| malacca | malacca |
| cape_of_good_hope | south_africa |

The router also keeps searoute's default avoidance of the Northwest Passage. A test checks that Rotterdam (`NLRTM`) to Singapore (`SGKEP`) uses Suez when it is open, and that removing Suez and Bab el-Mandeb lengthens the path and sends it around the Cape of Good Hope.

`searoute` itself says it is not for navigation.

## Ship types, cargo, compatibility, cleaning

- [data/reference/ship_types.csv](../data/reference/ship_types.csv): bulk, container, crude tanker, product tanker, reefer, with capacity and fuel, water, and food limits.
- [data/reference/cargo_types.csv](../data/reference/cargo_types.csv)
- [data/reference/compatibility.csv](../data/reference/compatibility.csv)
- [data/reference/cleaning_matrix.csv](../data/reference/cleaning_matrix.csv): sugar to grain takes 10 days.

These four tables are teaching parameters, not a classification society standard.
