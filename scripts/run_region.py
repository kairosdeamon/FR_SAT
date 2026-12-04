"""Traitement d'une région : de la pile FORMS-T à la carte des coupes rases.

Exemple :
  python scripts/run_region.py --bbox 330000 6310000 390000 6370000 \
      --hauteur-dir data/forms-t --bd-foret data/bd_foret_v2.gpkg \
      --sortie outputs/landes

`--hauteur-dir` : répertoire contenant les GeoTIFF Height_mavg_{annee}.tif
téléchargés depuis Zenodo (record 15489231) ou exportés via le STAC THEIA
(voir src/coupes_rases/etape1_hauteur.py). Les rasters doivent couvrir la bbox
en Lambert 93, hauteurs en centimètres.

Sans BDIFF (`--bdiff` absent), l'exclusion des incendies est ignorée.
"""
import argparse
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.windows import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coupes_rases import config as cfg
from coupes_rases import data_sources, etape1_hauteur, etape2_pertes, etape3_coupes
from coupes_rases import etape4_coupes_rases, etape5_indicateurs, etape6_mailles


def lire_raster_bbox(chemin, bbox):
    with rasterio.open(chemin) as src:
        fenetre = from_bounds(*bbox, transform=src.transform)
        if fenetre.width <= 0 or fenetre.height <= 0:
            raise ValueError(f"BBox hors emprise du raster {chemin}")
        donnees = src.read(1, window=fenetre)
        profil = src.profile.copy()
        profil.update(height=donnees.shape[0], width=donnees.shape[1],
                      transform=src.window_transform(fenetre), count=1)
    return donnees, profil


def empiler(bbox, annees, repertoire=None):
    donnees, profil_reference = [], None
    for annee in annees:
        if repertoire:
            chemins = sorted(Path(repertoire).glob(f"*{annee}*.tif"))
            if not chemins:
                raise FileNotFoundError(f"Aucun raster pour {annee} dans {repertoire}")
            tableau, profil = lire_raster_bbox(chemins[0], bbox)
        else:
            tableau, profil = etape1_hauteur.lire_fenetre(
                etape1_hauteur.href_hauteur(annee), bbox
            )
        donnees.append(tableau.astype(np.float32))
        profil_reference = profil
    return np.stack(donnees), profil_reference


def main():
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--bbox", nargs=4, type=float, required=True,
                         metavar=("XMIN", "YMIN", "XMAX", "YMAX"))
    parseur.add_argument("--annees", nargs=2, type=int, default=[2018, 2024])
    parseur.add_argument("--hauteur-dir", default=None)
    parseur.add_argument("--bd-foret", required=True)
    parseur.add_argument("--bdiff", default=None)
    parseur.add_argument("--communes", default=None)
    parseur.add_argument("--sortie", default="outputs/region")
    arguments = parseur.parse_args()

    parametres = cfg.charger()["parametres"]
    annees = list(range(arguments.annees[0], arguments.annees[1] + 1))
    sortie = Path(arguments.sortie)
    sortie.mkdir(parents=True, exist_ok=True)

    print(f"Étape 1 : chargement FORMS-T {annees[0]}-{annees[-1]}")
    stack, profil = empiler(arguments.bbox, annees, arguments.hauteur_dir)
    transform = profil["transform"]
    crs = profil["crs"]

    print("Étape 2 : pertes de hauteur >= 5 m persistantes")
    pertes = etape2_pertes.detecter_pertes(
        stack / 100.0, seuil_m=parametres["etape2"]["seuil_perte_m"],
        persistance_annees=parametres["etape2"]["persistance_annees"],
    )
    masques = {annees[k]: pertes[k] for k in range(len(annees) - 1)}

    print("Étape 3 : vectorisation, filtres BD Forêt v2, aires, incendies")
    gdf_forest = etape3_coupes.bd_foret_forestiere(arguments.bd_foret, crs)
    gdf_bdiff = None
    if arguments.bdiff:
        communes = gpd.read_file(arguments.communes).to_crs(crs)
        gdf_bdiff = data_sources.charger_bdiff(arguments.bdiff, communes)
    coupes = etape3_coupes.coupes_forestieres(
        masques, transform, gdf_forest, parametres["etape3"]
    )
    coupes = etape3_coupes.exclure_incendies(coupes, gdf_bdiff, parametres["etape3"])

    print("Étape 4 : seuil de hauteur médiane résiduelle (8 m)")
    rasters_fin = {}
    for annee in sorted(coupes):
        if not coupes[annee]:
            continue
        if arguments.hauteur_dir:
            rasters_fin[annee] = str(
                Path(arguments.hauteur_dir) / f"Height_mavg_{annee + 1}.tif"
            )
        else:
            rasters_fin[annee] = etape1_hauteur.href_hauteur(annee + 1)
    gdf_cr = etape4_coupes_rases.coupes_rases(
        coupes, rasters_fin, seuil_m=parametres["etape4"]["hauteur_mediane_residuelle_m"]
    )
    gdf_cr = gdf_cr.set_crs(crs, allow_override=True)
    gdf_cr.to_file(sortie / "coupes_rases.gpkg", driver="GPKG")

    print("Étape 5 : indicateurs")
    indicateurs = etape5_indicateurs.indicateurs_annuels(gdf_cr)
    indicateurs.to_csv(sortie / "indicateurs.csv", index=False)
    print(indicateurs.to_string(index=False))

    print("Étape 6 : carte par maille hexagonale 2 km")
    grille = etape6_mailles.grille_hexagonale(
        arguments.bbox, rayon_km=parametres["etape6"]["rayon_maille_km"],
        espacement_km=parametres["etape6"]["espacement_maille_km"],
    )
    mailles = etape6_mailles.taux_par_maille(grille, gdf_cr, gdf_forest)
    mailles.to_file(sortie / "mailles.gpkg", driver="GPKG")
    territoires = etape6_mailles.territoires_forte_pression(
        mailles, taux_seuil_pct=parametres["etape6"]["taux_seuil_pct"],
        territoire_min_ha=parametres["etape6"]["territoire_min_ha"],
        buffer_m=parametres["etape6"]["buffer_territoire_m"],
    )
    territoires.to_file(sortie / "territoires.gpkg", driver="GPKG")
    print(f"Sorties : {sortie}")


if __name__ == "__main__":
    main()
