# FR_SAT — Suivi satellitaire des coupes rases en France

Reproduction open-source de la méthodologie de l'**Observatoire des coupes rases**
de Canopée — Forêts vivantes (rapport méthodologique, février 2026) : de la
détection satellitaire des pertes de hauteur à la carte des territoires sous
forte pression de coupes rases.

**Référence méthodologique** :
[Canopée — Méthodologie d'analyse de la dynamique des coupes rases par suivi satellitaire](https://www.canopee.ong/wp-content/uploads/2026/02/canopee-rapport-ocr-methodologie.pdf)
· données hauteur : [FORMS-T (LSCE, Schwartz et al. 2025)](https://doi.theia.data-terra.org/FormsT/)

## En bref

| | |
|---|---|
| Entrées | Cartes de hauteur FORMS-T 2018-2024 (10 m, STAC THEIA / Zenodo, CC-BY-NC 4.0) + BD Forêt v2 + BDIFF — ou, en **voie rapide**, le raster national de dates de coupe [SUFOSAT v3.0.1](https://browser.datastore-mtd.theia.data-terra.org/collections/sufosat) (Sentinel-1, 10 m, 2018 → sept. 2025) |
| Définition | Perte de hauteur ≥ 5 m persistante ≥ 2 ans **et** hauteur médiane résiduelle ≤ 8 m |
| Sorties | Polygones de coupes rases, indicateurs annuels, mailles hexagonales 2 km, territoires > 5 000 ha à taux > 4 % + carte web (GitHub Pages) |
| Statut | Chaîne étapes 2→6 **et** voie rapide SUFOSAT **implémentées et validées** sur scénario synthétique ; prêt pour traitement réel dès récupération des données (Zenodo ou STAC authentifié) |

## Démarrage rapide

Tout passe par `make` : il crée le venv `.venv/` au besoin et l'utilise
**sans activation manuelle** (plus jamais de `python: command not found`) :

```bash
make demo            # installation + validation end-to-end (scénario synthétique)

make data            # BD Forêt v2 (API ouverte IGN) + raster SUFOSAT (Zenodo ~250 Mo)
make landes          # run pilote Landes (voie SUFOSAT)
make pilote          # variante sous-région (moins de RAM)
make clean           # vider outputs/ et supprimer le venv
```

Équivalents directs (avec `source .venv/bin/activate`) :

```bash
python scripts/run_region.py --bbox 330000 6310000 390000 6370000 \
    --hauteur-dir data/forms-t --bd-foret data/bd_foret_v2/FORMATION_VEGETALE.shp \
    --sortie outputs/landes       # traitement d'une région réelle
```

## Documentation

* [`docs/methodologie.md`](docs/methodologie.md) — correspondance exacte rapport ↔ code,
  définitions, seuils, marges d'erreur, limites, écarts assumés
* [`docs/pipeline.md`](docs/pipeline.md) — architecture, exécution, sorties, montée en charge
* [`docs/donnees.md`](docs/donnees.md) — sources (FORMS-T, BD Forêt v2, BDIFF, WFS IGN,
  LiDAR HD), accès, licences
* [`docs/kaggle.md`](docs/kaggle.md) — exécution sur Kaggle Notebooks (RAM 30 Go, sans machine locale) + [`notebooks/frsat_kaggle.ipynb`](notebooks/frsat_kaggle.ipynb) prêt à importer
* [`AGENTS.md`](AGENTS.md) — conventions pour agents (seuils, unités, CRS, tests)
* [`.mistral/`](.mistral/) — workflows d'automatisation Mistral

## Roadmap

1. Télécharger les données : 7 rasters FORMS-T (Zenodo record 15489231) ou STAC THEIA, **et/ou** le raster SUFOSAT (Zenodo record 15004634, ~250 Mo) — compte DataTerra/ORCID gratuit pour l'accès STAC
2. Télécharger BD Forêt v2 + BDIFF (voir [docs/donnees.md](docs/donnees.md))
3. Département pilote (Landes ou Morvan) sur les deux voies → comparaison aux ordres de grandeur du rapport (~61 274 ha/an national, seuil 8 m) et croisée FORMS-T vs SUFOSAT
4. Maillage national + carte finale des territoires
5. Étalonnage LiDAR HD et test d'un seuil résiduel resserré (5-6 m)

## Licence & citation

Code : à définir par le mainteneur (suggestion : MIT). Les données FORMS-T sont
sous **CC-BY-NC 4.0** — tout produit dérivé est non commercial et doit citer :
Schwartz, M. et al. (2025), *Remote Sensing of Environment* 330, 114959, et
Canopée — Forêts vivantes (2026), rapport méthodologique de l'Observatoire des
coupes rases.
