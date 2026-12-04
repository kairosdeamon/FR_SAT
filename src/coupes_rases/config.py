"""Chargement de la configuration."""
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[2]


def charger(chemin: str | Path | None = None) -> dict:
    chemin = Path(chemin) if chemin else RACINE / "config.yaml"
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)


def resoudre(chemin: str | Path) -> Path:
    p = Path(chemin)
    return p if p.is_absolute() else RACINE / p
