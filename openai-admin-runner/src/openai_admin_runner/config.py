from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .schema import validate_config


class ConfigLoadError(Exception):
    pass


def load_desired_state(path: str | Path) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigLoadError(f"Config file does not exist: {config_path}")

    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigLoadError(f"Unable to parse YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigLoadError("Top-level YAML document must be an object")

    return validate_config(data)


def load_cost_center_map(path: str | Path) -> dict[str, Any]:
    map_path = Path(path)
    if not map_path.exists():
        raise ConfigLoadError(f"Cost center map does not exist: {map_path}")

    try:
        data = yaml.safe_load(map_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigLoadError(f"Unable to parse YAML map: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigLoadError("Cost center map must be a top-level object")

    return data
