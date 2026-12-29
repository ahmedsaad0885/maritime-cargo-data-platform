"""Sea-lane graph helpers. Distances are nautical miles."""

from __future__ import annotations

import heapq
import json
import math
from functools import lru_cache
from pathlib import Path

from pipelines.datasets.common import repo_path

CHOKEPOINTS = (
    "hormuz",
    "suez",
    "bab_el_mandeb",
    "gibraltar",
    "panama",
    "malacca",
    "cape_of_good_hope",
)


def haversine_nm(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    radius_nm = 3440.065
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * radius_nm * math.asin(min(1.0, math.sqrt(a)))


@lru_cache(maxsize=1)
def load_graph(path: str | None = None) -> dict:
    graph_path = Path(path) if path else repo_path("data", "reference", "sea_lanes.json")
    payload = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in payload["nodes"]}
    adjacency: dict[str, list[tuple[str, float, str | None, str | None]]] = {node_id: [] for node_id in nodes}
    for edge in payload["edges"]:
        left, right = edge["from"], edge["to"]
        distance = float(edge["distance_nm"])
        chokepoint = edge.get("chokepoint")
        passage = edge.get("passage")
        adjacency[left].append((right, distance, chokepoint, passage))
        adjacency[right].append((left, distance, chokepoint, passage))
    payload["node_index"] = nodes
    payload["adjacency"] = adjacency
    return payload


def nearest_node(lon: float, lat: float, graph: dict | None = None) -> str:
    graph = graph or load_graph()
    best_id = None
    best = None
    for node_id, node in graph["node_index"].items():
        distance = haversine_nm(lon, lat, node["lon"], node["lat"])
        if best is None or distance < best:
            best = distance
            best_id = node_id
    if best_id is None:
        raise RuntimeError("sea-lane graph has no nodes")
    return best_id


def shortest_path(
    start: str,
    goal: str,
    closed: set[str] | None = None,
    graph: dict | None = None,
) -> tuple[list[str], float, list[str]]:
    """Dijkstra path that skips edges tagged with a closed chokepoint."""
    graph = graph or load_graph()
    # searoute avoids the Northwest Passage unless the caller opens it.
    closed = set(closed or set())
    closed.add("northwest")
    if start == goal:
        return [start], 0.0, []
    heap: list[tuple[float, str]] = [(0.0, start)]
    previous: dict[str, tuple[str, str | None]] = {}
    distance = {start: 0.0}
    seen: set[str] = set()
    while heap:
        cost, node = heapq.heappop(heap)
        if node in seen:
            continue
        seen.add(node)
        if node == goal:
            break
        for neighbor, weight, chokepoint, passage in graph["adjacency"].get(node, []):
            if chokepoint and chokepoint in closed:
                continue
            if passage and passage in closed:
                continue
            candidate = cost + weight
            if candidate < distance.get(neighbor, float("inf")):
                distance[neighbor] = candidate
                previous[neighbor] = (node, chokepoint)
                heapq.heappush(heap, (candidate, neighbor))
    if goal not in previous and start != goal:
        raise RuntimeError(f"no sea route from {start} to {goal} with closed={sorted(closed)}")
    path = [goal]
    used = []
    cursor = goal
    while cursor != start:
        parent, chokepoint = previous[cursor]
        if chokepoint:
            used.append(chokepoint)
        path.append(parent)
        cursor = parent
    path.reverse()
    used.reverse()
    return path, distance[goal], used


def route_between_ports(
    origin: dict,
    dest: dict,
    closed: set[str] | None = None,
    graph: dict | None = None,
) -> tuple[list[str], float, list[str]]:
    graph = graph or load_graph()
    start = nearest_node(float(origin["longitude"]), float(origin["latitude"]), graph)
    goal = nearest_node(float(dest["longitude"]), float(dest["latitude"]), graph)
    return shortest_path(start, goal, closed=closed, graph=graph)
