"""Project paths, YAML config and secrets."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def load_config(path: Path | None = None) -> dict[str, Any]:
    path = path or ROOT / "config" / "config.yaml"
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


CONFIG: dict[str, Any] = load_config()


def data_path(*parts: str) -> Path:
    """Path under data/, creating the parent directory."""
    p = ROOT.joinpath("data", *parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def tomtom_api_key() -> str:
    key = os.getenv("TOMTOM_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "TOMTOM_API_KEY is not set. Copy .env.example to .env and paste "
            "your key from https://developer.tomtom.com/"
        )
    return key
