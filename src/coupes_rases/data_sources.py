"""Sources de données annexes : forêts publiques ONF (WFS IGN), BDIFF, BD Forêt v2."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

import geopandas as gpd
import pandas as pd

WFS_IGN = "https://data.geopf.fr/wfs"


def wfs_layer(type_names: str, bbox: tuple | None = None, count: int = 50000) -> gpd.GeoDataFrame:
    """Récupère une couche WFS de la géoplateforme IGN (GeoJSON)."""
    params = {
        "service": "WFS", "version": "2.0.0", "request": "GetFeature",
        "typeNames": type_names, "count": count, "outputFormat": "application/json",
    }
    if bbox:
        params["bbox"] = ",".join(str(v) for v in bbox) + ",urn:ogc:def:crs:EPSG::2154"
    url = WFS_IGN + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return gpd.GeoDataFrame.from_features(data["features"], crs="EPSG:2154")


def forets_publiques(bbox: tuple | None = None) -> gpd.GeoDataFrame:
    return wfs_layer("ONF.FORETS_PUBLIQUES", bbox=bbox)


def charger_bdiff(chemin_csv: str, communes: gpd.GeoDataFrame,
                  colonne_commune: str = "commune",
                  colonne_superficie_ha: str = "surface_parcourue_ha",
                  colonne_annee: str = "annee") -> gpd.GeoDataFrame:
    """Construit la couche des incendies BDIFF.

    La BDIFF ne fournit pas les périmètres brûlés : on associe chaque incendie à la
    géométrie de sa commune de départ (centroïde) et à son année ; les buffers
    proportionnels sont générés à l'étape 3 (etape3_coupes.buffers_incendies).
    """
    table = pd.read_csv(chemin_csv, sep=";", low_memory=False)
    fusionnee = table.merge(
        communes[[colonne_commune, "geometry"]], on=colonne_commune, how="inner"
    )
    fusionnee["superficie_m2"] = pd.to_numeric(
        fusionnee[colonne_superficie_ha], errors="coerce"
    ) * 10_000.0
    fusionnee["annee"] = pd.to_numeric(fusionnee[colonne_annee], errors="coerce")
    fusionnee = fusionnee.dropna(subset=["superficie_m2", "annee"])
    return gpd.GeoDataFrame(fusionnee[["annee", "superficie_m2", "geometry"]], crs=communes.crs)
