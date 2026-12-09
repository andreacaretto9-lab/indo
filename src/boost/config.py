from __future__ import annotations

import functools
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@functools.lru_cache
def cfg() -> dict:
    path = Path(os.environ.get("BOOST_CONFIG", ROOT / "config.yaml"))
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def escluso(email: str) -> bool:
    return (email or "").lower() in {e.lower() for e in cfg().get("escludi_email", [])}
