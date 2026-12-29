#!/usr/bin/env python3
"""Structure checks that do not need AWS credentials."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "README.md",
    "LICENSE",
    "Makefile",
    "pyproject.toml",
    "docs/architecture.md",
    "docs/reference-data.md",
    "docs/generator.md",
    "docs/runbook.md",
    "infra/main.tf",
    "infra/envs/dev/terraform.tfvars",
    "infra/envs/dev/backend.hcl",
    "infra/modules/analytics/tables.json",
    "data/reference/ports.csv",
    "data/reference/sea_lanes.json",
    "data/reference/country_rules.csv",
    "config/platform.json",
    "scripts/land_dev_maritime.py",
    "scripts/dev_state_bucket.sh",
    "scripts/check_dev_plan.py",
    "scripts/check_catalog_contract.py",
    ".github/workflows/ci.yml",
    ".github/workflows/pipelines.yml",
    ".github/workflows/dev-maritime-lake.yml",
    ".github/workflows/land-dev-maritime.yml",
]

SKIP_DIRS = {".git", ".terraform", ".venv", "venv", "__pycache__", ".build"}
TEXT_SUFFIXES = {".md", ".tf", ".py", ".json", ".yml", ".yaml", ".ndjson", ".hcl", ".txt", ".tfvars", ".csv"}
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SECRETS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"aws_secret_access_key\s*=\s*['\"][A-Za-z0-9/+=]{20,}"),
]


def _rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def _iter_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def check_required() -> list[str]:
    return [f"missing required file: {item}" for item in REQUIRED if not (ROOT / item).is_file()]


def check_json() -> list[str]:
    errors = []
    for path in _iter_files():
        name = path.name
        if path.suffix == ".json" or name.endswith(".ndjson"):
            text = path.read_text(encoding="utf-8")
            try:
                if name.endswith(".ndjson"):
                    for number, line in enumerate(text.splitlines(), start=1):
                        if line.strip():
                            json.loads(line)
                else:
                    json.loads(text)
            except json.JSONDecodeError as exc:
                errors.append(f"invalid JSON {_rel(path)}:{exc.lineno}: {exc.msg}")
    return errors


def check_links() -> list[str]:
    errors = []
    for path in _iter_files():
        if path.suffix != ".md":
            continue
        for match in LINK.finditer(path.read_text(encoding="utf-8")):
            raw = match.group(1).strip().split()[0].strip("<>")
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            target = raw.split("#", 1)[0]
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"broken link {_rel(path)} -> {raw}")
    return errors


def check_secrets() -> list[str]:
    errors = []
    for path in _iter_files():
        if path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in SECRETS:
            if pattern.search(text):
                errors.append(f"possible secret in {_rel(path)} ({pattern.pattern})")
    return errors


def _assignments(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        match = re.match(r"^([A-Za-z0-9_]+)\s*=\s*(.+)$", line)
        if not match:
            continue
        found[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return found


def check_dev_scope() -> list[str]:
    tfvars = (ROOT / "infra/envs/dev/terraform.tfvars").read_text(encoding="utf-8")
    backend = (ROOT / "infra/envs/dev/backend.hcl").read_text(encoding="utf-8")
    tf_values = _assignments(tfvars)
    be_values = _assignments(backend)
    errors = []
    expected_tf = {
        "aws_region": "eu-north-1",
        "environment": "dev",
        "name_prefix": "ship-737334244495",
        "enable_data_lake": "true",
        "enable_analytics": "true",
        "athena_bytes_scanned_cutoff_per_query": "5368709120",
    }
    expected_be = {
        "bucket": "ship-737334244495-dev-tfstate",
        "key": "maritime-cargo-data-platform/dev/terraform.tfstate",
        "region": "eu-north-1",
        "encrypt": "true",
        "use_lockfile": "true",
    }
    for key, expected in expected_tf.items():
        if tf_values.get(key) != expected:
            errors.append(f"terraform.tfvars {key}={tf_values.get(key)!r}, expected {expected!r}")
    for key, expected in expected_be.items():
        if be_values.get(key) != expected:
            errors.append(f"backend.hcl {key}={be_values.get(key)!r}, expected {expected!r}")
    assigned = " ".join(list(tf_values.values()) + list(be_values.values()))
    if "ecom-737334244495" in assigned:
        errors.append("dev config must not reuse the airport project prefix")
    if "us-east-1" in tfvars or "us-east-1" in backend:
        errors.append("dev tfvars and backend.hcl must not use us-east-1")
    return errors


def check_workflows() -> list[str]:
    errors = []
    lake = (ROOT / ".github/workflows/dev-maritime-lake.yml").read_text(encoding="utf-8")
    land = (ROOT / ".github/workflows/land-dev-maritime.yml").read_text(encoding="utf-8")
    for banned in ("id-token:", "role-to-assume"):
        if banned in lake or banned in land:
            errors.append(f"workflow contains {banned}")
    for required in (
        "workflow_dispatch:",
        "pull_request:",
        "apply-dev-maritime-lake",
        "force-skip-oidc",
        "allowed-account-ids",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "ship-737334244495-dev-lake",
        "Add the repository secrets AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY",
        "if: github.event_name == 'workflow_dispatch' && github.event.inputs.confirm == 'apply-dev-maritime-lake' && github.ref != 'refs/heads/main'",
        "if: github.event_name == 'workflow_dispatch' && github.event.inputs.confirm == 'apply-dev-maritime-lake' && github.ref == 'refs/heads/main'",
    ):
        if required not in lake:
            errors.append(f"dev-maritime-lake workflow is missing {required}")
    if lake.count("terraform -chdir=infra apply") != 1:
        errors.append("dev-maritime-lake workflow must contain exactly one terraform apply")
    for required in (
        "workflow_dispatch:",
        "land-dev-maritime",
        "max-parallel: 20",
        "force-skip-oidc",
        "AWS_ACCESS_KEY_ID",
        "Add the repository secrets AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY",
        "if: github.event.inputs.confirm == 'land-dev-maritime' && github.ref != 'refs/heads/main'",
        "if: github.event.inputs.confirm == 'land-dev-maritime' && github.ref == 'refs/heads/main'",
    ):
        if required not in land:
            errors.append(f"land-dev-maritime workflow is missing {required}")
    if "pull_request:" in land:
        errors.append("land-dev-maritime workflow must not run on a pull request")
    if "terraform" in land:
        errors.append("land-dev-maritime workflow must not run Terraform")
    return errors


def self_test_guards() -> list[str]:
    errors = []
    checks = (
        ([sys.executable, str(ROOT / "scripts/check_dev_plan.py"), "--self-test"], "dev plan"),
        ([sys.executable, str(ROOT / "scripts/check_catalog_contract.py")], "catalog contract"),
        ([sys.executable, str(ROOT / "scripts/land_dev_maritime.py"), "self-test"], "landing"),
    )
    for args, label in checks:
        checked = subprocess.run(args, capture_output=True, text=True, check=False)
        if checked.returncode != 0:
            errors.append(checked.stdout.strip() or checked.stderr.strip() or f"{label} check failed")
    parsed = subprocess.run(
        ["bash", str(ROOT / "scripts/dev_state_bucket.sh"), "parse"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if parsed.returncode != 0 or parsed.stdout.strip() != "ship-737334244495-dev-tfstate eu-north-1":
        errors.append(f"state bucket parse failed: {parsed.stdout!r} {parsed.stderr!r}")
    return errors


def main() -> int:
    errors = (
        check_required()
        + check_json()
        + check_links()
        + check_secrets()
        + check_dev_scope()
        + check_workflows()
        + self_test_guards()
    )
    if errors:
        print("Repository check failed:")
        for error in errors:
            print(f"  {error}")
        return 1
    print("Repository check ok.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
