"""Validator for the subset of JSON Schema used by the data contracts."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pipelines.datasets.common import load_json, repo_path


class ContractError(ValueError):
    """A record does not match its schema."""


def schema_path(name: str) -> Path:
    return repo_path("data", "schemas", "json", name)


@lru_cache(maxsize=None)
def load_schema(name: str) -> dict:
    return load_json(schema_path(name))


def validate(instance: object, schema: dict, path: str = "$") -> None:
    """Raise ``ContractError`` when ``instance`` does not match ``schema``."""
    _validate(instance, schema, schema, path)


def _validate(instance: object, schema: dict, root: dict, path: str) -> None:
    if "$ref" in schema:
        ref = schema["$ref"]
        prefix = "#/$defs/"
        if not ref.startswith(prefix):
            raise ContractError(f"{path}: unsupported ref {ref}")
        _validate(instance, root["$defs"][ref[len(prefix) :]], root, path)
        return
    expected = schema.get("type")
    if expected is not None:
        allowed = expected if isinstance(expected, list) else [expected]
        if not any(_is_type(instance, item) for item in allowed):
            raise ContractError(f"{path}: expected {allowed}, got {type(instance).__name__}")
        if instance is None:
            return
    if "const" in schema and instance != schema["const"]:
        raise ContractError(f"{path}: expected const {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        raise ContractError(f"{path}: {instance!r} is not in {schema['enum']}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            raise ContractError(f"{path}: shorter than minLength")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            raise ContractError(f"{path}: {instance!r} does not match {schema['pattern']}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            raise ContractError(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            raise ContractError(f"{path}: {instance} > maximum {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            raise ContractError(f"{path}: fewer than minItems")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(instance):
                _validate(item, item_schema, root, f"{path}[{index}]")
    if isinstance(instance, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in instance:
                raise ContractError(f"{path}: missing {key}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = set(instance) - set(properties)
            if extra:
                raise ContractError(f"{path}: unexpected keys {sorted(extra)}")
        for key, value in instance.items():
            if key in properties:
                _validate(value, properties[key], root, f"{path}.{key}")


def _is_type(instance: object, expected: str) -> bool:
    if expected == "object":
        return isinstance(instance, dict)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    return False
