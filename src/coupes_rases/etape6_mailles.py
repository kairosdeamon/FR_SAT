"""Étape 6 — Carte du taux de coupes rases par maille hexagonale de 2 km.

  1. grille hexagonale (r = 1 km, espacement H/V = 2 km) sur l'emprise ;
  2. par maille : surface de couvert forestier (BD Forêt v2) et surface de coupes rases ;
  3. taux = surface coupée / surface forestière (NULL si boisement nul) ;
  4. mailles « forte pression » : taux > 4 % (≈ 2× la moyenne nationale de 2,1 %) ;
  5. agrégation des mailles contiguës, dissociation en entités disjointes,
     buffer 0,1 m, conservation des territoires > 5 000 ha, enveloppe convexe.
"""
from __future__ import annotations

import math

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Polygon, box

HA_M2 = 10_000.0


def grille_hexagonale(emprise: tuple[float, float, float, float],
                      rayon_km: float = 1.0, espacement_km: float = 2.0) -> gpd.GeoDataFrame:
    """Construction équivalente à l'outil QGIS « Créer une grille » (hexagones) :
    largeur d'hexagone = espacement horizontal, décalage de rang = espacement
    vertical, soit des mailles de ~346 ha pour 2 km / 2 km (aire de rapport
    344-347 ha reproduite)."""
    dx = espacement_km * 1000.0
    dy = espacement_km * 1000.0
    cote = dx / math.sqrt(3.0)
    demi_largeur = dx / 2.0
    xmin, ymin, xmax, ymax = emprise
    lignes = []
    rang = 0
    y = ymin
    while y <= ymax + dy:
        decalage = 0.0 if rang % 2 == 0 else demi_largeur
        x = xmin - dx + decalage
        while x <= xmax + dx:
            hexagone = Polygon([
                (x, y + cote),
                (x + demi_largeur, y + cote / 2.0),
                (x + demi_largeur, y - cote / 2.0),
                (x, y - cote),
                (x - demi_largeur, y - cote / 2.0),
                (x - demi_largeur, y + cote / 2.0),
            ])
            if hexagone.intersects(box(*emprise)):
                lignes.append(hexagone)
            x += dx
        y += dy
        rang += 1
    grille = gpd.GeoDataFrame(geometry=lignes, crs="EPSG:2154")
    grille["id_maille"] = grille.index
    return grille


def taux_par_maille(grille: gpd.GeoDataFrame, coupes_rases: gpd.GeoDataFrame,
                    gdf_forestier: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    mailles = grille.copy()
    mailles["superficie_ha"] = mailles.geometry.area / HA_M2
    forestier = gpd.clip(gdf_forestier, mailles.union_all()) if not gdf_forestier.empty else gdf_forestier
    coupes = coupes_rases.copy()
    coupes["geometry"] = coupes.geometry.buffer(0)

    def surface_interpolee(geometries, maille):
        if geometries.empty:
            return 0.0
        candidates = geometries[geometries.intersects(maille)]
        if candidates.empty:
            return 0.0
        return sum(g.intersection(maille).area for g in candidates) / HA_M2

    forestier_idx = forestier.sindex if hasattr(forestier, "sindex") else None
    surf_forest, surf_coupes = [], []
    for maille in mailles.geometry:
        surf_forest.append(surface_interpolee(forestier.geometry, maille))
        surf_coupes.append(surface_interpolee(coupes.geometry, maille))
    mailles["surf_forest_ha"] = np.round(surf_forest, 2)
    mailles["surf_coupes_ha"] = np.round(surf_coupes, 2)
    mailles["taux_coupes_pct"] = np.where(
        mailles["surf_forest_ha"] > 0,
        100.0 * mailles["surf_coupes_ha"] / mailles["surf_forest_ha"],
        np.nan,
    )
    return mailles


def territoires_forte_pression(mailles: gpd.GeoDataFrame, taux_seuil_pct: float = 4.0,
                               territoire_min_ha: float = 5000.0,
                               buffer_m: float = 0.1) -> gpd.GeoDataFrame:
    selection = mailles[mailles["taux_coupes_pct"] > taux_seuil_pct].copy()
    if selection.empty:
        return gpd.GeoDataFrame(columns=["superficie_ha", "geometry"], geometry="geometry", crs=mailles.crs)
    fusion = gpd.GeoDataFrame(
        geometry=[selection.union_all() if hasattr(selection, "union_all") else selection.unary_union],
        crs=mailles.crs,
    )
    geometrie_fusion = fusion.geometry.iloc[0]
    parties = list(getattr(geometrie_fusion, "geoms", None) or [geometrie_fusion])
    entites = gpd.GeoDataFrame(
        geometry=[p.buffer(buffer_m) for p in parties], crs=mailles.crs
    )
    entites["superficie_ha"] = entites.geometry.area / HA_M2
    entites = entites[entites["superficie_ha"] > territoire_min_ha].reset_index(drop=True)
    entites["geometry"] = entites.geometry.convex_hull
    entites["taux_moyen_pct"] = [
        float(np.nanmean(
            selection[selection.intersects(g)]["taux_coupes_pct"]
        )) for g in entites.geometry
    ]
    return entites.sort_values("superficie_ha", ascending=False).reset_index(drop=True)
