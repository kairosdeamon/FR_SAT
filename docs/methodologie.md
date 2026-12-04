# Méthodologie — Suivi satellitaire des coupes rases en France hexagonale

Reproduction open-source de la méthodologie décrite dans :
*« Méthodologie d'analyse de la dynamique des coupes rases par suivi satellitaire »*,
Canopée — Forêts vivantes, février 2026
([PDF officiel](https://www.canopee.ong/wp-content/uploads/2026/02/canopee-rapport-ocr-methodologie.pdf)).

Ce document fait la correspondance exacte entre chaque étape du rapport et son
implémentation dans ce dépôt, avec tous les paramètres et hypothèses.

---

## 1. Définition de la coupe rase

**Définition sylvicole** (expertise CRREF, GIP Ecofor, 2023) :
> « une coupe qui retire en une fois la quasi-totalité des arbres du peuplement et
> laisse le sol majoritairement nu avant régénération, artificielle le plus souvent,
> du peuplement ».

**Définition opérationnelle par télédétection** (celle du rapport, reprise ici) —
deux critères cumulatifs :

| Critère | Seuil | Justification |
|---|---|---|
| Perte de hauteur entre deux saisons feuillues successives | **≥ 5 m** | Limite inférieure de détection fiable de FORMS-T (comm. M. Schwartz) ; évite les faux positifs ; capte aussi les coupes de peuplements bas |
| Hauteur médiane résiduelle post-coupe | **≤ 8 m** | Calibrage : analyses de sensibilité 5→10 m, confrontation terrain (site Natura 2000 des Barthes de l'Adour), cohérence IFN (~62 000 ha/an) et sylvicole (8 m = hauteur minimale d'un perchis) |

La télédétection ne discrimine pas l'intention sylvicole. Sont donc **assimilées**
aux coupes rases : coupes rases non suivies de reconstitution, coupes définitives
avec régénération naturelle, coupes rases suivies de plantation, coupes totales
de l'étage dominant, coupes sanitaires, coupes suivies de défrichement.
**Ne sont pas détectables** : substitution d'essences (délai légal de 5 ans +
non-détection des jeunes arbres < 5 m), distinction feuillus/résineux jeunes.

## 2. Chaîne de traitement — correspondance rapport ↔ code

### Étape 1 — Cartes annuelles de hauteur (FORMS-T)

**Rapport** : réseau de neurones (Schwartz et al., 2025, *RSE* 330, 114959) prédisant
la hauteur RH95 à 10 m à partir de Sentinel-1 (moyenne mai–septembre), Sentinel-2
(9 images les moins nuageuses mai–septembre) et GEDI (67 355 567 points d'étalonnage
2019-2022). Médiane de 9 prédictions, lissage par test de Mann-Kendall.
Validation : MAE 3,07 m vs 37 521 placettes IFN (2018-2023).

**Implémentation** : les cartes FORMS-T sont **publiées en libre accès**
(CC-BY-NC 4.0) — pas de ré-entraînement nécessaire :

* STAC THEIA : `https://api.stac.teledetection.fr`, collection `forms-t`,
  items `FORMS-T-{2018..2024}`, asset `height` (COG national, lectures par fenêtre,
  authentification gratuite DataTerra/ORCID via `pip install teledetection`) ;
* Zenodo : [record 15489231](https://zenodo.org/records/15489231) (`Height_mavg_{annee}.tif`).

Unités : **centimètres**, Lambert 93 (EPSG:2154), altimétrie IGN69.
Module : `src/coupes_rases/etape1_hauteur.py`.

### Étape 2 — Cartes de perte de hauteur

**Rapport** : pixel perturbé si perte ≥ 5 m **persistant ≥ 2 ans**, sauf dernière
année de la série (perte observée sur un seul couple).

**Implémentation** (`etape2_pertes.detecter_pertes`, pile en mètres) :
* `perte = h[n] - h[n+1] >= 5` ;
* persistance : `h[k] <= h[n+1] + tolérance` (2,5 m par défaut) pendant
  `min(2, années restantes)` ;
* exception automatique pour le dernier couple.

Écart assumé : le rapport ne publie pas la tolérance de repousse exacte ;
2,5 m est notre hypothèse, configurable dans `config.yaml`.

### Étape 3 — Couche vectorielle des coupes forestières

**Rapport → code** (`etape3_coupes.py`) :

| Traitement | Paramètre | Code |
|---|---|---|
| Vectorisation des pixels perturbés | — | `vectoriser_masque` (rasterio.features.shapes) |
| Suppression des artefacts | aire < **500 m²** | `supprimer_artefacts` |
| Regroupement spatial des pertes | distance < **100 m** | `regrouper` (buffer ±50 m + union) |
| Filtre milieu forestier | BD Forêt v2, exclusion `FF0`/`FO0` (« sol forestier sans couvert ») et « autre » (landes) | `bd_foret_forestiere`, `filtrer_bd_foret` |
| Filtre d'aire minimale | **≥ 0,2 ha** (aligné placette IFN 0,2 ha) | `filtrer_aire` |
| Exclusion des incendies | BDIFF, buffer circulaire proportionnel autour du centroïde de la commune ; polygone incendié si surface recoupée **≥ 4 ha** ET **≥ 1 %** de la superficie de l'incendie | `buffers_incendies`, `marquer_incendies` |

Limites assumées (identiques au rapport) : tempêtes et dépérissements **non exclus**
(pas de base nationale exploitable) ; coupes sanitaires post-scolytes incluses ;
le filtrage BDIFF est imparfait pour les petits incendies.

### Étape 4 — Couche vectorielle des coupes rases

**Rapport** : hauteur résiduelle = **médiane** des hauteurs post-coupe des pixels du
polygone (choisie plutôt que le percentile 90, qui omettait trop — ~19 700 ha/an
contre ~63 300 ha/an — ou que la moyenne, trop sensible aux arbres isolés).
Seuil retenu : **≤ 8 m**.

**Code** : `etape4_coupes_rases.py` (lecture du raster de l'année n+1,
`geometry_mask` par polygone, médiane, filtre). Le seuil est configurable —
voir « optimisations possibles » ci-dessous.

### Étape 5 — Indicateurs

**Rapport** : par année, à l'échelle pays / régions / départements / sylvoécorégions :
surface totale, nombre, taille moyenne ± écart-type ; coupes ≥ 10 ha et ≥ 25 ha ;
croisements forêts publiques (ONF), peuplements feuillus (BD Forêt v2 hors
peupleraies et robinier), parcs nationaux/régionaux, Natura 2000, ripisylve
(BD TOPAGE + buffer 30 m), pentes ≥ 30 % (BD ALTI 25 m), forêts anciennes
(BD Forêts anciennes).

**Code** : `etape5_indicateurs.py` (`indicateurs_annuels`, `indicateurs_par_zonage`
générique — passer n'importe quelle couche d'enjeux). Les zonages IGN/Nature
sont accessibles en WFS (`data_sources.py`).

### Étape 6 — Carte du taux de coupes rases par maille

**Rapport → code** (`etape6_mailles.py`) :

| Traitement | Paramètre du rapport | Code |
|---|---|---|
| Grille hexagonale | r = 1 km, espacement H/V = 2 km, 351 120 mailles de 344-347 ha → **346,4 ha/maille ici** | `grille_hexagonale` |
| Superposition coupes + couvert forestier | analyse de superposition | `taux_par_maille` |
| Taux par maille | surface coupée / surface forestière (NULL si boisement nul) | idem |
| Seuil « forte pression » | **> 4 %** (~2× la moyenne nationale 2,1 %) | `territoires_forte_pression` |
| Agrégation | union des mailles > 4 % → dissociation en entités → buffer 0,1 m | idem |
| Territoires | superficie **> 5 000 ha** → enveloppe convexe | idem |

## 3. Marge d'erreur et représentativité

Identiques au rapport :

* La méthode est **déterministe** : pas de marge d'erreur statistique calculable
  (il faudrait plusieurs prédictions indépendantes par année).
* Les résultats sont des **ordres de grandeur comparables dans le temps**, pas des
  mesures exhaustives des surfaces rasées.
* Datation **non calendaire** : chaque carte couvre mai–septembre n → mai–septembre
  n+1. Non directement comparable à SUFOSAT (années calendaires) ou Hansen.
* Impossibles à discriminer : type de coupe, intention sylvicole, défrichement
  (< 5 000 ha/an d'après l'Observatoire des forêts françaises).

## 4. Limites méthodologiques

* FORMS-T ne détecte pas les arbres < 5 m (biais GEDI faibles hauteurs) →
  régénérations et transformations non observables dans les années suivant la coupe.
* Le seuil résiduel 8 m garde une part d'arbitraire ; taillis méditerranéens de
  faible hauteur potentiellement omis.
* BD Forêt v2 date de 2007-2018 : des changements postérieurs ne sont pas cartographiés.
* Le regroupement < 100 m et les filtres BDIFF ont été calibrés empiriquement par
  les auteurs ; nos réimplénotations reproduisent la logique, pas les valeurs exactes
  de leurs implémentations internes.

## 5. Simplifications / optimisations par rapport au rapport original

1. **Étape 1 sans entraînement** : les cartes FORMS-T sont publiées → pas de modèle,
   pas de 67 M de points GEDI, pas de lissage Mann-Kendall à refaire.
2. **Lecture COG par fenêtre** (HTTP range) : seule l'emprise étudiée est transférée,
   au lieu de ~2,5 Go/an × 7 ans pour la France entière.
3. **Seuil résiduel resserrable** : le rapport a fixé 8 m notamment à cause de
   l'incertitude (~3 m) et du biais GEDI sur faibles hauteurs. Avec les cartes
   publiées et une validation terrain locale, tester 5-6 m est immédiat
   (`config.yaml`).
4. **Pipeline 100 % Python** (geopandas/shapely 2/rasterio) au lieu de QGIS :
   reproductible en CI, parallélisable par département.
5. **Voie rapide SUFOSAT** : le produit publié remplace les étapes 1, 2 et 4 —
   voir section 6.

## 6. Voie rapide SUFOSAT — alternative aux étapes 1 à 4

Le produit **SUFOSAT v3.0.1** (THEIA, radar Sentinel-1) publie directement une
carte nationale des coupes de France métropolitaine : un raster de **dates** à
10 m (encodage YYDDD : YY = année − 2000, DDD = jour de l'année, 0 = pas de
coupe ; série 2018-01-01 → 2025-09-01) et un raster de **probabilité** (%).
Caractéristiques publiées : précision **99,4 %**, rappel **80,9 %** (validation
sur 967 parcelles de référence), aire minimale de mapping **0,1 ha**, licence
CC-BY-NC 4.0.

Le module `src/coupes_rases/sufosat.py` décode les dates, les agrège en masques
annuels et injecte le résultat à l'étape 3 :

| Chaîne FORMS-T (rapport) | Voie SUFOSAT |
|---|---|
| Étape 1 : cartes de hauteur (optique + GEDI) | remplacée par les dates de coupe publiées |
| Étape 2 : pertes ≥ 5 m persistantes ≥ 2 ans | remplacée par la classification SUFOSAT |
| Étape 3 : filtres (BD Forêt v2, 0,2 ha, incendies) | conservée telle quelle |
| Étape 4 : hauteur médiane résiduelle ≤ 8 m | sans objet (déjà classé coupe rase) ; utilisable en contrôle qualité avec `--hauteur-dir` |

Usage :

```bash
python scripts/run_region.py --bbox XMIN YMIN XMAX YMAX --source sufosat \
    --sufosat-dates data/sufosat/sufosat_dates.tif \
    --bd-foret data/bd_foret_v2.gpkg --sortie outputs/region
```

Accès aux données : Zenodo [record 15004634](https://zenodo.org/records/15004634)
(téléchargement manuel, ~250 Mo) ou lecture COG par fenêtre via STAC
(`api.datastore-mtd.theia.data-terra.org` ou `api.stac.teledetection.fr`,
collection `sufosat`, authentification DataTerra/ORCID via `teledetection`).

Découpage annuel (`--convention`, défaut `mai_sept` selon `config.yaml`) :

* `mai_sept` — aligné sur les campagnes FORMS-T (mai-septembre) : une coupe
datée de janvier à septembre de l'année a est rattachée au couple (a-1, a),
de octobre à décembre au couple (a, a+1) ; rend les deux voies directement
comparables ;
* `calendrier` — année civile de la coupe (convention native SUFOSAT).

Le raster de probabilité (`--sufosat-proba --seuil-proba S`) écarte les
détections de confiance < S %.

Écarts assumés vs chaîne FORMS-T :

* profil de biais différent : le radar traverse la couverture nuageuse mais
  omet ~19 % des coupes (rappel 80,9 %) ;
* aire minimale de mapping 0,1 ha (SUFOSAT) vs filtre 0,2 ha du rapport — le
  filtre d'aire de l'étape 3 reste appliqué en aval ;
* dates fiables au mois près : le jour rasterisé correspond à une date
  d'acquisition Sentinel-1, pas à la date de coupe réelle ;
* série prolongée jusqu'en septembre 2025 (FORMS-T s'arrête à 2024).

Recommandation : approche à deux voies — SUFOSAT comme carte rapide (nationale,
datée, prolongée), chaîne FORMS-T comme validation croisée ; c'est la
comparaison qu'effectue le rapport lui-même (voir ses tableaux SUFOSAT/Hansen).

## 7. Références

* Schwartz, M., Ciais, P., Sean, E., de Truchis, A., Vega, C., Besic, N., Fayad, I.,
  Wigneron, J.-P., Brood, S., Pelissier-Tanon, A., Pauls, J., Belouze, G., Xu, Y.
  (2025). *Retrieving yearly forest growth from satellite data: A deep learning based
  approach*. Remote Sensing of Environment 330, 114959.
  [DOI](https://doi.org/10.1016/j.rse.2025.114959)
* Canopée — Forêts vivantes (2026). *Méthodologie d'analyse de la dynamique des
  coupes rases par suivi satellitaire*. [PDF](https://www.canopee.ong/wp-content/uploads/2026/02/canopee-rapport-ocr-methodologie.pdf)
* Landmann, G., Delay, M., Marquet, G. (coord.) (2023). *Expertise collective CRREF :
  Coupes Rases et REnouvellement des peuplements Forestiers*. GIP Ecofor, RMT Aforce.
* IGN (2016). *BD Forêt® version 2.0 — Descriptif de contenu*.
* IGN (2025). *Base de Données sur les Incendies de Forêts en France (BDIFF)*.
* Mermoz, S. et al. (2024). *SUFOSAT Clearcuts*. Google Earth Engine.
* THEIA / CESBIO (2025). *SUFOSAT v3.0.1 — Submonthly Assessment of Temperate
  Forest Clear-Cuts in Mainland France*.
  [STAC](https://browser.datastore-mtd.theia.data-terra.org/collections/sufosat) ·
  [Zenodo 15004634](https://zenodo.org/records/15004634)
