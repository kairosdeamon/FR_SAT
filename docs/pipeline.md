# Pipeline — architecture et exécution

## Architecture

```
FORMS-T (STAC/Zenodo)          BD Forêt v2        BDIFF (+ communes)      ONF / zonages WFS
      │                             │                    │                       │
      ▼                             │                    │                       │
etape1_hauteur  ── pile h[T,H,W] ───┼────────────────────┼───────────────────────┤
      │                             │                    │                       │
      ▼                             │                    │                       │
etape2_pertes                       │                    │                       │
  pertes ≥ 5 m persistantes         │                    │                       │
      │                             │                    │                       │
      ▼                             ▼                    ▼                       │
etape3_coupes ─────────────────────────────────────────────────────────────────┤
  vectorisation → artefacts < 500 m² → regroupement < 100 m                      │
  → filtre BD Forêt v2 → aire ≥ 0,2 ha → exclusion incendies                    │
      │                                                                          │
      ▼                                                                          ▼
etape4_coupes_rases (résiduel ≤ 8 m) ──► etape5_indicateurs (croisements zonages)
      │
      ▼
etape6_mailles ──► mailles hexagonales 2 km, taux, > 4 %, territoires > 5 000 ha
      │
      ▼
Sorties : coupes_rases.gpkg · mailles.gpkg · territoires.gpkg · indicateurs.csv
```

**Voie rapide** (`--source sufosat`) : les étapes 1, 2 et 4 sont remplacées par
le raster national de dates de coupe SUFOSAT v3.0.1 (Sentinel-1) :

```
SUFOSAT dates (Zenodo/STAC) ── sufosat.masques_annuels (décodage YYDDD) ──┐
                                                                          ▼
BD Forêt v2 + BDIFF ──────────────► etape3_coupes (filtres inchangés) ──► étapes 5-6
```

Tous les seuils sont centralisés dans [`config.yaml`](../config.yaml) ; aucune valeur
du rapport n'est codée en dur dans les modules.

## Modules

| Fichier | Rôle |
|---|---|
| `src/coupes_rases/config.py` | Chargement `config.yaml`, résolution de chemins |
| `src/coupes_rases/etape1_hauteur.py` | FORMS-T : STAC (auth teledetection), URLs directes, lecture/export de fenêtres, mode local |
| `src/coupes_rases/etape2_pertes.py` | Détection des pertes ≥ 5 m persistantes (pile en **mètres**) |
| `src/coupes_rases/etape3_coupes.py` | Vectorisation + filtres (artefacts, regroupement, BD Forêt v2, aire, incendies) |
| `src/coupes_rases/etape4_coupes_rases.py` | Hauteur médiane résiduelle et seuil 8 m |
| `src/coupes_rases/etape5_indicateurs.py` | Indicateurs annuels et par zonage |
| `src/coupes_rases/etape6_mailles.py` | Grille hexagonale, taux par maille, territoires |
| `src/coupes_rases/sufosat.py` | Voie rapide SUFOSAT : STAC, décodage YYDDD, masques annuels (mai-sept ou calendrier), filtre de probabilité |
| `src/coupes_rases/data_sources.py` | WFS IGN, BDIFF |
| `scripts/telecharger_sufosat.py` | Récupération du raster de dates SUFOSAT (Zenodo) dans `data/sufosat/` |
| `scripts/telecharger_bd_foret.py` | Récupération BD Forêt v2 départementale via l'API ouverte géoplateforme dans `data/bd_foret_v2/` |
| `scripts/exporter_site.py` | Export des sorties vers le site statique : GeoJSON WGS84 simplifiés + indicateurs JSON dans `site/data/` |

## Installation

```bash
make install      # crée .venv et installe requirements.txt (sans activation)
make demo         # validation end-to-end
```

Équivalent manuel : `python3 -m venv .venv && source .venv/bin/activate &&
pip install -r requirements.txt` — ensuite toujours utiliser
`.venv/bin/python` (ou activer le venv dans chaque terminal).

Pour l'accès STAC distant (sinon utiliser les fichiers Zenodo locaux) :

```bash
.venv/bin/pip install teledetection
.venv/bin/python -c "import teledetection; teledetection.sign_inplace('https://example.fr')"
```

## Validation

```bash
python scripts/run_demo.py
```

Scénario synthétique 4 × 4 km, 2018-2024, validant :

* coupe rase de 600 ha détectée (2021→2022, résiduel 0,8 m) ;
* dépérissement graduel −3 m/an non détecté (le bruit de queue est nettoyé par le
  filtre artefacts — comportement attendu, identique à la méthode originale) ;
* zone incendiée de 100 ha exclue via le buffer BDIFF ;
* coupe partielle (résiduel 12 m) rejetée par le seuil 8 m ;
* artefact 400 m² et perte 1 600 m² (< 0,2 ha) supprimés ;
* coupe en zone non forestière écartée par le filtre BD Forêt v2 ;
* voie rapide SUFOSAT : décodage YYDDD, masques mai-sept (coupe de 2022 →
  couple 2021-2022) et calendrier, filtre de probabilité, réutilisation des
  filtres de l'étape 3 (coupe détectée, incendie exclu).

