"""Committed reference tables stay complete enough for the generator."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "data" / "reference"


def _rows(name: str) -> list[dict[str, str]]:
    with (REF / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_ports_have_locode_coordinates_and_facilities():
    rows = _rows("ports.csv")
    assert len(rows) == 200
    codes = [row["unlocode"] for row in rows]
    assert len(codes) == len(set(codes))
    assert "NLRTM" in codes
    assert "SGKEP" in codes
    for row in rows:
        assert len(row["unlocode"]) == 5
        assert -90 <= float(row["latitude"]) <= 90
        assert -180 <= float(row["longitude"]) <= 180
        for field in ("container", "bulk", "tanker", "repair_yard", "bunkering", "supplies"):
            assert row[field] in {"true", "false"}
        assert row["license"] == "public-domain-17-USC-105"


def test_rules_are_simplified_and_effective_dated():
    rows = _rows("country_rules.csv")
    assert rows
    assert all(row["simplified_model"] == "true" for row in rows)
    assert all(row["valid_from"] for row in rows)
    assert any(row["rule_id"] == "US-FLAG-IR" for row in rows)
    assert any("Not legal advice" in row["source_note"] for row in rows)
