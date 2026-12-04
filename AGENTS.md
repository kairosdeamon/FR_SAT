# AGENTS.md — conventions du dépôt FR_SAT

Reproduction open-source de la méthodologie Canopée (Observatoire des coupes rases)
de détection des coupes rases par suivi satellitaire. Contexte complet dans
`docs/methodologie.md`.

## Objectif du dépôt

Passer des cartes de hauteur annuelles FORMS-T (10 m, 2018-2024) à une couche
vectorielle nationale de coupes rases, des indicateurs annuels et une carte de
pression par maille hexagonale de 2 km.

## Arborescence

```
config.yaml               tous les seuils de la méthode (source de vérité)
src/coupes_rases/         un module par étape du rapport (etape1..etape6)
scripts/run_demo.py       test end-to-end sur scénario synthétique (à faire passer avant tout commit)
scripts/run_region.py     traitement d'une bbox réelle
docs/                     methodologie.md · donnees.md · pipeline.md
.mistral/                 workflows et conventions d'agents Mistral
```

## Règles

1. **Seuils** : jamais de valeur de seuil codée en dur dans les modules. Tout
   paramètre passe par `config.yaml` (clés `parametres.etapeN.*`). Toute
   modification d'un seuil doit citer la justification (rapport, calibrage,
   validation terrain) dans le message de commit et dans `docs/methodologie.md`.
2. **Unités** : les rasters FORMS-T sont en **centimètres** ; `etape2_pertes`
   travaille en **mètres** (convertir avant appel). Surfaces internes en m²,
   sorties en hectares.
3. **CRS** : tout le géotraitement en Lambert 93 (EPSG:2154). Convertir les
   entrées externes à l'import, jamais en cours de chaîne.
4. **Tests** : `python scripts/run_demo.py` doit passer (exit 0) avant tout commit
   touchant `src/` ou `config.yaml`. Toute nouvelle étape ou filtre doit être
   couvert par un cas du scénario synthétique.
5. **Style** : Python 3.12, type hints, docstrings en français, pas de dépendance
   nouvelle sans justification (préférer numpy/shapely/geopandas/rasterio déjà
   présents). Pas de commentaires triviaux ; documenter les choix méthodologiques
   dans les docstrings uniquement quand ils s'écartent du rapport.
6. **Données** : ne jamais commiter de données volumineuses ni de tokens
   (`data/` et `outputs/` sont ignorés). Les secrets STAC/teledetection restent
   locaux.
7. **Fidélité au rapport** : la référence est
   [le PDF méthodologie Canopée (02/2026)](https://www.canopee.ong/wp-content/uploads/2026/02/canopee-rapport-ocr-methodologie.pdf).
   Tout écart volontaire doit être documenté comme « écart assumé » dans
   `docs/methodologie.md` avec sa motivation (ex. tolérance de repousse 2,5 m).
8. **Traçabilité des sources** : toute nouvelle source de données est ajoutée à
   `docs/donnees.md` avec URL d'accès, licence et usage exact.

## Points de vigilance méthodologique

* Le rapport produit des **ordres de grandeur comparables dans le temps**, pas des
  mesures exhaustives — ne pas présenter les sorties comme des surfaces exactes.
* Datation non calendaire (mai-septembre → mai-septembre) : garder les libellés
  `annee_debut` / `annee_fin` dans les sorties.
* Tempêtes, dépérissements et coupes sanitaires sont **inclus** par conception ;
  seuls les incendies sont filtrés (BDIFF).
* BD Forêt v2 (2007-2018) sert de masque statique : ne pas l'utiliser pour dater
  quoi que ce soit.
