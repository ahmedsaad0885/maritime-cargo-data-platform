#!/usr/bin/env python3
"""Build the committed sea-lane graph from the searoute marnet data.

searoute is Apache-2.0. Its maritime network is derived from the Oak Ridge
National Laboratory Global Shipping Lane Network, later enriched by Eurostat
and by the searoute project. Distances are stored in nautical miles.

Chokepoint tags use the searoute passage names, plus a teaching alias:

- ormuz -> hormuz
- suez -> suez
- babalmandab -> bab_el_mandeb
- gibraltar -> gibraltar
- panama -> panama
- malacca -> malacca
- south_africa -> cape_of_good_hope
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "reference" / "sea_lanes.json"

PASSAGE_ALIAS = {
    "ormuz": "hormuz",
    "suez": "suez",
    "babalmandab": "bab_el_mandeb",
    "gibraltar": "gibraltar",
    "panama": "panama",
    "malacca": "malacca",
    "south_africa": "cape_of_good_hope",
}

KM_PER_NM = 1.852


def node_id(lon: float, lat: float) -> str:
    return f"{lon:.5f},{lat:.5f}"


def main() -> int:
    try:
        import searoute as sr
    except ImportError:
        print("install the graph extra: pip install -e '.[graph]'", file=sys.stderr)
        return 1

    marnet = sr.setup_M(backend="networkx")
    nodes = []
    for (lon, lat), _attrs in marnet.nodes(data=True):
        nodes.append(
            {
                "id": node_id(float(lon), float(lat)),
                "lon": round(float(lon), 5),
                "lat": round(float(lat), 5),
            }
        )
    nodes.sort(key=lambda item: item["id"])

    edges = []
    seen = set()
    for start, end, attrs in marnet.edges(data=True):
        left = node_id(float(start[0]), float(start[1]))
        right = node_id(float(end[0]), float(end[1]))
        key = tuple(sorted((left, right)))
        if key in seen:
            continue
        seen.add(key)
        weight_km = float(attrs.get("weight") or 0.0)
        passage = attrs.get("passage")
        edges.append(
            {
                "from": key[0],
                "to": key[1],
                "distance_nm": round(weight_km / KM_PER_NM, 3),
                "passage": passage,
                "chokepoint": PASSAGE_ALIAS.get(passage) if passage else None,
            }
        )
    edges.sort(key=lambda item: (item["from"], item["to"]))

    payload = {
        "schema_version": 1,
        "source": "searoute 1.7.1 marnet",
        "source_license": "Apache-2.0 for searoute; underlying marnet data retain their own terms",
        "units": "nautical_miles",
        "node_count": len(nodes),
        "edge_count": len(edges),
        "chokepoints": sorted(set(PASSAGE_ALIAS.values())),
        "nodes": nodes,
        "edges": edges,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} nodes={len(nodes)} edges={len(edges)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
