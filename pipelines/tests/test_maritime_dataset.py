"""Invariants for the small maritime generator."""

from pipelines.datasets.contracts import load_schema, validate
from pipelines.datasets.maritime import generate_flat, maritime_params, write_partitioned
from pipelines.datasets.reference import cleaning_days, compatibility

SCHEMAS = {
    "ports": "port.schema.json",
    "countries": "country.schema.json",
    "country_rules": "country_rule.schema.json",
    "ship_types": "ship_type.schema.json",
    "cargo_types": "cargo_type.schema.json",
    "ships": "ship.schema.json",
    "sea_lane_nodes": "sea_lane_node.schema.json",
    "sea_lane_edges": "sea_lane_edge.schema.json",
    "ais_positions": "ais_position.schema.json",
    "voyage_events": "voyage_event.schema.json",
    "port_calls": "port_call.schema.json",
    "cargo_manifests": "cargo_manifest.schema.json",
    "bunkering": "bunkering.schema.json",
    "incidents": "incident.schema.json",
    "weather_events": "weather_event.schema.json",
    "chokepoint_status": "chokepoint_status.schema.json",
}


def test_small_records_match_schemas_and_field_order():
    streams, manifest = generate_flat(maritime_params("small", 42))
    assert manifest["ships"] == 12
    for name, schema_name in SCHEMAS.items():
        schema = load_schema(schema_name)
        assert streams[name], name
        for record in streams[name]:
            validate(record, schema)
            assert list(record) == list(schema["properties"])


def test_small_run_is_deterministic():
    first, _ = generate_flat(maritime_params("small", 42))
    second, _ = generate_flat(maritime_params("small", 42))
    assert first["ais_positions"] == second["ais_positions"]
    assert first["voyage_events"] == second["voyage_events"]


def test_flag_refusal_reroutes_and_incident_diverts():
    streams, _ = generate_flat(maritime_params("small", 42))
    refusals = [row for row in streams["voyage_events"] if row["event_type"] == "port_refused"]
    assert refusals
    assert any(row["reason"] == "flag_ban:US-FLAG-IR" for row in refusals)
    assert all(row["alternate_unlocode"] for row in refusals)
    incidents = streams["incidents"]
    assert incidents
    assert any(row["divert_unlocode"] for row in incidents)
    cleaning = [row for row in streams["voyage_events"] if row["event_type"] == "cleaning"]
    assert any(row["reason"] == "sugar->grain:10d" for row in cleaning)


def test_consumption_and_hourly_pings():
    streams, _ = generate_flat(maritime_params("small", 42))
    pings = [row for row in streams["ais_positions"] if row["ship_id"] == "SHIP00001"]
    assert len(pings) >= 24
    under_way = [row for row in pings if row["status"] == "under_way"]
    assert under_way
    assert under_way[-1]["fuel_t"] <= under_way[0]["fuel_t"]


def test_compatibility_and_cleaning_matrix():
    assert ("bulk", "grain") in compatibility()
    assert ("container", "crude") not in compatibility()
    assert cleaning_days()[("sugar", "grain")] == 10


def test_day_shard_writes_hive_partitions(tmp_path):
    manifest = write_partitioned(
        maritime_params("small", 42),
        tmp_path,
        day_index=0,
        skip_reference=True,
    )
    ping = tmp_path / "raw" / "ais_positions" / "dt=2026-01-01" / "part-00000.ndjson"
    assert ping.is_file()
    assert manifest["counts"]["ais_positions:2026-01-01"] > 0
    assert not (tmp_path / "raw" / "ais_positions" / "dt=2026-01-02").exists()
