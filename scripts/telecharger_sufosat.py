#!/usr/bin/env python3
"""Téléchargement des rasters SUFOSAT depuis Zenodo (record 15004634).

Récupère les fichiers du record et les dépose sous data/sufosat/ avec les noms
attendus par config.yaml : sufosat_dates.tif et sufosat_proba.tif.

Le sandbox ne joint pas zenodo.org (403) : exécuter ce script depuis une
machine avec un accès internet normal.

Usage :
  python scripts/telecharger_sufosat.py                # dates + proba
  python scripts/telecharger_sufosat.py --dates-only   # dates uniquement
  python scripts/telecharger_sufosat.py --verifier     # contrôle des fichiers
"""
import argparse
import json
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coupes_rases import config as cfg

RECORD_API = "https://zenodo.org/api/records/15004634"
ENTETES = {"User-Agent": "Mozilla/5.0 (FR_SAT pipeline)"}


def fichiers_record() -> list[dict]:
    requete = urllib.request.Request(RECORD_API, headers=ENTETES)
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        metadonnees = json.loads(reponse.read().decode("utf-8"))
    return metadonnees.get("files", [])


def nom_cible(nom_fichier: str) -> str:
    bas = nom_fichier.lower()
    if "prob" in bas:
        return "sufosat_proba.tif"
    return "sufosat_dates.tif"


def telecharger(dates_only: bool = False) -> list[Path]:
    dossier = cfg.resoudre(cfg.charger()["sources"]["sufosat_dates"]).parent
    dossier.mkdir(parents=True, exist_ok=True)
    fichiers = fichiers_record()
    if not fichiers:
        raise RuntimeError("Aucun fichier listé dans le record Zenodo 15004634")
    telecharges = []
    for fichier in fichiers:
        nom, url = fichier["key"], fichier["links"]["self"]
        cible = dossier / nom_cible(nom)
        if dates_only and cible.name != "sufosat_dates.tif":
            continue
        if cible.exists():
            print(f"  déjà présent : {cible}")
        else:
            print(f"  téléchargement {nom} -> {cible} "
                  f"({fichier.get('size', 0) / 1e6:.0f} Mo)")
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=ENTETES), timeout=600
            ) as reponse, open(cible.with_suffix(".part"), "wb") as local:
                shutil.copyfileobj(reponse, local)
            cible.with_suffix(".part").rename(cible)
        telecharges.append(cible)
    return telecharges


def verifier() -> int:
    dates = cfg.resoudre(cfg.charger()["sources"]["sufosat_dates"])
    proba = cfg.resoudre(cfg.charger()["sources"]["sufosat_proba"])
    code = 0
    if dates.exists():
        print(f"OK dates : {dates} ({dates.stat().st_size / 1e6:.0f} Mo)")
    else:
        print(f"MANQUANT : {dates}")
        code = 1
    if proba.exists():
        print(f"OK proba : {proba} ({proba.stat().st_size / 1e6:.0f} Mo)")
    else:
        print(f"optionnel manquant : {proba}")
    return code


def main():
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--dates-only", action="store_true",
                         help="ne télécharger que le raster de dates")
    parseur.add_argument("--verifier", action="store_true",
                         help="vérifier la présence des fichiers sans télécharger")
    arguments = parseur.parse_args()
    if arguments.verifier:
        sys.exit(verifier())
    try:
        telecharges = telecharger(arguments.dates_only)
    except Exception as erreur:
        print(f"Échec : {erreur}\n"
              "Téléchargement manuel : https://zenodo.org/records/15004634 "
              "(renommer sufosat_dates.tif dans data/sufosat/)")
        sys.exit(1)
    for chemin in telecharges:
        print(f"prêt : {chemin}")
    verifier()


if __name__ == "__main__":
    main()
