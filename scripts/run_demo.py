#!/usr/bin/env python3
"""Test end-to-end des étapes 2 -> 6 sur un jeu de données synthétique.

Scénario (4 km x 4 km, 2018-2024, résolution 10 m) :
  A. coupe rase de 600 ha en 2021->2022 (perte 18 m -> 0,8 m)            -> détectée
  B. dépérissement graduel de -3 m/an sur 2019-2023                     -> non détectée (< 5 m)
  C. zone brûlée de 100 ha en 2020->2021, couverte par un buffer BDIFF   -> exclue (feu)
  D. coupe partielle en 2022->2023 avec hauteur résiduelle de 12 m       -> pas une coupe rase
  E. artefact de 400 m²                                                  -> supprimé
  F. perte de 1 600 m² (< 0,2 ha)                                        -> supprimée
  G. coupe dans une zone non forestière (hors BD Forêt v2)               -> exclue
"""
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coupes_rases import etape2_pertes, etape3_coupes, etape4_coupes_rases
from coupes_rases import etape5_indicateurs, etape6_mailles, sufosat

RES = 10
L, C = 400, 400
ANNEES = list(range(2018, 2025))
TRANSFORM = from_origin(300000, 6700000, RES, RES)
HA_M2 = 10_000.0

rng = np.random.default_rng(42)
base = 1800 + rng.normal(0, 60, (L, C)).astype(np.float32)
stack = np.stack([base + rng.normal(0, 40, (L, C)) for _ in ANNEES]).astype(np.float32)

masque_A = np.zeros((L, C), bool); masque_A[50:250, 100:400] = True
masque_B = np.zeros((L, C), bool); masque_B[300:350, 50:150] = True
masque_C = np.zeros((L, C), bool); masque_C[300:400, 250:350] = True
masque_D = np.zeros((L, C), bool); masque_D[260:280, 200:300] = True
masque_E = np.zeros((L, C), bool); masque_E[10:12, 10:12] = True
masque_F = np.zeros((L, C), bool); masque_F[10:14, 40:44] = True
masque_G = np.zeros((L, C), bool); masque_G[350:400, 0:40] = True

i_2022 = ANNEES.index(2022)
stack[i_2022:, masque_A] = 80 + rng.normal(0, 10, stack[i_2022:, masque_A].shape)
for k in range(1, 5):
    stack[ANNEES.index(2019 + k):, masque_B] -= 300
i_2021 = ANNEES.index(2021)
stack[i_2021:, masque_C] = 60 + rng.normal(0, 10, stack[i_2021:, masque_C].shape)
i_2023 = ANNEES.index(2023)
stack[i_2023:, masque_D] = 1200 + rng.normal(0, 20, stack[i_2023:, masque_D].shape)
stack[:, masque_E] = 100
stack[i_2022:, masque_F] = 100
stack[i_2022:, masque_G] = 100

tmp = Path(__file__).resolve().parents[1] / "outputs" / "demo"
tmp.mkdir(parents=True, exist_ok=True)
rasters = {}
for i, annee in enumerate(ANNEES):
    chemin = tmp / f"height_{annee}.tif"
    profil = dict(driver="GTiff", height=L, width=C, count=1, dtype="float32",
                  crs="EPSG:2154", transform=TRANSFORM)
    with rasterio.open(chemin, "w", **profil) as dst:
        dst.write(stack[i], 1)
    rasters[annee] = str(chemin)

print("Étape 2 : détection des pertes de hauteur")
pertes = etape2_pertes.detecter_pertes(stack / 100.0, seuil_m=5.0, persistance_annees=2)
i_couple = {a: k for k, a in enumerate(ANNEES[:-1])}
assert pertes[i_couple[2021], masque_A].all(), "coupe rase A non détectée"
assert pertes[:, masque_B].sum() < 0.02 * masque_B.sum(), \
    "dépérissement B détecté massivement (le bruit de queue est filtré à l'étape 3)"
