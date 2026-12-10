"""Export des sorties du pipeline vers le site statique GitHub Pages.

Convertit les GeoPackages (Lambert 93) en GeoJSON léger WGS84 avec
simplification, écrit les indicateurs en JSON dans site/data/ ; la carte
Leaflet (site/index.html) les lit tels quels.

Usage :
  python scripts/exporter_site.py                      # outputs/landes-sufosat -> site/
  python scripts/exporter_site.py --entree outputs/landes-pilote
  python scripts/exporter_site.py --tolerance 100      # simplification plus forte
"""
import argparse
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

COLONNES = {
    "mailles.gpkg": ["taux_coupes_pct", "surf_forest_ha", "surf_coupes_ha", "superficie_ha"],
    "coupes_rases.gpkg": ["annee_debut", "annee_fin", "surface_ha", "hauteur_residuelle_m"],
    "territoires.gpkg": ["superficie_ha"],
}


def exporter_couche(chemin: Path, colonnes: list[str], tolerance: float,
                    fichier: str, sortie: Path) -> str | None:
    if not chemin.exists():
        print(f"  absent (ignoré) : {chemin.name}")
        return None
    gdf = gpd.read_file(chemin).to_crs("EPSG:4326")
    if tolerance > 0:
        gdf["geometry"] = gdf.geometry.simplify(tolerance / 111_320, preserve_topology=True)
    colonnes_presentes = [c for c in colonnes if c in gdf.columns]
    gdf = gdf[["geometry", *colonnes_presentes]]
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notna()]
    cible = sortie / fichier
    gdf.to_file(cible, driver="GeoJSON")
    print(f"  {cible} : {len(gdf)} entités ({cible.stat().st_size / 1e3:.0f} Ko)")
    return fichier


def main():
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--entree", default="outputs/landes-sufosat")
    parseur.add_argument("--sortie", default="site")
    parseur.add_argument("--tolerance", type=float, default=50.0,
                         help="simplification en mètres (0 = aucune)")
    arguments = parseur.parse_args()

    entree = Path(arguments.entree)
    sortie = Path(arguments.sortie) / "data"
    sortie.mkdir(parents=True, exist_ok=True)
    print(f"Export {entree} -> {sortie} (simplification {arguments.tolerance:.0f} m)")

    for nom, colonnes in COLONNES.items():
        exporter_couche(entree / nom, colonnes, arguments.tolerance,
                        nom.replace(".gpkg", ".geojson"), sortie)

    chemin_indicateurs = entree / "indicateurs.csv"
    if chemin_indicateurs.exists():
        indicateurs = pd.read_csv(chemin_indicateurs)
        (sortie / "indicateurs.json").write_text(
            indicateurs.to_json(orient="records"), encoding="utf-8"
        )
        print(f"  {sortie / 'indicateurs.json'} : {len(indicateurs)} lignes")
    else:
        print("  absent (ignoré) : indicateurs.csv")


if __name__ == "__main__":
    main()
