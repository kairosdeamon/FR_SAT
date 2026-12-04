"""Étape 1 — Accès aux cartes de hauteur FORMS-T (2018-2024, 10 m, hauteurs en cm).

Deux accès possibles :
  * STAC THEIA (https://api.stac.teledetection.fr, collection `forms-t`) : un COG national
    par année (asset `height`). Lecture distante par fenêtre (rasterio / HTTP range),
    authentification DataTerra/ORCID via le paquet `teledetection`.
  * Fichiers locaux téléchargés depuis Zenodo (https://zenodo.org/records/15489231)
    : passer un répertoire contenant Height_mavg_{annee}.tif.

Les cartes publiées sont déjà des médianes de 9 prédictions lissées (Mann-Kendall) :
l'étape 1 du rapport est donc couverte sans ré-entraîner le modèle.
"""
from pathlib import Path

import rasterio
from rasterio.windows import from_bounds

STAC_URL = "https://api.stac.teledetection.fr"
COLLECTION = "forms-t"

URLS_HAUTEUR = {
    annee: f"https://s3-data.meso.umontpellier.fr/sm1-gdc-ext/forms-t/Height_maps/Height_mavg_{annee}.tif"
    for annee in range(2018, 2025)
}


def assets_hauteur():
    import pystac_client

    api = pystac_client.Client.open(STAC_URL)
    collection = api.get_collection(COLLECTION)
    return {
        item.id.split("-")[-1]: item.assets["height"].href
        for item in collection.get_items()
    }


def href_hauteur(annee: int) -> str:
    return URLS_HAUTEUR[annee]


def signer_url(url: str) -> str:
    """Signe une URL distante via teledetection si installé (sinon inchangée)."""
    if str(url).startswith("http"):
        try:
            import teledetection

            try:
                return teledetection.sign_inplace(url)
            except TypeError:
                teledetection.sign_inplace()
        except ImportError:
            pass
    return url


def lire_fenetre(url: str, bbox: tuple[float, float, float, float]):
    """Lit une fenêtre d'un COG distant (auth gérée par teledetection si installé)."""
    url = signer_url(url)
    with rasterio.open(url) as src:
        fenetre = from_bounds(*bbox, transform=src.transform)
        donnees = src.read(1, window=fenetre)
        profil = src.profile.copy()
        profil.update(
            height=donnees.shape[0], width=donnees.shape[1],
            transform=src.window_transform(fenetre), count=1, driver="GTiff",
        )
    return donnees, profil


def exporter_fenetres(annees, bbox, sortie_dir: str | Path):
    """Télécharge les fenêtres bbox pour chaque année et les sauvegarde en GeoTIFF."""
    sortie_dir = Path(sortie_dir)
    sortie_dir.mkdir(parents=True, exist_ok=True)
    sorties = {}
    for annee in annees:
        donnees, profil = lire_fenetre(href_hauteur(annee), bbox)
        chemin = sortie_dir / f"height_{annee}.tif"
        with rasterio.open(chemin, "w", **profil) as dst:
            dst.write(donnees, 1)
        sorties[annee] = chemin
    return sorties


def chemins_locaux(repertoire: str | Path, annees):
    repertoire = Path(repertoire)
    chemins = {a: repertoire / f"Height_mavg_{a}.tif" for a in annees}
    manquants = [str(c) for c in chemins.values() if not c.exists()]
    if manquants:
        raise FileNotFoundError(
            "Cartes FORMS-T manquantes (téléchargeables sur Zenodo record 15489231) : "
            + ", ".join(manquants)
        )
    return chemins
