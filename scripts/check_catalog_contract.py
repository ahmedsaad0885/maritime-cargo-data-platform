#!/usr/bin/env python3
"""Check Glue table registration against the JSON Schemas."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = json.loads((ROOT / "infra/modules/analytics/tables.json").read_text(encoding="utf-8"))

SCHEMA_FOR = {
    "raw_ports": "port.schema.json",
    "raw_countries": "country.schema.json",
    "raw_country_rules": "country_rule.schema.json",
    "raw_ship_types": "ship_type.schema.json",
    "raw_cargo_types": "cargo_type.schema.json",
    "raw_ships": "ship.schema.json",
    "raw_sea_lane_nodes": "sea_lane_node.schema.json",
    "raw_sea_lane_edges": "sea_lane_edge.schema.json",
    "raw_ais_positions": "ais_position.schema.json",
    "raw_voyage_events": "voyage_event.schema.json",
    "raw_port_calls": "port_call.schema.json",
    "raw_cargo_manifests": "cargo_manifest.schema.json",
    "raw_bunkering": "bunkering.schema.json",
    "raw_incidents": "incident.schema.json",
    "raw_weather_events": "weather_event.schema.json",
    "raw_chokepoint_status": "chokepoint_status.schema.json",
}
EVENT_TABLES = {
    "raw_ais_positions",
    "raw_voyage_events",
    "raw_port_calls",
    "raw_cargo_manifests",
    "raw_bunkering",
    "raw_incidents",
    "raw_weather_events",
    "raw_chokepoint_status",
}


def hive_type(prop: dict) -> str:
    kind = prop["type"]
    if isinstance(kind, list):
        kind = [item for item in kind if item != "null"][0]
    return {"string": "string", "integer": "int", "number": "double", "boolean": "boolean"}[kind]


def problems() -> list[str]:
    found = []
    if set(TABLES) != set(SCHEMA_FOR):
        found.append(f"table set {sorted(TABLES)} != {sorted(SCHEMA_FOR)}")
    for name, schema_name in SCHEMA_FOR.items():
        table = TABLES.get(name)
        if not isinstance(table, dict):
            found.append(f"missing table {name}")
            continue
        schema = json.loads((ROOT / "data/schemas/json" / schema_name).read_text(encoding="utf-8"))
        expected = [(col, hive_type(prop)) for col, prop in schema["properties"].items()]
        actual = [(col["name"], col["type"]) for col in table.get("columns", [])]
        if actual != expected:
            found.append(f"{name} columns {actual} != schema {expected}")
        if name in EVENT_TABLES:
            projection = table.get("projection") or {}
            if projection.get("column") != "dt":
                found.append(f"{name} needs dt projection")
            if table.get("partition_keys") != [
                {
                    "name": "dt",
                    "type": "string",
                    "comment": "Operating day, yyyy-MM-dd, taken from the directory dt=YYYY-MM-DD. Not a field inside the JSON line. Projection type is date.",
                }
            ]:
                found.append(f"{name} partition keys drifted")
        else:
            if table.get("projection") is not None:
                found.append(f"{name} must not set partition projection")
    terraform = (ROOT / "infra/modules/analytics/main.tf").read_text(encoding="utf-8")
    if "aws_iam_role" in terraform or "aws_glue_crawler" in terraform:
        found.append("analytics module must not declare a role or a crawler")
    return found


def main(argv: list[str]) -> int:
    found = problems()
    if found:
        print("Catalog contract check failed:")
        for item in found:
            print(f"  {item}")
        return 1
    print("Catalog contract check ok.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
