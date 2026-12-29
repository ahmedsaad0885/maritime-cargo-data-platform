"""Synthetic maritime cargo history.

One seeded run writes reference tables plus eight event streams, sharded by
operating day under ``raw/<stream>/dt=YYYY-MM-DD/`` when asked for partitions.
Ships are synthetic. Ports are the curated World Port Index subset.

The small, medium, and mega presets are configurable. Mega is a placeholder
until Ahmed confirms the scale.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipelines.datasets.common import SCHEMA_VERSION, dumps_record, format_ts, write_ndjson
from pipelines.datasets import reference
from pipelines.datasets.sealanes import CHOKEPOINTS, load_graph, nearest_node, route_between_ports

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
EVENT_STREAMS = (
    "ais_positions",
    "voyage_events",
    "port_calls",
    "cargo_manifests",
    "bunkering",
    "incidents",
    "weather_events",
    "chokepoint_status",
)
REFERENCE_STREAMS = (
    "ports",
    "countries",
    "country_rules",
    "ship_types",
    "cargo_types",
    "ships",
    "sea_lane_nodes",
    "sea_lane_edges",
)
FLAG_POOL = ("PA", "LR", "MH", "SG", "MT", "GR", "CN", "JP", "NO", "IR", "KP", "US", "GB", "NL")
INCIDENT_KINDS = ("engine_failure", "fuel_leak", "water_leak", "food_spoilage")
WEATHER_KINDS = ("hurricane_zone", "gale", "fog")


@dataclass(frozen=True)
class MaritimeParams:
    scale: str
    seed: int
    ships: int
    ports: int
    days: int
    start: str = "2026-01-01T00:00:00Z"


SCALES: dict[str, MaritimeParams] = {
    "small": MaritimeParams("small", 42, 12, 16, 2),
    "medium": MaritimeParams("medium", 42, 80, 50, 14),
    # Placeholder. Ahmed has not confirmed mega.
    "mega": MaritimeParams("mega", 42, 5000, 200, 730),
}


def maritime_params(scale: str, seed: int | None = None) -> MaritimeParams:
    if scale not in SCALES:
        known = ", ".join(sorted(SCALES))
        raise ValueError(f"unknown maritime scale {scale!r} (expected {known})")
    params = SCALES[scale]
    if seed is not None:
        params = replace(params, seed=seed)
    return params


def day_index_for_date(params: MaritimeParams, text: str) -> int:
    try:
        day = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {text!r}") from exc
    start = datetime.fromisoformat(params.start.replace("Z", "+00:00")).date()
    index = (day - start).days
    if index < 0 or index >= params.days:
        last = start + timedelta(days=params.days - 1)
        raise ValueError(f"{text} is outside {start.isoformat()}..{last.isoformat()}")
    return index


def _rng(seed: int, *parts: object) -> random.Random:
    material = "|".join([str(seed), *[str(part) for part in parts]])
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def _pick_ports(params: MaritimeParams) -> list[dict]:
    catalog = list(reference.ports())
    must = [port for port in catalog if port["unlocode"] in {"NLRTM", "SGKEP", "USNYC", "IRBND", "ZACPT"}]
    rest = [port for port in catalog if port not in must]
    rng = _rng(params.seed, "ports")
    rng.shuffle(rest)
    chosen = []
    seen = set()
    for port in must + rest:
        if port["unlocode"] in seen:
            continue
        chosen.append(port)
        seen.add(port["unlocode"])
        if len(chosen) >= params.ports:
            break
    if len(chosen) < params.ports:
        raise ValueError(f"need {params.ports} ports, found {len(chosen)}")
    return chosen


def _build_ships(params: MaritimeParams, ports: list[dict]) -> list[dict]:
    types = list(reference.ship_types())
    ships = []
    for index in range(params.ships):
        rng = _rng(params.seed, "ship", index)
        ship_type = types[index % len(types)]
        flag = FLAG_POOL[index % len(FLAG_POOL)]
        # Guarantee teaching cases on the small preset.
        if params.scale == "small" and index == 0:
            flag = "IR"
            ship_type = "product_tanker"
        if params.scale == "small" and index == 1:
            ship_type = "bulk"
        if params.scale == "small" and index == 2:
            ship_type = "bulk"
        home = ports[index % len(ports)]
        spec = reference.ship_types()[ship_type]
        cargo = reference.cargoes_for(ship_type)[0]
        ships.append(
            {
                "schema_version": SCHEMA_VERSION,
                "ship_id": f"SHIP{index + 1:05d}",
                "name": f"Synthetic {ship_type.replace('_', ' ').title()} {index + 1}",
                "ship_type": ship_type,
                "flag_country": flag,
                "capacity_tonnes": spec["capacity_tonnes"],
                "home_port": home["unlocode"],
                "cargo_type": cargo,
                "cargo_origin": home["country_iso2"],
            }
        )
    if params.scale == "small":
        ships[2]["cargo_type"] = "sugar"
    return ships


def _closed_chokepoints(params: MaritimeParams, day: str, day_index: int) -> dict[str, str]:
    status = {name: "open" for name in CHOKEPOINTS}
    rng = _rng(params.seed, "chokepoint", day)
    # Script a Suez closure on day 1 of every scale so a reroute is testable.
    if day_index == 1:
        status["suez"] = "closed"
        status["bab_el_mandeb"] = "closed"
    elif rng.random() < 0.08:
        status[rng.choice(CHOKEPOINTS[:-1])] = "closed"
    return status


def _weather_for_day(params: MaritimeParams, day: str, ports: list[dict]) -> list[dict]:
    rng = _rng(params.seed, "weather", day)
    events = []
    count = 1 if params.scale == "small" else 3
    for index in range(count):
        port = ports[rng.randrange(len(ports))]
        kind = WEATHER_KINDS[index % len(WEATHER_KINDS)]
        events.append(
            {
                "schema_version": SCHEMA_VERSION,
                "event_id": f"WX-{day}-{index + 1:03d}",
                "event_type": kind,
                "occurred_at": f"{day}T06:00:00Z",
                "region_port": port["unlocode"],
                "latitude": f"{port['latitude']:.4f}",
                "longitude": f"{port['longitude']:.4f}",
                "severity": "moderate" if kind != "hurricane_zone" else "high",
            }
        )
    return events


def _reference_records(ports: list[dict], ships: list[dict]) -> dict[str, list[dict]]:
    graph = load_graph()
    return {
        "ports": [
            {
                "schema_version": SCHEMA_VERSION,
                "unlocode": port["unlocode"],
                "name": port["name"],
                "country_iso2": port["country_iso2"],
                "latitude": f"{port['latitude']:.4f}",
                "longitude": f"{port['longitude']:.4f}",
                "container": port["container"],
                "bulk": port["bulk"],
                "tanker": port["tanker"],
                "repair_yard": port["repair_yard"],
                "bunkering": port["bunkering"],
                "supplies": port["supplies"],
            }
            for port in ports
        ],
        "countries": [
            {
                "schema_version": SCHEMA_VERSION,
                "country_iso2": row["country_iso2"],
                "country_name": row["country_name"],
            }
            for row in reference.countries()
        ],
        "country_rules": [
            {
                "schema_version": SCHEMA_VERSION,
                "rule_id": row["rule_id"],
                "rule_type": row["rule_type"],
                "port_country": row["port_country"],
                "flag_country": row["flag_country"] or None,
                "cargo_origin": row["cargo_origin"] or None,
                "valid_from": row["valid_from"],
                "valid_to": row["valid_to"] or None,
                "simplified_model": row["simplified_model"].lower() == "true",
                "source_note": row["source_note"],
            }
            for row in reference.country_rules()
        ],
        "ship_types": [
            {
                "schema_version": SCHEMA_VERSION,
                "ship_type": spec["ship_type"],
                "capacity_tonnes": spec["capacity_tonnes"],
                "fuel_capacity_t": spec["fuel_capacity_t"],
                "water_capacity_t": spec["water_capacity_t"],
                "food_capacity_t": spec["food_capacity_t"],
                "speed_kn": spec["speed_kn"],
            }
            for spec in reference.ship_types().values()
        ],
        "cargo_types": [
            {
                "schema_version": SCHEMA_VERSION,
                "cargo_type": spec["cargo_type"],
                "family": spec["family"],
                "requires_reefer": spec["requires_reefer"],
            }
            for spec in reference.cargo_types().values()
        ],
        "ships": ships,
        "sea_lane_nodes": [
            {
                "schema_version": SCHEMA_VERSION,
                "node_id": node["id"],
                "longitude": f"{node['lon']:.5f}",
                "latitude": f"{node['lat']:.5f}",
            }
            for node in graph["nodes"]
        ],
        "sea_lane_edges": [
            {
                "schema_version": SCHEMA_VERSION,
                "from_node": edge["from"],
                "to_node": edge["to"],
                "distance_nm": edge["distance_nm"],
                "chokepoint": edge.get("chokepoint"),
            }
            for edge in graph["edges"]
        ],
    }


class _ShipState:
    def __init__(self, ship: dict, port: dict):
        spec = reference.ship_types()[ship["ship_type"]]
        self.ship = ship
        self.port = port
        self.node = nearest_node(port["longitude"], port["latitude"])
        self.fuel = spec["fuel_capacity_t"]
        self.water = spec["water_capacity_t"]
        self.food = spec["food_capacity_t"]
        self.cargo = ship["cargo_type"]
        self.cargo_origin = ship["cargo_origin"]
        self.cleaning_until: datetime | None = None
        self.voyage_id = 0
        self.path: list[str] = []
        self.path_nm = 0.0
        self.progress_nm = 0.0
        self.destination: dict | None = None
        self.intended: dict | None = None


def _choose_destination(state: _ShipState, ports: list[dict], rng: random.Random) -> dict:
    options = [
        port
        for port in ports
        if port["unlocode"] != state.port["unlocode"] and reference.port_accepts(port, state.ship["ship_type"])
    ]
    if not options:
        options = [port for port in ports if port["unlocode"] != state.port["unlocode"]]
    return options[rng.randrange(len(options))]


def _allowed_alternate(state: _ShipState, ports: list[dict], day: str, refused: dict) -> dict | None:
    candidates = []
    for port in ports:
        if port["unlocode"] == refused["unlocode"]:
            continue
        if not reference.port_accepts(port, state.ship["ship_type"]):
            continue
        if reference.refusal_reason(port, state.ship["flag_country"], state.cargo_origin, day):
            continue
        candidates.append(port)
    if not candidates:
        return None
    graph = load_graph()
    refused_node = nearest_node(refused["longitude"], refused["latitude"], graph)
    best = None
    best_nm = None
    for port in candidates:
        node = nearest_node(port["longitude"], port["latitude"], graph)
        try:
            _path, distance, _used = route_between_ports(refused, port, graph=graph)
        except RuntimeError:
            distance = abs(port["latitude"] - refused["latitude"]) + abs(port["longitude"] - refused["longitude"])
        if best is None or distance < best_nm:
            best = port
            best_nm = distance
            _ = node
            _ = refused_node
    return best


def _nearest_repair(state: _ShipState, ports: list[dict], day: str) -> dict | None:
    candidates = [
        port
        for port in ports
        if port["repair_yard"]
        and reference.refusal_reason(port, state.ship["flag_country"], state.cargo_origin, day) is None
    ]
    if not candidates:
        return None
    best = None
    best_nm = None
    for port in candidates:
        try:
            _path, distance, _used = route_between_ports(state.port if not state.destination else {
                "latitude": load_graph()["node_index"][state.node]["lat"],
                "longitude": load_graph()["node_index"][state.node]["lon"],
                "unlocode": "SEA",
            }, port)
        except RuntimeError:
            continue
        if best is None or distance < best_nm:
            best = port
            best_nm = distance
    return best


def _position_on_path(state: _ShipState) -> tuple[float, float]:
    graph = load_graph()
    if not state.path:
        node = graph["node_index"][state.node]
        return node["lat"], node["lon"]
    remaining = state.progress_nm
    for left, right in zip(state.path, state.path[1:]):
        a = graph["node_index"][left]
        b = graph["node_index"][right]
        hop = max(
            0.001,
            ((a["lat"] - b["lat"]) ** 2 + (a["lon"] - b["lon"]) ** 2) ** 0.5,
        )
        # Use stored edge length when present; fall back to a cheap degree hop.
        hop_nm = hop * 60.0
        if remaining <= hop_nm:
            frac = remaining / hop_nm
            lat = a["lat"] + (b["lat"] - a["lat"]) * frac
            lon = a["lon"] + (b["lon"] - a["lon"]) * frac
            return lat, lon
        remaining -= hop_nm
    node = graph["node_index"][state.path[-1]]
    return node["lat"], node["lon"]


def simulate(
    params: MaritimeParams,
    stop_day_index: int | None = None,
) -> tuple[dict[str, list[dict]], dict[str, dict[str, list[dict]]], dict]:
    ports = _pick_ports(params)
    ships = _build_ships(params, ports)
    start = datetime.fromisoformat(params.start.replace("Z", "+00:00"))
    states = {ship["ship_id"]: _ShipState(ship, next(port for port in ports if port["unlocode"] == ship["home_port"])) for ship in ships}
    days: dict[str, dict[str, list[dict]]] = {}
    seq = {name: 0 for name in EVENT_STREAMS}

    def next_id(stream: str, day: str) -> str:
        seq[stream] += 1
        return f"{stream[:3].upper()}-{day}-{seq[stream]:07d}"

    last_index = params.days - 1 if stop_day_index is None else stop_day_index
    if last_index < 0 or last_index >= params.days:
        raise ValueError(f"stop_day_index {stop_day_index} is outside 0..{params.days - 1}")
    for day_index in range(last_index + 1):
        day_start = start + timedelta(days=day_index)
        day = day_start.strftime("%Y-%m-%d")
        bucket = {name: [] for name in EVENT_STREAMS}
        closed_map = _closed_chokepoints(params, day, day_index)
        closed = {name for name, status in closed_map.items() if status == "closed"}
        for name, status in closed_map.items():
            bucket["chokepoint_status"].append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "event_id": next_id("chokepoint_status", day),
                    "chokepoint": name,
                    "status": status,
                    "occurred_at": f"{day}T00:00:00Z",
                    "detour": "cape_of_good_hope" if name in {"suez", "bab_el_mandeb"} else None,
                }
            )
        bucket["weather_events"].extend(_weather_for_day(params, day, ports))
        hurricane_ports = {
            event["region_port"] for event in bucket["weather_events"] if event["event_type"] == "hurricane_zone"
        }

        for ship in ships:
            state = states[ship["ship_id"]]
            spec = reference.ship_types()[ship["ship_type"]]
            rng = _rng(params.seed, "day", day, ship["ship_id"])

            if state.destination is None:
                if (
                    params.scale == "small"
                    and ship["ship_id"] == "SHIP00003"
                    and day_index == 0
                    and state.cleaning_until is None
                ):
                    wait = reference.cleaning_days().get(("sugar", "grain"), 10)
                    state.cleaning_until = day_start + timedelta(days=wait)
                    bucket["voyage_events"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "event_id": next_id("voyage_events", day),
                            "event_type": "cleaning",
                            "occurred_at": f"{day}T00:15:00Z",
                            "ship_id": ship["ship_id"],
                            "voyage_id": f"{ship['ship_id']}-V{state.voyage_id + 1:04d}",
                            "port_unlocode": state.port["unlocode"],
                            "reason": f"sugar->grain:{wait}d",
                            "alternate_unlocode": None,
                        }
                    )
                    state.cargo = "grain"
                if state.cleaning_until and day_start < state.cleaning_until:
                    pass
                else:
                    intended = _choose_destination(state, ports, rng)
                    # Teaching case: Iranian-flagged ship aims at a US port and is refused.
                    if params.scale == "small" and ship["flag_country"] == "IR":
                        us_ports = [port for port in ports if port["country_iso2"] == "US"]
                        if us_ports:
                            intended = us_ports[0]
                    reason = reference.refusal_reason(intended, ship["flag_country"], state.cargo_origin, day)
                    destination = intended
                    if reason:
                        alternate = _allowed_alternate(state, ports, day, intended)
                        bucket["voyage_events"].append(
                            {
                                "schema_version": SCHEMA_VERSION,
                                "event_id": next_id("voyage_events", day),
                                "event_type": "port_refused",
                                "occurred_at": f"{day}T00:30:00Z",
                                "ship_id": ship["ship_id"],
                                "voyage_id": f"{ship['ship_id']}-V{state.voyage_id + 1:04d}",
                                "port_unlocode": intended["unlocode"],
                                "reason": reason,
                                "alternate_unlocode": None if alternate is None else alternate["unlocode"],
                            }
                        )
                        if alternate is None:
                            continue
                        destination = alternate
                    if destination["unlocode"] in hurricane_ports:
                        alternate = _allowed_alternate(state, ports, day, destination)
                        if alternate is not None:
                            destination = alternate
                    try:
                        path, distance, used = route_between_ports(state.port, destination, closed=closed)
                    except RuntimeError:
                        path, distance, used = route_between_ports(state.port, destination, closed=set())
                    state.voyage_id += 1
                    state.destination = destination
                    state.intended = intended
                    state.path = path
                    state.path_nm = distance
                    state.progress_nm = 0.0
                    bucket["voyage_events"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "event_id": next_id("voyage_events", day),
                            "event_type": "departed",
                            "occurred_at": f"{day}T01:00:00Z",
                            "ship_id": ship["ship_id"],
                            "voyage_id": f"{ship['ship_id']}-V{state.voyage_id:04d}",
                            "port_unlocode": state.port["unlocode"],
                            "reason": None,
                            "alternate_unlocode": destination["unlocode"],
                        }
                    )
                    bucket["cargo_manifests"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "manifest_id": next_id("cargo_manifests", day),
                            "occurred_at": f"{day}T00:45:00Z",
                            "ship_id": ship["ship_id"],
                            "voyage_id": f"{ship['ship_id']}-V{state.voyage_id:04d}",
                            "cargo_type": state.cargo,
                            "cargo_origin": state.cargo_origin,
                            "tonnes": round(min(spec["capacity_tonnes"], spec["capacity_tonnes"] * 0.8), 1),
                            "load_port": state.port["unlocode"],
                            "discharge_port": destination["unlocode"],
                        }
                    )

            # Hourly AIS and consumption.
            hours_left_in_day = 24
            arrived = False
            for hour in range(24):
                when = day_start + timedelta(hours=hour)
                if state.destination is None:
                    lat, lon = state.port["latitude"], state.port["longitude"]
                    speed = 0.0
                    status = "in_port"
                else:
                    step = spec["speed_kn"]
                    state.progress_nm = min(state.path_nm, state.progress_nm + step)
                    lat, lon = _position_on_path(state)
                    speed = spec["speed_kn"]
                    status = "under_way"
                    state.fuel = max(0.0, state.fuel - spec["fuel_burn_t_per_day"] / 24.0)
                    state.water = max(0.0, state.water - spec["water_use_t_per_day"] / 24.0)
                    state.food = max(0.0, state.food - spec["food_use_t_per_day"] / 24.0)
                    if state.progress_nm >= state.path_nm - 0.01:
                        arrived = True
                bucket["ais_positions"].append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "ping_id": next_id("ais_positions", day),
                        "occurred_at": format_ts(when),
                        "ship_id": ship["ship_id"],
                        "latitude": f"{lat:.4f}",
                        "longitude": f"{lon:.4f}",
                        "speed_kn": round(speed, 1),
                        "status": status,
                        "fuel_t": round(state.fuel, 2),
                        "water_t": round(state.water, 2),
                        "food_t": round(state.food, 2),
                    }
                )
                if arrived:
                    hours_left_in_day = 23 - hour
                    break

            incident_roll = rng.random()
            force_incident = params.scale == "small" and ship["ship_id"] == "SHIP00002" and day_index == 0
            if (force_incident or incident_roll < 0.03) and state.destination is not None:
                kind = "engine_failure" if force_incident else INCIDENT_KINDS[rng.randrange(len(INCIDENT_KINDS))]
                repair = _nearest_repair(state, ports, day)
                bucket["incidents"].append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "incident_id": next_id("incidents", day),
                        "occurred_at": f"{day}T12:00:00Z",
                        "ship_id": ship["ship_id"],
                        "incident_type": kind,
                        "divert_unlocode": None if repair is None else repair["unlocode"],
                    }
                )
                if repair is not None:
                    try:
                        path, distance, _used = route_between_ports(
                            {
                                "latitude": load_graph()["node_index"][state.node]["lat"],
                                "longitude": load_graph()["node_index"][state.node]["lon"],
                            },
                            repair,
                            closed=closed,
                        )
                    except RuntimeError:
                        path, distance, _used = route_between_ports(state.port, repair, closed=set())
                    state.destination = repair
                    state.path = path
                    state.path_nm = distance
                    state.progress_nm = 0.0
                    arrived = False
                    bucket["voyage_events"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "event_id": next_id("voyage_events", day),
                            "event_type": "diverted",
                            "occurred_at": f"{day}T12:05:00Z",
                            "ship_id": ship["ship_id"],
                            "voyage_id": f"{ship['ship_id']}-V{state.voyage_id:04d}",
                            "port_unlocode": repair["unlocode"],
                            "reason": kind,
                            "alternate_unlocode": repair["unlocode"],
                        }
                    )

            if arrived and state.destination is not None:
                dest = state.destination
                bucket["port_calls"].append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "call_id": next_id("port_calls", day),
                        "occurred_at": f"{day}T{min(23, 24 - hours_left_in_day):02d}:00:00Z",
                        "ship_id": ship["ship_id"],
                        "voyage_id": f"{ship['ship_id']}-V{state.voyage_id:04d}",
                        "port_unlocode": dest["unlocode"],
                        "intended_unlocode": None if state.intended is None else state.intended["unlocode"],
                        "call_type": "arrival",
                    }
                )
                if dest["bunkering"] and (state.fuel < spec["fuel_capacity_t"] * 0.4 or dest["supplies"]):
                    fuel_add = spec["fuel_capacity_t"] - state.fuel
                    water_add = spec["water_capacity_t"] - state.water
                    food_add = spec["food_capacity_t"] - state.food
                    state.fuel = spec["fuel_capacity_t"]
                    state.water = spec["water_capacity_t"]
                    state.food = spec["food_capacity_t"]
                    bucket["bunkering"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "bunker_id": next_id("bunkering", day),
                            "occurred_at": f"{day}T22:00:00Z",
                            "ship_id": ship["ship_id"],
                            "port_unlocode": dest["unlocode"],
                            "fuel_t": round(fuel_add, 2),
                            "water_t": round(water_add, 2),
                            "food_t": round(food_add, 2),
                        }
                    )
                next_cargo_choices = reference.cargoes_for(ship["ship_type"])
                next_cargo = next_cargo_choices[rng.randrange(len(next_cargo_choices))]
                wait = reference.cleaning_days().get((state.cargo, next_cargo), 0)
                if wait:
                    state.cleaning_until = day_start + timedelta(days=wait)
                    bucket["voyage_events"].append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "event_id": next_id("voyage_events", day),
                            "event_type": "cleaning",
                            "occurred_at": f"{day}T23:00:00Z",
                            "ship_id": ship["ship_id"],
                            "voyage_id": f"{ship['ship_id']}-V{state.voyage_id:04d}",
                            "port_unlocode": dest["unlocode"],
                            "reason": f"{state.cargo}->{next_cargo}:{wait}d",
                            "alternate_unlocode": None,
                        }
                    )
                state.cargo = next_cargo
                state.cargo_origin = dest["country_iso2"]
                state.port = dest
                state.node = nearest_node(dest["longitude"], dest["latitude"])
                state.destination = None
                state.path = []
                state.progress_nm = 0.0

        days[day] = bucket

    reference_streams = _reference_records(ports, ships)
    manifest = {
        "scale": params.scale,
        "seed": params.seed,
        "ships": params.ships,
        "ports": params.ports,
        "days": params.days,
        "start": params.start,
        "pending_scale_confirmation": True,
    }
    return reference_streams, days, manifest


def write_partitioned(
    params: MaritimeParams,
    output: Path,
    *,
    day_index: int | None = None,
    reference_only: bool = False,
    skip_reference: bool = False,
) -> dict:
    stop = day_index if day_index is not None and not reference_only else None
    if reference_only:
        stop = 0
    reference_streams, days, manifest = simulate(params, stop_day_index=stop)
    output.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    sizes: dict[str, int] = {}

    def write_stream(directory: Path, name: str, records: list[dict]) -> None:
        path = directory / "part-00000.ndjson"
        write_ndjson(path, records)
        counts[name] = counts.get(name, 0) + len(records)
        sizes[name] = sizes.get(name, 0) + path.stat().st_size

    if not skip_reference:
        for name, records in reference_streams.items():
            write_stream(output / "raw" / "reference" / name, name, records)
    if not reference_only:
        selected = list(days)
        if day_index is not None:
            start = datetime.fromisoformat(params.start.replace("Z", "+00:00"))
            selected = [(start + timedelta(days=day_index)).strftime("%Y-%m-%d")]
        for day in selected:
            for name, records in days[day].items():
                write_stream(output / "raw" / name / f"dt={day}", f"{name}:{day}", records)
    manifest["counts"] = counts
    manifest["bytes"] = sizes
    manifest["reference_only"] = reference_only
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def generate_flat(params: MaritimeParams) -> tuple[dict[str, list[dict]], dict]:
    reference_streams, days, manifest = simulate(params)
    streams = dict(reference_streams)
    for name in EVENT_STREAMS:
        streams[name] = []
        for day in days:
            streams[name].extend(days[day][name])
    manifest["counts"] = {name: len(records) for name, records in streams.items()}
    return streams, manifest
