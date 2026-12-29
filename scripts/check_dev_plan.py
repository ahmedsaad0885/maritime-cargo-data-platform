#!/usr/bin/env python3
"""Fail a Terraform JSON plan that is not the maritime lake and catalog.

Allows the data-lake module and, under module.analytics, the Glue catalog
database, external tables, the Athena workgroup, and named queries.
Refuses every IAM identity, every crawler, every Glue job, and every other
module. This project must not touch the airport project's resources.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LAKE_MANAGED = {
    "aws_s3_bucket",
    "aws_s3_bucket_versioning",
    "aws_s3_bucket_server_side_encryption_configuration",
    "aws_s3_bucket_ownership_controls",
    "aws_s3_bucket_public_access_block",
    "aws_s3_bucket_lifecycle_configuration",
    "aws_s3_bucket_policy",
    "aws_s3_object",
}
LAKE_DATA = {"aws_iam_policy_document"}
ANALYTICS_MANAGED = {
    "aws_glue_catalog_database",
    "aws_glue_catalog_table",
    "aws_athena_workgroup",
    "aws_athena_named_query",
}
SAFE_ACTIONS = {"no-op", "create", "update", "read"}
REQUIRED_FRAGMENTS = (
    "module.data_lake[0].aws_s3_bucket.lake",
    "module.analytics[0].aws_glue_catalog_database.this",
    "module.analytics[0].aws_athena_workgroup.this",
    'module.analytics[0].aws_glue_catalog_table.this["raw_ais_positions"]',
    'module.analytics[0].aws_glue_catalog_table.this["raw_ports"]',
)
FORBIDDEN_NAME_FRAGMENTS = (
    "ecom-737334244495",
    "ecom_737334244495",
)


def violations(plan: dict, *, expect_bucket: str | None = None, raw: str = "") -> list[str]:
    changes = plan.get("resource_changes")
    if changes is None:
        changes = []
    if not isinstance(changes, list):
        return ["resource_changes is not a list"]

    found: list[str] = []
    addresses: list[str] = []
    for change in changes:
        if not isinstance(change, dict):
            found.append("resource change is not an object")
            continue
        address = str(change.get("address", ""))
        addresses.append(address)
        mode = change.get("mode")
        resource_type = change.get("type")
        actions = (change.get("change") or {}).get("actions")
        if not isinstance(actions, list) or not actions:
            found.append(f"{address or '<missing address>'} has no actions")
            actions = []
        if any(action not in SAFE_ACTIONS for action in actions):
            found.append(f"{address} actions {actions}")
        if isinstance(resource_type, str) and resource_type.startswith("aws_iam_") and not (
            mode == "data" and resource_type in LAKE_DATA
        ):
            found.append(f"{address} ({mode} {resource_type})")
            continue
        if resource_type in {
            "aws_glue_crawler",
            "aws_glue_job",
            "aws_iam_openid_connect_provider",
            "aws_db_instance",
            "aws_vpc",
        }:
            found.append(f"{address} ({mode} {resource_type})")
            continue
        if address.startswith("module.data_lake"):
            if mode == "managed" and resource_type in LAKE_MANAGED:
                continue
            if mode == "data" and resource_type in LAKE_DATA:
                continue
            found.append(f"{address} ({mode} {resource_type})")
            continue
        if address.startswith("module.analytics"):
            if mode == "managed" and resource_type in ANALYTICS_MANAGED:
                continue
            found.append(f"{address} ({mode} {resource_type})")
            continue
        found.append(address or "<missing address>")

    for fragment in REQUIRED_FRAGMENTS:
        if not any(fragment in address for address in addresses):
            found.append(f"plan is missing {fragment}")
    if expect_bucket and expect_bucket not in raw:
        found.append(f"plan does not mention bucket {expect_bucket}")
    for banned in FORBIDDEN_NAME_FRAGMENTS:
        if banned in raw:
            found.append(f"plan mentions the airport project name {banned}")
    if "ship-737334244495-dev-lake" not in raw and expect_bucket:
        found.append("plan does not mention ship-737334244495-dev-lake")
    return found


def _change(address: str, mode: str, resource_type: str, actions: list[str] | None = None) -> dict:
    return {
        "address": address,
        "mode": mode,
        "type": resource_type,
        "change": {"actions": actions or ["create"]},
    }


def self_test() -> list[str]:
    errors = []
    bucket = "ship-737334244495-dev-lake"
    allowed = {
        "resource_changes": [
            _change("module.data_lake[0].aws_s3_bucket.lake", "managed", "aws_s3_bucket"),
            _change(
                "module.data_lake[0].data.aws_iam_policy_document.lake",
                "data",
                "aws_iam_policy_document",
                ["read"],
            ),
            _change(
                "module.analytics[0].aws_glue_catalog_database.this",
                "managed",
                "aws_glue_catalog_database",
            ),
            _change(
                "module.analytics[0].aws_athena_workgroup.this",
                "managed",
                "aws_athena_workgroup",
            ),
            _change(
                'module.analytics[0].aws_glue_catalog_table.this["raw_ais_positions"]',
                "managed",
                "aws_glue_catalog_table",
            ),
            _change(
                'module.analytics[0].aws_glue_catalog_table.this["raw_ports"]',
                "managed",
                "aws_glue_catalog_table",
            ),
        ]
    }
    raw = json.dumps(allowed) + bucket
    flagged = violations(allowed, expect_bucket=bucket, raw=raw)
    if flagged:
        errors.append(f"lake plus analytics plan was rejected: {flagged}")
    forbidden = [
        _change("module.analytics[0].aws_iam_role.glue", "managed", "aws_iam_role"),
        _change("module.analytics[0].aws_glue_job.silver", "managed", "aws_glue_job"),
        _change("aws_s3_bucket.outside", "managed", "aws_s3_bucket"),
        _change(
            "module.analytics[0].aws_iam_openid_connect_provider.github",
            "managed",
            "aws_iam_openid_connect_provider",
        ),
    ]
    for change in forbidden:
        if not violations({"resource_changes": [change]}, raw=bucket):
            errors.append(f"self-test allowed {change['address']}")
    airport = dict(allowed)
    if not violations(allowed, expect_bucket=bucket, raw=raw + "ecom-737334244495-dev-lake"):
        errors.append("self-test allowed an airport bucket name")
    lake_delete = {
        "resource_changes": [
            _change("module.data_lake[0].aws_s3_bucket.lake", "managed", "aws_s3_bucket", ["delete"])
        ]
    }
    if not violations(lake_delete, raw=bucket):
        errors.append("a lake delete was allowed")
    return errors


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        errors = self_test()
        if errors:
            print("Dev plan self-test failed:")
            for error in errors:
                print(f"  {error}")
            return 1
        print("Dev plan self-test ok.")
        return 0
    expect = None
    args: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--expect-bucket":
            i += 1
            if i >= len(argv):
                print("Missing value for --expect-bucket", file=sys.stderr)
                return 2
            expect = argv[i]
        else:
            args.append(argv[i])
        i += 1
    if len(args) != 1:
        print("usage: check_dev_plan.py PLAN.json [--expect-bucket NAME] | --self-test", file=sys.stderr)
        return 2
    path = Path(args[0])
    raw = path.read_text(encoding="utf-8")
    plan = json.loads(raw)
    found = violations(plan, expect_bucket=expect, raw=raw)
    if found:
        print("Plan is outside the dev guard:")
        for item in found:
            print(f"  {item}")
        return 1
    print("Plan matches the dev guard.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
