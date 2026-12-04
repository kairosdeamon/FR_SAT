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
| Accès | <https://data.geopf.fr/telechargement> (rubrique BDFORET, France entière ou département) |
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

## 5. Données complémentaires / étalons

* **LiDAR HD (IGN)** — 0,5 m MNT/MNS/MNH, acquisitions 2021-2025 :
  étalon de validation haute précision des hauteurs FORMS-T et des seuils.
  Index WFS : `IGNF_LIDAR-HD_METADONNEE:metadata` (528 951 tuiles 1 km avec URLs
  directes et dates d'acquisition).
* **BD ORTHO / orthophotos** : contrôle visuel des coupes détectées.
* **IFN (mémento, Observatoire des forêts françaises)** : référence d'ordre de
  grandeur (~62 000 ha/an de coupes > 90 % du couvert, 2015-2023).
* **SUFOSAT** (radar Sentinel-1, années calendaires) et **Hansen/GFW** (30 m) :
  comparaison croisée, non utilisés en production.

## 6. Authentification

* STAC THEIA (`teledetection`) : compte gratuit DataTerra + ORCID. Le token est
  mis en cache localement par le paquet ; ne jamais commiter de token.
* Géoplateforme IGN (WFS/téléchargement) : anonyme pour la consultation.
