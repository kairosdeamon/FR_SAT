"""Étape 3 — Couche vectorielle des coupes forestières.

À partir des masques de perturbation (étape 2) :
  1. vectorisation des pixels perturbés ;
  2. suppression des artefacts (< 500 m²) ;
  3. regroupement spatial des pertes à moins de 100 m de distance ;
  4. filtre BD Forêt v2 : conservation du seul milieu forestier, exclusion des
     catégories « sol forestier sans couvert » (FF0/FO0) et « autre » ;
  5. filtre d'aire minimale (>= 0,2 ha, aligné placette IFN) ;
  6. exclusion des incendies (BDIFF) : buffer circulaire proportionnel autour du
     centroïde de la commune de départ ; un polygone est incendié si la surface
     recoupant le buffer est >= 4 ha et >= 1 % de la superficie de l'incendie.
"""
from __future__ import annotations

import numpy as np
import rasterio.features
from shapely.geometry import Polygon, shape
from shapely.ops import transform as sh_transform, unary_union

from .config import resoudre

HA_M2 = 10_000.0


def vectoriser_masque(masque: np.ndarray, transform) -> list[Polygon]:
    formes = rasterio.features.shapes(
        masque.astype(np.uint8), mask=masque, transform=transform
    )
    return [shape(g) for g, v in formes if v == 1]


def supprimer_artefacts(polygones, min_m2: float = 500.0):
    return [p for p in polygones if p.area >= min_m2]


def regrouper(polygones, distance_m: float = 100.0):
    if not polygones:
        return []
    union = unary_union(polygones)
    amorti = union.buffer(distance_m / 2.0)
    resultat = amorti.buffer(-distance_m / 2.0)
    if resultat.is_empty:
        return []
    geoms = getattr(resultat, "geoms", None)
    return list(geoms) if geoms is not None else [resultat]


def filtrer_bd_foret(polygones, gdf_bd_foret):
    """Croisement avec BD Forêt v2 (déjà filtrée : forêt porteuse, hors FF0/FO0/autre)."""
    if gdf_bd_foret is None or gdf_bd_foret.empty:
        raise ValueError("BD Forêt v2 vide ou absente : filtrage forestier impossible.")
    union_forestiere = unary_union(gdf_bd_foret.geometry.values)
    resultat = []
    for p in polygones:
        coupe = p.intersection(union_forestiere)
        if not coupe.is_empty:
            resultat.append(coupe)
    return resultat


def filtrer_aire(polygones, aire_min_ha: float = 0.2):
    return [p for p in polygones if p.area >= aire_min_ha * HA_M2]


def buffers_incendies(gdf_bdiff):
    """Génère les buffers proportionnels aux superficies brûlées (BDIFF)."""
    import numpy as np

    geometries, dates, superficies = [], [], []
    for _, ligne in gdf_bdiff.iterrows():
        superficie = float(ligne["superficie_m2"])
        rayon = float(np.sqrt(superficie / np.pi))
        geometries.append(ligne.geometry.centroid.buffer(rayon))
        dates.append(ligne["annee"])
        superficies.append(superficie)
    return geometries, dates, superficies


def marquer_incendies(polygones, annee, gdf_bdiff,
                      ratio_min: float = 0.01, surface_min_ha: float = 4.0):
    """Renvoie un masque booléen : True = polygone attribué à un incendie."""
    if gdf_bdiff is None or gdf_bdiff.empty:
        return [False] * len(polygones)
    geometries, dates, superficies = buffers_incendies(gdf_bdiff)
    marque = [False] * len(polygones)
    for i, polygone in enumerate(polygones):
        for buffer_i, annee_i, superficie_i in zip(geometries, dates, superficies):
            if annee_i not in (annee, annee + 1):
                continue
            if not polygone.intersects(buffer_i):
                continue
            recoup = polygone.intersection(buffer_i).area
            if recoup >= surface_min_ha * HA_M2 and recoup / superficie_i >= ratio_min:
                marque[i] = True
                break
    return marque


def bd_foret_forestiere(chemin_gpkg, crs):
    """Charge BD Forêt v2 en excluant FF0/FO0 (sol forestier sans couvert) et landes."""
    import geopandas as gpd

    gdf = gpd.read_file(chemin_gpkg)
    if gdf.crs is None:
        gdf = gdf.set_crs(crs)
    else:
        gdf = gdf.to_crs(crs)
    colonne_code = next(
        (c for c in ("CODE_TFV", "code_tfv", "TFV", "tfv") if c in gdf.columns), None
    )
    if colonne_code is None:
        raise ValueError(
            "Colonne CODE_TFV introuvable dans BD Forêt v2 ; colonnes : "
            + ", ".join(gdf.columns)
        )
    exclus = ("FF0", "FO0")
    gdf = gdf[~gdf[colonne_code].astype(str).str.startswith(exclus)]
    return gdf


def coupes_forestieres(masques_par_annee, transform,
                       gdf_bd_foret, parametres: dict) -> dict[int, list]:
    """masques_par_annee : dict {annee: masque} ou itérable de (annee, masque)."""
    p = parametres
    items = (masques_par_annee.items() if hasattr(masques_par_annee, "items")
             else masques_par_annee)
    resultat = {}
    for annee, masque in items:
        polygones = vectoriser_masque(masque, transform)
        polygones = supprimer_artefacts(polygones, p["artefact_min_m2"])
        polygones = regrouper(polygones, p["regroupement_m"])
        polygones = filtrer_bd_foret(polygones, gdf_bd_foret)
        polygones = filtrer_aire(polygones, p["aire_min_ha"])
        resultat[annee] = polygones
    return resultat


def exclure_incendies(coupes: dict[int, list], gdf_bdiff, parametres: dict):
    resultat = {}
    for annee, polygones in coupes.items():
        marque = marquer_incendies(
            polygones, annee, gdf_bdiff,
            parametres["incendie_ratio_min"], parametres["incendie_surface_min_ha"],
        )
        resultat[annee] = [p for p, m in zip(polygones, marque) if not m]
    return resultat
