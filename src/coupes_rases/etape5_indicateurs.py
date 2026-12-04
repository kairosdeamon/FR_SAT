"""Étape 5 — Indicateurs par année et par zonage.

Indicateurs du rapport : surface totale, nombre, taille moyenne (± écart-type),
coupes >= 10 ha et >= 25 ha. Croisements : intersecter la couche des coupes rases
avec n'importe quelle couche d'enjeux (forêts publiques ONF, Natura 2000, parcs,
ripisylve, pentes fortes, forêts anciennes...).
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

HA_M2 = 10_000.0


def indicateurs_annuels(coupes_rases: gpd.GeoDataFrame) -> pd.DataFrame:
    lignes = []
    for (debut, fin), groupe in coupes_rases.groupby(["annee_debut", "annee_fin"]):
        surfaces = groupe["surface_ha"].to_numpy()
        lignes.append({
            "annee_debut": debut,
            "annee_fin": fin,
            "surface_totale_ha": round(surfaces.sum(), 1),
            "nombre": len(groupe),
            "surface_moyenne_ha": round(surfaces.mean(), 3) if len(surfaces) else 0.0,
            "surface_ecart_type_ha": round(float(np.std(surfaces)), 3) if len(surfaces) else 0.0,
            "surface_ge_10ha": round(surfaces[surfaces >= 10].sum(), 1),
            "nombre_ge_10ha": int((surfaces >= 10).sum()),
            "surface_ge_25ha": round(surfaces[surfaces >= 25].sum(), 1),
            "nombre_ge_25ha": int((surfaces >= 25).sum()),
        })
    return pd.DataFrame(lignes).sort_values("annee_debut").reset_index(drop=True)


def indicateurs_par_zonage(coupes_rases: gpd.GeoDataFrame, gdf_zonage: gpd.GeoDataFrame,
                           colonne_groupe: str | None = None) -> pd.DataFrame:
    if coupes_rases.empty:
        return pd.DataFrame()
    union_zonage = gdf_zonage.union_all() if hasattr(gdf_zonage, "union_all") else gdf_zonage.unary_union
    intersectees = coupes_rases[coupes_rases.intersects(union_zonage)].copy()
    intersectees["geometry"] = intersectees.geometry.intersection(union_zonage)
    intersectees["surface_ha"] = intersectees.geometry.area / HA_M2
    intersectees = intersectees[intersectees["surface_ha"] > 0]
    if colonne_groupe and colonne_groupe in gdf_zonage.columns:
        jointure = gpd.sjoin(
            intersectees, gdf_zonage[[colonne_groupe, "geometry"]],
            how="left", predicate="intersects",
        )
        groupes = [colonne_groupe, "annee_debut", "annee_fin"]
    else:
        jointure = intersectees
        groupes = ["annee_debut", "annee_fin"]
    lignes = []
    for cle, groupe in jointure.groupby(groupes):
        surfaces = groupe["surface_ha"].to_numpy()
        ligne = {}
        valeurs = cle if isinstance(cle, tuple) else (cle,)
        for nom, valeur in zip(groupes, valeurs):
            ligne[nom] = valeur
        ligne.update({
            "surface_totale_ha": round(surfaces.sum(), 1),
            "nombre": len(groupe),
            "surface_moyenne_ha": round(surfaces.mean(), 3) if len(surfaces) else 0.0,
            "surface_ecart_type_ha": round(float(np.std(surfaces)), 3) if len(surfaces) else 0.0,
        })
        lignes.append(ligne)
    return pd.DataFrame(lignes)
