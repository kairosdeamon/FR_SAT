# Sources de données

Toutes les données utilisées sont ouvertes ou en accès gratuit. Licences et
contraintes d'usage récapitulées ici.

## 1. Cartes de hauteur FORMS-T (cœur du pipeline)

| | |
|---|---|
| Contenu | Hauteur de canopée (RH95) annuelle, 10 m, **centimètres**, France hexagonale, 2018-2024 (produit « ongoing » côté THEIA) |
| Producteur | LSCE (Schwartz et al., 2025) |
| Licence | CC-BY-NC 4.0 (non commercial) |
| Accès A | **STAC THEIA** : `https://api.stac.teledetection.fr` — collection `forms-t`, items `FORMS-T-{année}`, asset `height`. Lecture COG par fenêtre (rasterio + HTTP range). Authentification gratuite : `pip install teledetection`, connexion DataTerra puis ORCID |
| Accès B | **Zenodo** : <https://zenodo.org/records/15489231> — téléchargement direct `Height_mavg_{annee}.tif` |
| Autres assets | `agbd` (biomasse 30 m, Mg/ha), `wvd` (volume 30 m, m³/ha) |

Gist officiel d'accès :
<https://gist.github.com/martinschwartz95/9b7492a861038eec40c26633a96f8a3e/>

## 2. BD Forêt v2 (IGN) — filtre du milieu forestier

| | |
|---|---|
| Contenu | Polygones de formation végétale avec code `CODE_TFV` (32 libellés), 2007-2018 |
| Accès | **API ouverte** (sans clé) : catalogue `https://data.geopf.fr/telechargement/resource/BDFORET` (Atom paginé), fichier direct `.../download/BDFORET/<offre>/<offre>.7z` — automatisé par `python scripts/telecharger_bd_foret.py --departement 40` (extrait `FORMATION_VEGETALE.shp` dans `data/bd_foret_v2/`, chemin par défaut de config.yaml). Manuel : <https://data.geopf.fr/telechargement> (rubrique BDFORET) ; les fichiers sont en .7z (py7zr requis) |
| Usage | Conservation du seul milieu forestier porteur ; exclusion `FF0` (forêt fermée sans couvert arboré) et `FO0` (forêt ouverte sans couvert arboré) pour éviter le double comptage de surfaces déjà rasées ; association du type de peuplement |
| Classification détaillée | Annexe 1 du rapport Canopée (agrégation en catégories : feuillue, résineuse, mixte, pin maritime, douglas, sapin/épicéa, robinier, peupleraie…) |

## 3. BDIFF — exclusion des incendies

| | |
|---|---|
| Contenu | Incendies de forêts ≥ 2 ha : commune de départ, date de début, superficie parcourue. **Pas de périmètres brûlés** |
| Accès | Base nationale du ministère de l'Agriculture (data.gouv / Géoref) |
| Prétraitement | Buffer circulaire proportionnel à la superficie brûlée autour du centroïde de la commune de départ ; jointure spatio-temporelle ; exclusion si recoupement ≥ 4 ha et ≥ 1 % de la superficie |
| Alternative écartée (comme dans le rapport) | EFFIS : historiques peu accessibles, 250 m, seuil 30 ha, dates de détection |

## 4. Référentiels annexes (WFS géoplateforme IGN)

Interrogeables via `data_sources.wfs_layer` (`https://data.geopf.fr/wfs`) :

| Couche | Usage |
|---|---|
| `ONF.FORETS_PUBLIQUES` | Indicateur statut de propriété (public/privé) |
| `ADMINEXPRESS-COG.LATEST:commune` | Géocodage de la BDIFF (centroïdes) |
| `patrinat_*` (Natura 2000, parcs, ZNIEFF…) | Indicateurs aires protégées |
| `IGNF_MASQUE-FORET.2021-2023` | Contrôle du couvert forestier récent |

Indicateurs spécialisés (voir rapport, étape 5) nécessitant des produits IGN
téléchargeables : ripisylve (BD TOPAGE 2025 + buffer 30 m), pentes ≥ 30 %
(BD ALTI 25 m + `gdal.DEMProcessing`), forêts anciennes (BD Forêts anciennes).

## 5. SUFOSAT — dates de coupe par pixel (voie rapide)

| | |
|---|---|
| Contenu | Raster national de **dates de coupe** à 10 m, France métropolitaine, encodage **YYDDD** (YY = année − 2000, DDD = jour de l'année, 0 = pas de coupe) + raster de **probabilité** (%) ; série 2018-01-01 → 2025-09-01 (v3.0.1) |
| Méthode | Détection de changement radar Sentinel-1 (sous-mensuel), indépendante de la couverture nuageuse |
| Validation publiée | Précision **99,4 %**, rappel **80,9 %** (967 parcelles de référence) ; aire minimale de mapping 0,1 ha |
| Licence | CC-BY-NC 4.0 |
| Accès A | **STAC THEIA-MTD** : `https://api.datastore-mtd.theia.data-terra.org` (navigateur : `browser.datastore-mtd.theia.data-terra.org/collections/sufosat`) — collection `sufosat`, item `v3-0-1_20180101_20250901`, assets `dates` et `proba` (COG) ; idem sur `api.stac.teledetection.fr`. Lecture par fenêtre avec authentification DataTerra/ORCID (`teledetection`) |
| Accès B | **Zenodo** : <https://zenodo.org/records/15004634> — téléchargement direct du raster de dates (~250 Mo), automatisé par `python scripts/telecharger_sufosat.py` (dépose `sufosat_dates.tif` / `sufosat_proba.tif` dans `data/sufosat/`, voir [data/sufosat/README.md](../data/sufosat/README.md)) |
| Usage dans le pipeline | `src/coupes_rases/sufosat.py` : décodage YYDDD → masques annuels (conventions `mai_sept` ou `calendrier`) → étape 3 inchangée ; étapes 1, 2 et 4 bypassées (`--source sufosat` dans `run_region.py`) |
| Écarts vs FORMS-T | Omissions ~19 % (rappel 80,9 %) ; dates fiables au mois près ; MMA 0,1 ha vs filtre 0,2 ha du rapport |

## 6. Données complémentaires / étalons

* **LiDAR HD (IGN)** — 0,5 m MNT/MNS/MNH, acquisitions 2021-2025 :
  étalon de validation haute précision des hauteurs FORMS-T et des seuils.
  Index WFS : `IGNF_LIDAR-HD_METADONNEE:metadata` (528 951 tuiles 1 km avec URLs
  directes et dates d'acquisition).
* **BD ORTHO / orthophotos** : contrôle visuel des coupes détectées.
* **Hansen/GFW** (30 m, pertes de couvert arboré, années calendaires) :
  comparaison croisée, non utilisé en production.
* **IFN (mémento, Observatoire des forêts françaises)** : référence d'ordre de
  grandeur (~62 000 ha/an de coupes > 90 % du couvert, 2015-2023).

## 7. Authentification

* STAC THEIA / THEIA-MTD (`teledetection`) : compte gratuit DataTerra + ORCID.
  Le token est mis en cache localement par le paquet ; ne jamais commiter de
  token. Les métadonnées STAC sont anonymes ; seuls les COG sur
  `s3-data.meso.umontpellier.fr` (FORMS-T, SUFOSAT) exigent l'authentification.
* Géoplateforme IGN (WFS/téléchargement) : anonyme pour la consultation.
