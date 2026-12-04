#!/usr/bin/env python3
"""Téléchargement de BD Forêt v2 (IGN) via l'API ouverte de la Géoplateforme.

Récupère l'édition 2-0 SHAPEFILE Lambert 93 du département demandé, extrait la
couche FORMATION_VEGETALE dans data/bd_foret_v2/ (chemin par défaut de
config.yaml) et supprime l'archive.

Extraction : nécessite py7zr (pip install py7zr, inclus dans requirements.txt).

Usage :
  python scripts/telecharger_bd_foret.py                 # Landes (D040) par défaut
  python scripts/telecharger_bd_foret.py --departement 40
  python scripts/telecharger_bd_foret.py --verifier
"""
import argparse
import re
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coupes_rases import config as cfg

RESOURCE = "https://data.geopf.fr/telechargement/resource/BDFORET"
ENTETES = {"User-Agent": "Mozilla/5.0 (FR_SAT pipeline)"}


def _lire(url: str) -> str:
    requete = urllib.request.Request(url, headers=ENTETES)
    with urllib.request.urlopen(requete, timeout=120) as reponse:
        return reponse.read().decode("utf-8", "replace")


def offrande_departement(departement: int) -> tuple[str, str]:
    """Renvoie (nom, edition) de l'offre 2-0 SHP LAMB93 du département."""
    motif = re.compile(r"BDFORET_2-0__SHP_LAMB93_D(\d{3})_(\d{4}-\d{2}-\d{2})")
    candidates = {}
    page = 1
    while True:
        xml = _lire(f"{RESOURCE}?page={page}&limit=100")
        for nom, edition in motif.findall(xml):
            if int(nom) == departement:
                candidates[edition] = nom
        pagecount = re.search(r'gpf_dl:pagecount="(\d+)"', xml)
        if pagecount is None or int(pagecount.group(1)) <= page:
            break
        page += 1
    if not candidates:
        raise RuntimeError(f"Aucune offre BD Forêt v2 pour le département {departement}")
    edition = max(candidates)
    return f"BDFORET_2-0__SHP_LAMB93_D{departement:03d}_{edition}", edition


def url_fichier(offrande: str) -> tuple[str, int]:
    xml = _lire(f"{RESOURCE}/{offrande}")
    liens = re.findall(r'href="([^"]+/download/[^"]+\.7z)"', xml)
    if not liens:
        raise RuntimeError(f"Pas de fichier .7z dans l'offre {offrande}")
    taille = re.search(r'gpf_dl:length="(\d+)"', xml)
    return liens[0], int(taille.group(1)) if taille else 0


def extraire(archive: Path, sortie: Path) -> Path:
    try:
        import py7zr
    except ImportError:
        raise SystemExit(
            "py7zr manquant : pip install py7zr (ou pip install -r requirements.txt)"
        )
    with tempfile.TemporaryDirectory() as tmp:
        with py7zr.SevenZipFile(archive) as z:
            z.extractall(tmp)
        formes = list(Path(tmp).rglob("FORMATION_VEGETALE.shp"))
        if not formes:
            raise RuntimeError("FORMATION_VEGETALE.shp introuvable dans l'archive")
        sortie.mkdir(parents=True, exist_ok=True)
        for composant in formes[0].parent.glob("FORMATION_VEGETALE.*"):
            shutil.copy2(composant, sortie / composant.name)
    return sortie / "FORMATION_VEGETALE.shp"


def telecharger(departement: int, garder_archive: bool = False) -> Path:
    chemin_config = cfg.resoudre(cfg.charger()["sources"]["bd_foret_v2"])
    dossier = chemin_config.parent
    cible_shp = dossier / "FORMATION_VEGETALE.shp"
    if cible_shp.exists():
        print(f"déjà présent : {cible_shp}")
        return cible_shp
    offrande, edition = offrande_departement(departement)
    url, taille = url_fichier(offrande)
    archive = dossier / f"{offrande}.7z"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        print(f"archive déjà présente : {archive}")
    else:
        print(f"téléchargement {offrande} ({taille / 1e6:.0f} Mo, édition {edition})")
        requete = urllib.request.Request(url, headers=ENTETES)
        with urllib.request.urlopen(requete, timeout=600) as reponse, \
                open(archive.with_suffix(".part"), "wb") as local:
            shutil.copyfileobj(reponse, local)
        archive.with_suffix(".part").rename(archive)
    chemin = extraire(archive, dossier)
    if not garder_archive:
        archive.unlink()
    return chemin


def verifier() -> int:
    chemin = cfg.resoudre(cfg.charger()["sources"]["bd_foret_v2"])
    if not chemin.exists():
        print(f"MANQUANT : {chemin}")
        return 1
    try:
        import geopandas as gpd

        gdf = gpd.read_file(chemin)
    except Exception as erreur:
        print(f"ILLISIBLE : {chemin} ({erreur})")
        return 1
    if "CODE_TFV" not in gdf.columns:
        print(f"Colonne CODE_TFV absente de {chemin}")
        return 1
    porteuse = ~gdf["CODE_TFV"].astype(str).str.startswith(("FF0", "FO0"))
    print(f"OK : {chemin} — {len(gdf)} polygones, "
          f"{gdf[porteuse].geometry.area.sum() / 1e4:,.0f} ha de forêt porteuse")
    return 0


def main():
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--departement", type=int, default=40,
                         help="numéro de département (défaut : 40, Landes)")
    parseur.add_argument("--garder-archive", action="store_true",
                         help="conserver l'archive .7z après extraction")
    parseur.add_argument("--verifier", action="store_true",
                         help="vérifier les données sans télécharger")
    arguments = parseur.parse_args()
    if arguments.verifier:
        sys.exit(verifier())
    try:
        chemin = telecharger(arguments.departement, arguments.garder_archive)
    except Exception as erreur:
        print(f"Échec : {erreur}\n"
              "Téléchargement manuel : https://data.geopf.fr/telechargement "
              "(rubrique BDFORET, format SHP)")
        sys.exit(1)
    print(f"prêt : {chemin}")
    verifier()


if __name__ == "__main__":
    main()
