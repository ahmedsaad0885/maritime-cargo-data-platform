"""Date matrix and upload checks for the maritime landing. No AWS calls."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "land_dev_maritime",
    ROOT / "scripts" / "land_dev_maritime.py",
)
land = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(land)


def test_two_day_matrix():
    assert land.landing_dates("2026-01-01", "2") == ["2026-01-01", "2026-01-02"]


def test_dates_outside_the_small_horizon_are_rejected():
    with pytest.raises(ValueError):
        land.landing_dates("2026-01-01", "0")
    with pytest.raises(ValueError):
        land.landing_dates("2026-01-01", "3")
    with pytest.raises(ValueError):
        land.landing_dates("2026-01-02", "2")


def test_only_one_day_or_one_reference_prefix_is_allowed():
    assert land.event_prefix("ais_positions", "2026-01-01") == "raw/ais_positions/dt=2026-01-01/"
    assert land.reference_prefix("ports") == "raw/reference/ports/"
    for bad in ("raw/", "raw/airports/", "gold/", "athena-results/", "raw/ais_positions/"):
        with pytest.raises(ValueError):
            land.check_prefix(bad)


def test_s3_cp_and_rm_do_not_take_expected_bucket_owner():
    prefix = land.event_prefix("voyage_events", "2026-01-02")
    for command in (land.rm_argv(prefix), land.cp_argv(Path("/tmp/part"), prefix)):
        assert command[1] == "s3"
        assert "--expected-bucket-owner" not in command
    assert "--expected-bucket-owner" in land.head_bucket_argv()
    assert "--expected-bucket-owner" in land.head_argv(prefix + "part-00000.ndjson")
    assert land.BUCKET == "ship-737334244495-dev-lake"
