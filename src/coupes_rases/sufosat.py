"""
Voie rapide SUFOSAT — dates de coupe par pixel (Sentinel-1, 2018-2025).

Le produit SUFOSAT v3.0.1 (THEIA / CESBIO) fournit pour la France
métropolitaine un raster national de dates de coupe à 10 m (encodage YYDDD :
YY = année - 2000, DDD = jour de l'année, 0 = pas de coupe détectée) et un
raster de probabilité en pourcentage. Il remplace les étapes 1 et 2 de la
chaîne FORMS-T : les masques annuels dérivés des dates alimentent directement
l'étape 3 (filtres BD Forêt v2, aires minimales, exclusion des incendies).

Accès :
  * STAC THEIA-MTD : https://api.datastore-mtd.theia.data-terra.org
  * STAC teledetection : https://api.stac.teledetection.fr
    (collection `sufosat`, item `v3-0-1_20180101_20250901`, assets `dates`
    et `proba`) — lecture COG par fenêtre, authentification DataTerra/ORCID
    via le paquet `teledetection` (gérée par etape1_hauteur.lire_fenetre).
  * Zenodo : https://zenodo.org/records/15004634 (téléchargement manuel du
    raster de dates, ~250 Mo) ; passer le chemin local à lire_dates.

Deux conventions de découpage annuel :
  * "mai_sept" (défaut, alignée sur la chaîne FORMS-T dont les campagnes
    couvrent mai-septembre) : une coupe datée de janvier à septembre de
    l'année a est rattachée au couple (a-1, a) ; d'octobre à décembre, au
    couple (a, a+1) ;
  * "calendrier" : la coupe est rattachée à son année civile.

Écarts connus vis-à-vis de la chaîne FORMS-T (voir docs/methodologie.md,
section « voie rapide ») : détection radar (précision 99,4 %, rappel 80,9 %),
aire minimale de mapping 0,1 ha, dates fiables au mois près, série au delà de
2024 (jusqu'à septembre 2025) contre 2018-2024 pour FORMS-T.
"""
from __future__ import annotations

import datetime

import numpy as np

from . import etape1_hauteur

STAC_URLS = (
    "https://api.datastore-mtd.theia.data-terra.org",
    "https://api.stac.teledetection.fr",
)
COLLECTION = "sufosat"
ITEM = "v3-0-1_20180101_20250901"
BASE_S3 = "https://s3-data.meso.umontpellier.fr/sm1-gdc-ext/sufosat"
URL_DATES = f"{BASE_S3}/forest-clearcuts_mainland-france_sufosat_dates_v3_set25.tif"
URL_PROBA = f"{BASE_S3}/forest-clearcuts_mainland-france_sufosat_prob_v3_set25.tif"

_CONVENTIONS = ("mai_sept", "calendrier")


def assets_sufosat() -> dict[str, str]:
    """Renvoie les href des assets (dates, proba) via le premier STAC joignable."""
    import pystac_client

    derniere_erreur = None
    for url in STAC_URLS:
        try:
            api = pystac_client.Client.open(url)
            collection = api.get_collection(COLLECTION)
            for item in collection.get_items():
                if item.id == ITEM:
                    return {nom: asset.href for nom, asset in item.assets.items()}
            return {nom: asset.href for nom, asset in item.assets.items()}
        except Exception as erreur:
            derniere_erreur = erreur
    raise RuntimeError(
        f"Collection {COLLECTION} inaccessible sur {STAC_URLS} : {derniere_erreur}"
    )


def lire_dates(bbox: tuple[float, float, float, float], chemin: str | None = None):
    """Lit une fenêtre du raster de dates (bbox exprimée dans le CRS du raster)."""
    return etape1_hauteur.lire_fenetre(chemin or URL_DATES, bbox)


def lire_probabilites(bbox: tuple[float, float, float, float], chemin: str | None = None):
    return etape1_hauteur.lire_fenetre(chemin or URL_PROBA, bbox)


def decoder_dates(tableau: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sépare l'encodage YYDDD en (année, jour de l'année) ; 0 = pas de coupe."""
    valeur = np.asarray(tableau).astype(np.int64)
    valide = valeur > 0
    annees = np.where(valide, 2000 + valeur // 1000, 0).astype(np.int16)
    jours = np.where(valide, valeur % 1000, 0).astype(np.int16)
    return annees, jours


def _paire_annuelle(annee: int, jour: int, convention: str) -> int:
    date = datetime.date(annee, 1, 1) + datetime.timedelta(days=jour - 1)
    if convention == "calendrier":
        return date.year
    return date.year - 1 if date.month <= 9 else date.year


def masques_annuels(
    tableau_dates: np.ndarray,
    annee_min: int,
    annee_max: int,
    convention: str = "mai_sept",
    probabilites: np.ndarray | None = None,
    seuil_proba_pct: float | None = None,
) -> dict[int, np.ndarray]:
    """Masques booléens de coupe par couple d'années (clé = annee_debut).

    annee_min et annee_max sont inclusifs ; en convention mai_sept la clé n
    correspond au couple de campagnes (n, n+1), en convention calendrier elle
    correspond à l'année civile de la coupe. Si `probabilites` et
    `seuil_proba_pct` sont fournis, les détections sous le seuil sont écartées.
    """
    if convention not in _CONVENTIONS:
        raise ValueError(f"convention inconnue : {convention} (attendu parmi {_CONVENTIONS})")
    annees, jours = decoder_dates(tableau_dates)
    valide = annees > 0
    if probabilites is not None and seuil_proba_pct is not None:
        valide &= np.asarray(probabilites) >= seuil_proba_pct
    cles = np.unique(np.stack([annees[valide], jours[valide]], axis=1), axis=0)
    table = np.full(25400, -1, dtype=np.int32)
    for annee, jour in cles:
        table[(int(annee) - 2000) * 1000 + int(jour)] = _paire_annuelle(
            int(annee), int(jour), convention
        )
    index = (annees.astype(np.int32) - 2000) * 1000 + jours
    index[~valide] = 0
    paire = table[index]
    paire[~valide] = -1
    masques = {}
    for annee_debut in range(annee_min, annee_max + 1):
        masque = paire == annee_debut
        if masque.any():
            masques[annee_debut] = masque
    return masques
