"""Shortest-path checks on the committed sea-lane graph."""

from pipelines.datasets.reference import ports
from pipelines.datasets.sealanes import load_graph, route_between_ports


def _port(code: str) -> dict:
    for port in ports():
        if port["unlocode"] == code:
            return port
    raise AssertionError(f"missing port {code}")


def test_graph_tags_the_teaching_chokepoints():
    graph = load_graph()
    tagged = {edge.get("chokepoint") for edge in graph["edges"] if edge.get("chokepoint")}
    for name in (
        "hormuz",
        "suez",
        "bab_el_mandeb",
        "gibraltar",
        "panama",
        "malacca",
        "cape_of_good_hope",
    ):
        assert name in tagged


def test_rotterdam_singapore_changes_when_suez_is_removed():
    rotterdam = _port("NLRTM")
    singapore = _port("SGKEP")
    open_path, open_nm, open_used = route_between_ports(rotterdam, singapore)
    closed_path, closed_nm, closed_used = route_between_ports(
        rotterdam,
        singapore,
        closed={"suez", "bab_el_mandeb"},
    )
    assert "suez" in open_used
    assert "suez" not in closed_used
    assert "bab_el_mandeb" not in closed_used
    assert closed_nm > open_nm
    assert open_path != closed_path
    graph = load_graph()
    closed_lats = [graph["node_index"][node]["lat"] for node in closed_path]
    assert min(closed_lats) < -30
    assert "cape_of_good_hope" in closed_used or min(closed_lats) < -30
