"""Load the committed maritime reference tables."""

from __future__ import annotations

import csv
from functools import lru_cache

from pipelines.datasets.common import repo_path


def _read_csv(name: str) -> list[dict[str, str]]:
    path = repo_path("data", "reference", name)
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes"}


@lru_cache(maxsize=1)
def ports() -> list[dict]:
    rows = []
    for row in _read_csv("ports.csv"):
        rows.append(
            {
                **row,
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "container": _truthy(row["container"]),
                "bulk": _truthy(row["bulk"]),
                "tanker": _truthy(row["tanker"]),
                "repair_yard": _truthy(row["repair_yard"]),
                "bunkering": _truthy(row["bunkering"]),
                "supplies": _truthy(row["supplies"]),
            }
        )
    return rows


@lru_cache(maxsize=1)
def countries() -> list[dict[str, str]]:
    return _read_csv("countries.csv")


@lru_cache(maxsize=1)
def country_rules() -> list[dict[str, str]]:
    return _read_csv("country_rules.csv")


@lru_cache(maxsize=1)
def ship_types() -> dict[str, dict]:
    found = {}
    for row in _read_csv("ship_types.csv"):
        found[row["ship_type"]] = {
            **row,
            "capacity_tonnes": float(row["capacity_tonnes"]),
            "fuel_capacity_t": float(row["fuel_capacity_t"]),
            "water_capacity_t": float(row["water_capacity_t"]),
            "food_capacity_t": float(row["food_capacity_t"]),
            "fuel_burn_t_per_day": float(row["fuel_burn_t_per_day"]),
            "water_use_t_per_day": float(row["water_use_t_per_day"]),
            "food_use_t_per_day": float(row["food_use_t_per_day"]),
            "speed_kn": float(row["speed_kn"]),
        }
    return found


@lru_cache(maxsize=1)
def cargo_types() -> dict[str, dict]:
    found = {}
    for row in _read_csv("cargo_types.csv"):
        found[row["cargo_type"]] = {**row, "requires_reefer": _truthy(row["requires_reefer"])}
    return found


@lru_cache(maxsize=1)
def compatibility() -> set[tuple[str, str]]:
    allowed = set()
    for row in _read_csv("compatibility.csv"):
        if _truthy(row["allowed"]):
            allowed.add((row["ship_type"], row["cargo_type"]))
    return allowed


@lru_cache(maxsize=1)
def cleaning_days() -> dict[tuple[str, str], int]:
    found = {}
    for row in _read_csv("cleaning_matrix.csv"):
        found[(row["from_cargo"], row["to_cargo"])] = int(row["cleaning_days"])
    return found


def cargoes_for(ship_type: str) -> list[str]:
    return sorted(cargo for kind, cargo in compatibility() if kind == ship_type)


def port_accepts(port: dict, ship_type: str) -> bool:
    if ship_type == "container":
        return bool(port["container"])
    if ship_type in {"crude_tanker", "product_tanker"}:
        return bool(port["tanker"])
    if ship_type == "reefer":
        return bool(port["container"] or port["supplies"])
    return bool(port["bulk"])


def rule_active(rule: dict[str, str], day: str) -> bool:
    if rule["valid_from"] and day < rule["valid_from"]:
        return False
    if rule["valid_to"] and day > rule["valid_to"]:
        return False
    return True


def refusal_reason(port: dict, flag: str, cargo_origin: str, day: str, rules: list[dict[str, str]] | None = None) -> str | None:
    rules = rules if rules is not None else country_rules()
    for rule in rules:
        if not rule_active(rule, day):
            continue
        if rule["port_country"] != port["country_iso2"]:
            continue
        if rule["rule_type"] == "flag_ban" and rule["flag_country"] == flag:
            return f"flag_ban:{rule['rule_id']}"
        if rule["rule_type"] == "cargo_origin_ban" and rule["cargo_origin"] == cargo_origin:
            return f"cargo_origin_ban:{rule['rule_id']}"
    return None