assert pertes[i_couple[2020], masque_C].all(), "feu C non détecté (attendu à l'étape 2)"
assert pertes[i_couple[2022], masque_D].mean() > 0.9, \
    "coupe partielle D non détectée à l'étape 2"
print(f"  couples détectés : {[ANNEES[k] for k in range(len(ANNEES)-1) if pertes[k].any()]}")

print("Étape 3 : vectorisation et filtres")
masques = {ANNEES[k]: pertes[k] for k in range(len(ANNEES) - 1)}
union_forest = box(300000 + 40 * RES, 6700000 - L * RES, 300000 + C * RES, 6700000)
gdf_forest = gpd.GeoDataFrame({"CODE_TFV": ["FF1G01-01"]}, geometry=[union_forest], crs="EPSG:2154")
gdf_bdiff = gpd.GeoDataFrame(
    {"annee": [2021], "superficie_m2": [200 * HA_M2]},
    geometry=[Point(300000 + 300 * RES, 6700000 - 350 * RES)], crs="EPSG:2154",
)
p3 = dict(artefact_min_m2=500, regroupement_m=100, aire_min_ha=0.2,
          incendie_ratio_min=0.01, incendie_surface_min_ha=4.0)
coupes_brutes = etape3_coupes.coupes_forestieres(masques, TRANSFORM, gdf_forest, p3)
coupes = etape3_coupes.exclure_incendies(coupes_brutes, gdf_bdiff, p3)

toutes = [(a, pg) for a, lst in coupes.items() for pg in lst]
surfaces = [pg.area / HA_M2 for _, pg in toutes]
print(f"  {len(toutes)} polygones : {sorted(round(s, 2) for s in surfaces)} ha")
assert any(500 <= s <= 700 for s in surfaces), "coupe rase A absente (600 ha attendus)"
assert not any(abs(s - 100) < 5 for s in surfaces), "zone incendiée C non exclue"
assert not any(s < 0.2 for s in surfaces), "polygone < 0,2 ha non filtré"

print("Étape 4 : seuil de hauteur médiane résiduelle (8 m)")
rasters_fin = {a: rasters[a + 1] for a in masques}
gdf_cr = etape4_coupes_rases.coupes_rases(coupes, rasters_fin, seuil_m=8.0)
gdf_cr = gdf_cr.set_crs("EPSG:2154", allow_override=True)
print(f"  {len(gdf_cr)} coupes rases ; hauteurs résiduelles : "
      f"{sorted(gdf_cr['hauteur_residuelle_m'].tolist())}")
assert len(gdf_cr) >= 1, "aucune coupe rase"
assert (gdf_cr["hauteur_residuelle_m"] <= 8).all(), "seuil résiduel non appliqué"
zone_D = box(300000 + 200 * RES, 6700000 - 280 * RES, 300000 + 300 * RES, 6700000 - 260 * RES)
assert gdf_cr.intersection(zone_D).area.sum() == 0, "coupe partielle D classée coupe rase"

print("Étape 5 : indicateurs")
ind = etape5_indicateurs.indicateurs_annuels(gdf_cr)
print(ind.to_string(index=False))
assert ind["surface_totale_ha"].sum() > 500

print("Étape 6 : mailles hexagonales 2 km et territoires")
emprise = (300000, 6700000 - L * RES, 300000 + C * RES, 6700000)
grille = etape6_mailles.grille_hexagonale(emprise, rayon_km=1, espacement_km=2)
print(f"  {len(grille)} mailles générées")
mailles = etape6_mailles.taux_par_maille(grille, gdf_cr, gdf_forest)
print(f"  taux moyen : {mailles['taux_coupes_pct'].mean():.2f} % ; "
      f"mailles boisées : {mailles['taux_coupes_pct'].notna().sum()}")
