"""Load the organization profile (config/org.yaml or $ORG_CONFIG)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


@lru_cache(maxsize=4)
def load_config(path: str | None = None) -> dict:
    path = path or os.environ.get("ORG_CONFIG", "config/org.yaml")
    with open(_path(path)) as f:
        return yaml.safe_load(f)


def load_yaml(path: str | Path) -> dict:
    with open(_path(path)) as f:
        return yaml.safe_load(f)


def data_path(*parts: str) -> Path:
    return ROOT.joinpath(*parts)