## Données d'entrée

```bash
python scripts/telecharger_sufosat.py             # data/sufosat/sufosat_dates.tif (Zenodo)
python scripts/telecharger_bd_foret.py            # data/bd_foret_v2/FORMATION_VEGETALE.shp (API ouverte IGN)
python scripts/telecharger_bd_foret.py --verifier # contrôle (polygones, CODE_TFV, surface porteuse)
```

`run_region.py` utilise automatiquement ces chemins s'ils existent (voir
`config.yaml`) — `--bd-foret` n'est requis que pour un autre emplacement.

## Traitement d'une région réelle

```bash
python scripts/run_region.py \
    --bbox 330000 6310000 390000 6370000 \
    --annees 2018 2024 \
    --hauteur-dir data/forms-t \
    --bd-foret data/bd_foret_v2.gpkg \
    --bdiff data/bdiff.csv --communes data/communes.gpkg \
    --sortie outputs/landes
```

* `--hauteur-dir` : GeoTIFF `Height_mavg_{annee}.tif` (Zenodo) couvrant la bbox
  en Lambert 93. Sans ce paramètre, lecture distante via STAC (auth requise).
* Sans `--bdiff`, l'exclusion des incendies est ignorée (à éviter sur les régions
  à risque).

### Voie rapide SUFOSAT

```bash
python scripts/run_region.py \
    --bbox 330000 6310000 390000 6370000 \
    --source sufosat \
    --sufosat-dates data/sufosat/sufosat_dates.tif \
    --bd-foret data/bd_foret_v2.gpkg \
    --sortie outputs/landes-sufosat
```

* `--sufosat-dates` : raster de dates YYDDD, téléchargeable dans
  `data/sufosat/` via `python scripts/telecharger_sufosat.py` ([Zenodo record
  15004634](https://zenodo.org/records/15004634)) ; sans ce paramètre, les
  chemins de `config.yaml` sont utilisés si les fichiers existent, sinon
  lecture STAC distante (auth DataTerra/ORCID). La bbox est exprimée dans le
  CRS du raster. Lecture **par blocs** (2 048 lignes) et masques annuels
  générés un par un : ~1 Go de RAM pour une emprise de 30 000 km².
* `--sufosat-proba` + `--seuil-proba S` : écarte les détections < S % de
  confiance.
* `--convention mai_sept` (défaut) ou `calendrier` : découpage annuel (voir
  [methodologie.md](methodologie.md), section 6).
* Étape 4 sautée (SUFOSAT classe déjà les coupes) ; ajoutez `--hauteur-dir`
  pour un contrôle qualité FORMS-T (seuil résiduel 8 m).

## Sorties

| Fichier | Contenu |
|---|---|
| `coupes_rases.gpkg` | Polygones de coupes rases (année, hauteur résiduelle, surface) |
| `indicateurs.csv` | Par année : surface totale, nombre, moyenne ± σ, ≥ 10 ha, ≥ 25 ha |
| `mailles.gpkg` | Mailles hexagonales 2 km : superficie, surface forestière, surface coupée, taux (%) |
| `territoires.gpkg` | Enveloppes convexes des territoires > 5 000 ha à taux > 4 % |

## Carte web (GitHub Pages)

Le calcul reste déconnecté du site : on exporte, on publie.

```bash
make site    # outputs/landes-sufosat -> site/data/*.geojson + indicateurs.json
```

`site/index.html` (Leaflet, aucun build, aucune dépendance serveur) lit ces
fichiers. Déploiement automatique par [`.github/workflows/pages.yml`](../.github/workflows/pages.yml)
à chaque push modifiant `site/`. Activation (une fois) : **Settings → Pages →
Build and deployment → Source : GitHub Actions**. Le site est servi sur
`https://kairosdeamon.github.io/FR_SAT/` — gratuit, sans 2FA téléphonique.
`site/data/` est ignoré par git : on ne versionne que le template de carte.

## Montée en charge (France entière)

* Traiter **par département** (bbox départementale) puis fusionner les GeoPackage —
  c'est ce que faisaient les auteurs pour les pentes et la ripisylve.
* La grille hexagonale nationale (~350 000 mailles) et le maillage des coupes se
  traitent en un seul passage final.
* Volume : ~2,5 Go/an en .tif national côté Zenodo ; lecture par fenêtre STAC
  recommandée pour les études locales.

## Évolutions prévues

- [ ] Cartographie automatique (matplotlib/contextily) des mailles et territoires
- [ ] Indicateurs par sylvoécorégion et par département (ADMIN EXPRESS)
- [ ] Indicateurs ripisylve (BD TOPAGE + buffer 30 m) et pentes (BD ALTI)
- [ ] Validation sur un département pilote vs chiffres du rapport (~61 274 ha/an, seuil 8 m)
- [ ] Étalonnage LiDAR HD (MNS-MNT) des hauteurs et du seuil résiduel
- [ ] Comparaison croisée des deux voies (FORMS-T vs SUFOSAT) et Hansen sur la même emprise
