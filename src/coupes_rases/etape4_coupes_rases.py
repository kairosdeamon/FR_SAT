"""Étape 4 — Couche vectorielle des coupes rases.

Pour chaque polygone de coupe forestière de l'année n -> n+1 :
  * hauteur médiane résiduelle = médiane des hauteurs h[n+1] des pixels du polygone ;
  * classé coupe rase si hauteur médiane résiduelle <= 8 m.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import rasterio
from shapely.geometry import mapping
from rasterio.features import geometry_mask


def hauteur_residuelle(polygone, raster_hauteur, annee_fin: int) -> float:
    with rasterio.open(raster_hauteur) as src:
        masque = geometry_mask(
            [mapping(polygone)],
            out_shape=(src.height, src.width),
            transform=src.transform,
            invert=True,
        )
        donnees = src.read(1)
    pixels = donnees[masque].astype(np.float32) / 100.0
    if pixels.size == 0:
        return float("nan")
    return float(np.median(pixels))


def coupes_rases(coupes_forestieres: dict[int, list], rasters_hauteur: dict[int, str],
                 seuil_m: float = 8.0) -> gpd.GeoDataFrame:
    lignes = []
    for annee, polygones in coupes_forestieres.items():
        if not polygones:
            continue
        raster = rasters_hauteur[annee + 1]
        for polygone in polygones:
            hauteur = hauteur_residuelle(polygone, raster, annee + 1)
            if np.isnan(hauteur):
                continue
            if hauteur <= seuil_m:
                lignes.append({
                    "annee_debut": annee,
                    "annee_fin": annee + 1,
                    "hauteur_residuelle_m": round(hauteur, 2),
                    "surface_ha": polygone.area / 10_000.0,
                    "geometry": polygone,
                })
    if not lignes:
        return gpd.GeoDataFrame(
            columns=["annee_debut", "annee_fin", "hauteur_residuelle_m",
                     "surface_ha", "geometry"], geometry="geometry", crs=None
        )
    return gpd.GeoDataFrame(lignes, geometry="geometry", crs=None)
