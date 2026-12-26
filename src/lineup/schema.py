"""Schema and cross-reference validation for Closura Lineup configs and compiled artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import jsonschema
import yaml

from lineup.design_replay import validate_experiment


def load_yaml(path: Path) -> Dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected YAML mapping")
    return data


def load_json(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected JSON object")
    return data


def validate_json_schema(instance: Dict[str, Any], schema_path: Path) -> List[str]:
    schema = load_json(schema_path)
    validator = jsonschema.Draft202012Validator(schema)
    errors = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{schema_path.name} @ {loc}: {err.message}")
    return errors


def validate_repo_configs(repo_root: Path) -> List[str]:
    errors: List[str] = []
    roles = load_yaml(repo_root / "config/roles.yaml")
    models = load_yaml(repo_root / "config/models.yaml")
    lenses = load_yaml(repo_root / "config/lenses.yaml")
    sources = load_yaml(repo_root / "config/sources.yaml")
    overrides = load_yaml(repo_root / "config/overrides.yaml")

    errors.extend(validate_json_schema(sources, repo_root / "schemas/sources.schema.json"))
    try:
        validate_experiment(load_yaml(repo_root / "config/design-replay.yaml"), roles, sources)
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"config/design-replay.yaml: {exc}")

    fm_path = repo_root / "config/failure-modes.yaml"
    if fm_path.exists():
        failure_modes = load_yaml(fm_path)
        errors.extend(validate_json_schema(failure_modes, repo_root / "schemas/failure-modes.schema.json"))

    role_map = roles.get("roles") or {}
    if not role_map:
        errors.append("config/roles.yaml: missing roles")
    lens_map = lenses.get("lenses") or {}
    if not lens_map:
        errors.append("config/lenses.yaml: missing lenses")

    for rname, rspec in role_map.items():
        weights = rspec.get("weights") or {}
        if not weights or sum(float(v) for v in weights.values()) <= 0:
            errors.append(f"config/roles.yaml: role {rname!r} weights must be non-empty and > 0")
        caps = rspec.get("max_effective_cents_per_turn") or {}
        for lname, lspec in lens_map.items():
            if lspec.get("mode") in ("cost_blind", "speed_first"):
                continue
            if lname not in caps:
                errors.append(f"config/roles.yaml: role {rname!r} missing cap for lens {lname!r}")

    model_map = models.get("models") or {}
    for mid, workflow in roles.get("design_workflows", {}).items():
        if mid not in model_map or (workflow.get("effort") and
                                    workflow["effort"] not in model_map[mid]["allowed_efforts"]):
            errors.append(f"config/roles.yaml: unknown workflow model or effort for {mid}")
    if not model_map:
        errors.append("config/models.yaml: missing models")
    for mid, mspec in model_map.items():
        ctx = mspec.get("context") or {}
        for k in ("max_context", "auto_compact_at", "hard_ceiling"):
            if not isinstance(ctx.get(k), int) or ctx[k] < 1000:
                errors.append(f"config/models.yaml: {mid}.context.{k} must be integer >= 1000")
        if isinstance(ctx.get("auto_compact_at"), int) and isinstance(ctx.get("hard_ceiling"), int):
            if ctx["auto_compact_at"] > ctx["hard_ceiling"]:
                errors.append(f"config/models.yaml: {mid} auto_compact_at > hard_ceiling")
        allowed = set(mspec.get("allowed_efforts") or [])
        banned = set(mspec.get("banned_efforts") or [])
        overlap = sorted(allowed & banned)
        if overlap:
            errors.append(f"config/models.yaml: {mid} efforts in both allowed and banned: {overlap}")
        providers = mspec.get("providers") or {}
        if not providers:
            errors.append(f"config/models.yaml: {mid} must define at least one provider mapping")

    for lname, lspec in lens_map.items():
        if lspec.get("mode") == "subscription_multipliers":
            for mid in (lspec.get("multipliers") or {}):
                if mid not in model_map:
                    errors.append(f"config/lenses.yaml: lens {lname} references unknown model {mid!r}")

    active_mode = (overrides.get("synthesis_mode") or {}).get("active")
    if active_mode not in {"3A", "3B", "3C"}:
        errors.append(f"config/overrides.yaml: synthesis_mode.active must be 3A/3B/3C, got {active_mode!r}")

    compiled_json = repo_root / "profiles/lineup.json"
    if compiled_json.exists():
        compiled = load_json(compiled_json)
        errors.extend(validate_json_schema(compiled, repo_root / "schemas/lineup.schema.json"))

    return errors
