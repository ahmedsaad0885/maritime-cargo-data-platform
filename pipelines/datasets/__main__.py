"""Generate the synthetic maritime dataset.

Examples:

    python -m pipelines.datasets maritime --scale small --seed 42 --all-days --output data/generated/maritime
    python -m pipelines.datasets maritime --scale mega --seed 42 --date 2026-01-01 --output data/generated/maritime-mega

Flags override environment variables, which override the scale preset.
``DATASET_SEED`` sets the seed. ``MARITIME_SHIPS``, ``MARITIME_PORTS``, and
``MARITIME_DAYS`` override the preset. ``MARITIME_SCALE`` chooses the preset
when ``--scale`` is omitted.

The small, medium, and mega presets stay configurable. Mega is not confirmed.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from pathlib import Path

from pipelines.datasets.common import repo_path
from pipelines.datasets.maritime import (
    SCALES,
    day_index_for_date,
    generate_flat,
    maritime_params,
    write_partitioned,
)
from pipelines.datasets.common import write_ndjson
import json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipelines.datasets")
    sub = parser.add_subparsers(dest="command", required=True)
    maritime = sub.add_parser("maritime", help="Generate the maritime cargo simulation.")
    maritime.add_argument("--scale", choices=tuple(sorted(SCALES)))
    maritime.add_argument("--seed", type=int)
    maritime.add_argument("--ships", type=int)
    maritime.add_argument("--ports", type=int)
    maritime.add_argument("--days", type=int)
    maritime.add_argument("--output", type=Path)
    day = maritime.add_mutually_exclusive_group()
    day.add_argument("--day-index", type=int)
    day.add_argument("--date")
    day.add_argument("--all-days", action="store_true")
    day.add_argument("--reference-only", action="store_true")
    maritime.add_argument("--skip-reference", action="store_true")
    maritime.add_argument("--flat", action="store_true", help="Write one NDJSON file per stream.")
    args = parser.parse_args(argv)
    try:
        params = _params(args)
        output = args.output or repo_path("data", "generated", "maritime")
        if args.flat:
            streams, manifest = generate_flat(params)
            Path(output).mkdir(parents=True, exist_ok=True)
            for name, records in streams.items():
                write_ndjson(Path(output) / f"{name}.ndjson", records)
            (Path(output) / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote maritime scale={params.scale} seed={params.seed} to {output}")
            print(", ".join(f"{name}={count}" for name, count in manifest["counts"].items()))
            return 0
        if params.scale == "mega" and not any(
            [args.day_index is not None, bool(args.date), args.all_days, args.reference_only]
        ):
            raise ValueError("mega writes one day at a time; pass --day-index, --date, --all-days, or --reference-only")
        day_index = None
        if args.date:
            day_index = day_index_for_date(params, args.date)
        elif args.day_index is not None:
            if args.day_index < 0 or args.day_index >= params.days:
                raise ValueError(f"day-index {args.day_index} is outside 0..{params.days - 1}")
            day_index = args.day_index
        elif not args.all_days and not args.reference_only:
            # Default small/medium runs write every day in the horizon.
            day_index = None
        manifest = write_partitioned(
            params,
            Path(output),
            day_index=None if args.all_days or args.reference_only or day_index is None else day_index,
            reference_only=args.reference_only,
            skip_reference=args.skip_reference,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"Wrote maritime scale={manifest['scale']} seed={manifest['seed']} to {output}"
    )
    print(", ".join(f"{name}={count}" for name, count in manifest["counts"].items()))
    print(", ".join(f"{name}_bytes={size}" for name, size in manifest["bytes"].items()))
    return 0


def _params(args: argparse.Namespace):
    scale = args.scale or os.environ.get("MARITIME_SCALE") or "small"
    seed = args.seed if args.seed is not None else int(os.environ.get("DATASET_SEED", "42"))
    params = maritime_params(scale, seed)
    return replace(
        params,
        ships=_override(args.ships, "MARITIME_SHIPS", params.ships),
        ports=_override(args.ports, "MARITIME_PORTS", params.ports),
        days=_override(args.days, "MARITIME_DAYS", params.days),
    )


def _override(flag: int | None, env_name: str, preset: int) -> int:
    if flag is not None:
        return flag
    env = os.environ.get(env_name)
    if env:
        return int(env)
    return preset


if __name__ == "__main__":
    raise SystemExit(main())
