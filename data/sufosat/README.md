# data/sufosat/ — données SUFOSAT locales

Emplacement attendu pour les rasters SUFOSAT utilisés par la voie rapide
(`scripts/run_region.py --source sufosat`). Le dossier est ignoré par git :
seul ce README est versionné.

## Fichiers attendus (noms référencés dans `config.yaml`)

| Fichier | Contenu | Origine |
|---|---|---|
| `sufosat_dates.tif` | Raster national des dates de coupe (encodage YYDDD, 0 = pas de coupe), 10 m, ~250 Mo | Zenodo record 15004634 |
| `sufosat_proba.tif` | Raster de probabilité (%), optionnel (utilisé avec `--seuil-proba`) | Zenodo record 15004634 ou STAC (asset `proba`) |

## Téléchargement

Automatique (recommandé) :

```bash
python scripts/telecharger_sufosat.py            # dates + proba si disponibles
python scripts/telecharger_sufosat.py --dates-only
```

Manuel : télécharger `forest-clearcuts_mainland-france_sufosat_dates_v3.tif`
depuis <https://zenodo.org/records/15004634> puis le renommer
`sufosat_dates.tif` ici.

Sans fichier local, `run_region.py` bascule automatiquement sur la lecture COG
distante via STAC (authentification DataTerra/ORCID requise, `pip install
teledetection` puis `teledetection.sign_inplace()`).

## Vérification

```bash
python scripts/telecharger_sufosat.py --verifier
```