assert mailles["taux_coupes_pct"].notna().any()
mailles.to_file(tmp / "mailles.gpkg", driver="GPKG")
terr = etape6_mailles.territoires_forte_pression(mailles, taux_seuil_pct=4.0, territoire_min_ha=1000)
print(f"  {len(terr)} territoires > 1 000 ha à taux > 4 %")

print("Voie rapide SUFOSAT : décodage YYDDD et masques annuels")
dates_sufosat = np.zeros((L, C), dtype=np.int32)
dates_sufosat[masque_A] = 22 * 1000 + 195
dates_sufosat[masque_C] = 21 * 1000 + 200
annees_d, jours_d = sufosat.decoder_dates(dates_sufosat)
assert annees_d[masque_A].max() == 2022 and jours_d[masque_A].max() == 195
masques_s = sufosat.masques_annuels(dates_sufosat, 2018, 2024, convention="mai_sept")
assert set(masques_s) == {2020, 2021}, f"paires mai-sept inattendues : {sorted(masques_s)}"
assert masques_s[2021].sum() == masque_A.sum() and masques_s[2021][masque_A].all()
assert masques_s[2020].sum() == masque_C.sum() and masques_s[2020][masque_C].all()
masques_c = sufosat.masques_annuels(dates_sufosat, 2018, 2024, convention="calendrier")
assert set(masques_c) == {2021, 2022} and masques_c[2022].sum() == masque_A.sum()
proba_sufosat = np.full((L, C), 95, dtype=np.float32)
proba_sufosat[masque_A] = 60
masques_p = sufosat.masques_annuels(
    dates_sufosat, 2018, 2024, probabilites=proba_sufosat, seuil_proba_pct=70
)
assert 2021 not in masques_p and masques_p[2020].sum() == masque_C.sum(), \
    "filtre de probabilité non appliqué"
coupes_s = etape3_coupes.coupes_forestieres(masques_s, TRANSFORM, gdf_forest, p3)
coupes_s = etape3_coupes.exclure_incendies(coupes_s, gdf_bdiff, p3)
surfaces_s = [pg.area / HA_M2 for lst in coupes_s.values() for pg in lst]
print(f"  {len(surfaces_s)} polygones : {sorted(round(s, 2) for s in surfaces_s)} ha")
assert any(500 <= s <= 700 for s in surfaces_s), "coupe A absente de la voie SUFOSAT"
assert not any(abs(s - 100) < 5 for s in surfaces_s), "incendie C non exclu via SUFOSAT"

print("Voie rapide SUFOSAT : lecture par blocs et masques progressifs")
chemin_dates = tmp / "sufosat_dates.tif"
profil_dates = dict(driver="GTiff", height=L, width=C, count=1, dtype="int32",
                    crs="EPSG:2154", transform=TRANSFORM)
with rasterio.open(chemin_dates, "w", **profil_dates) as dst:
    dst.write(dates_sufosat, 1)
meta_g, couples_g = sufosat.masques_progressifs(
    str(chemin_dates), (300000, 6700000 - L * RES, 300000 + C * RES, 6700000),
    2018, 2024,
)
assert meta_g["transform"] == TRANSFORM and "2154" in str(meta_g["crs"])
couples_g = dict(couples_g)
assert set(couples_g) == set(masques_s)
assert (couples_g[2021] == masques_s[2021]).all() and (couples_g[2020] == masques_s[2020]).all()
coupes_g = etape3_coupes.coupes_forestieres(
    ((a, m) for a, m in couples_g.items()), TRANSFORM, gdf_forest, p3
)
coupes_g = etape3_coupes.exclure_incendies(coupes_g, gdf_bdiff, p3)
surfaces_g = [pg.area / HA_M2 for lst in coupes_g.values() for pg in lst]
assert sorted(round(s, 2) for s in surfaces_g) == sorted(round(s, 2) for s in surfaces_s), \
    "résultats du chemin progressif différents du chemin tableau"

print("\nOK : chaîne étapes 2 -> 6 et voie rapide SUFOSAT validées sur le scénario synthétique.")
