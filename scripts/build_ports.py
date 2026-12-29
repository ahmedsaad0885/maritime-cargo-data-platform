#!/usr/bin/env python3
"""Curate about 200 major ports from the NGA World Port Index.

The official CSV is UpdatedPub150.csv from NGA Maritime Safety Information
(Pub 150). That work is a US government publication and is in the public
domain (17 U.S.C. § 105). This script does not download the file. Pass a
local copy with --wpi.

Country names in the World Port Index are mapped to ISO 3166-1 alpha-2
codes with data/reference/country_iso.csv. UN/LOCODE spaces are removed.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISO_PATH = ROOT / "data" / "reference" / "country_iso.csv"

# Always keep these UN/LOCODEs when they appear in the source, so the
# Rotterdam–Singapore teaching route and the chokepoint ports stay present.
MUST_KEEP = {
    "NLRTM",
    "SGKEP",
    "SGSIN",
    "CNSGH",
    "CNSHA",
    "CNNGB",
    "AEJEA",
    "EGPSD",
    "EGSUZ",
    "MAPTM",
    "ESALG",
    "PAPCN",
    "PAONX",
    "MYPKG",
    "LKCMB",
    "ZADUR",
    "ZACPT",
    "USNYC",
    "USLAX",
    "USHOU",
    "BRSSZ",
    "DEHAM",
    "BEANR",
    "GBFXT",
    "JPYOK",
    "KRPUS",
    "INNSA",
    "OMSOH",
    "IRBND",
    "DJJIB",
    "YEADE",
}

SIZE_RANK = {"Large": 0, "Medium": 1, "Small": 2, "Very Small": 3}


def load_iso(path: Path) -> dict[str, tuple[str, str]]:
    mapping: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            mapping[row["wpi_name"]] = (row["iso2"], row["iso_name"])
    return mapping


def yn(value: str) -> bool:
    return (value or "").strip().lower() == "yes"


def locode(raw: str) -> str:
    return (raw or "").replace(" ", "").strip().upper()


def facilities(row: dict[str, str]) -> dict[str, str]:
    size = (row.get("Harbor Size") or "").strip()
    large = size == "Large"
    container = yn(row.get("Facilities - Container", "")) or yn(row.get("Cranes Container", ""))
    bulk = yn(row.get("Facilities - Solid Bulk", ""))
    tanker = (
        yn(row.get("Facilities - Liquid Bulk", ""))
        or yn(row.get("Facilities - Oil Terminal", ""))
        or _positive(row.get("Oil Terminal Depth (m)"))
    )
    repair = (row.get("Repairs") or "").strip() in {"Major", "Moderate"} or (
        (row.get("Dry Dock") or "").strip() in {"Large", "Medium", "Small"}
    )
    bunker = yn(row.get("Supplies - Fuel Oil", "")) or yn(row.get("Supplies - Diesel Oil", ""))
    supplies = yn(row.get("Supplies - Provisions", "")) or yn(row.get("Supplies - Potable Water", ""))
    # Large harbours in the World Port Index often leave cargo-facility
    # fields as Unknown. For those rows, treat a Large harbour as able to
    # handle the cargo families this teaching model uses, unless the field
    # is explicitly No. The provenance note records that inference.
    if large:
        if (row.get("Facilities - Container") or "").strip() != "No":
            container = True
        if (row.get("Facilities - Solid Bulk") or "").strip() != "No":
            bulk = True
        if (row.get("Facilities - Liquid Bulk") or "").strip() != "No":
            tanker = True
        if (row.get("Repairs") or "").strip() not in {"None"}:
            repair = True
        if (row.get("Supplies - Fuel Oil") or "").strip() != "No":
            bunker = True
        supplies = True
    return {
        "container": _flag(container),
        "bulk": _flag(bulk),
        "tanker": _flag(tanker),
        "repair_yard": _flag(repair),
        "bunkering": _flag(bunker),
        "supplies": _flag(supplies),
    }


def _positive(value: str | None) -> bool:
    try:
        return float(value or 0) > 0
    except ValueError:
        return False


def _flag(value: bool) -> str:
    return "true" if value else "false"


def score(row: dict[str, str]) -> tuple:
    size = SIZE_RANK.get((row.get("Harbor Size") or "").strip(), 9)
    has_locode = 0 if locode(row.get("UN/LOCODE", "")) else 1
    fuel = 0 if yn(row.get("Supplies - Fuel Oil", "")) else 1
    repairs = 0 if (row.get("Repairs") or "").strip() in {"Major", "Moderate"} else 1
    return (has_locode, size, fuel, repairs, row.get("Main Port Name") or "")


def curate(rows: list[dict[str, str]], iso: dict[str, tuple[str, str]], limit: int) -> list[dict[str, str]]:
    usable = []
    missing_iso = set()
    for row in rows:
        code = locode(row.get("UN/LOCODE", ""))
        name = (row.get("Country Code") or "").strip()
        if name not in iso:
            missing_iso.add(name)
            continue
        lat = row.get("Latitude") or row.get("y")
        lon = row.get("Longitude") or row.get("x")
        try:
            latitude = float(lat)
            longitude = float(lon)
        except (TypeError, ValueError):
            continue
        if not code or len(code) != 5:
            continue
        usable.append((score(row), row, code, iso[name], latitude, longitude))
    if missing_iso:
        raise SystemExit(f"country_iso.csv is missing WPI names: {sorted(missing_iso)}")

    chosen: dict[str, dict[str, str]] = {}
    by_code = {item[2]: item for item in usable}
    for code in MUST_KEEP:
        if code in by_code:
            chosen[code] = _port_row(by_code[code])

    for item in sorted(usable, key=lambda entry: entry[0]):
        if len(chosen) >= limit:
            break
        code = item[2]
        if code in chosen:
            continue
        chosen[code] = _port_row(item)

    ports = sorted(chosen.values(), key=lambda row: row["unlocode"])
    if len(ports) < min(limit, 50):
        raise SystemExit(f"only curated {len(ports)} ports")
    return ports[:limit] if len(ports) > limit else ports


def _port_row(item: tuple) -> dict[str, str]:
    _score, row, code, (iso2, iso_name), latitude, longitude = item
    flags = facilities(row)
    return {
        "unlocode": code,
        "wpi_number": str(row.get("World Port Index Number") or "").split(".")[0],
        "name": (row.get("Main Port Name") or "").strip(),
        "country_iso2": iso2,
        "country_name": iso_name,
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "harbor_size": (row.get("Harbor Size") or "").strip(),
        **flags,
        "source": "NGA World Port Index Pub 150",
        "license": "public-domain-17-USC-105",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wpi", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "reference" / "ports.csv")
    args = parser.parse_args(argv)
    iso = load_iso(ISO_PATH)
    with args.wpi.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    ports = curate(rows, iso, args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(ports[0])
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(ports)
    print(f"wrote {len(ports)} ports to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
