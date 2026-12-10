# Exécution sur Kaggle Notebooks

Alternative gratuite à une machine locale limitée en RAM : **~30 Go de RAM,
4 vCPU, ~20 Go de disque** pour une session de 12 h maximum. La voie rapide
SUFOSAT (lecture COG par blocs, ~1 Go de RAM pour le pilote Landes) y tourne
largement, et le run national par départements devient réaliste.

⚠️ Kaggle exige un **compte vérifié par téléphone** pour activer Internet.
Si vous ne souhaitez pas fournir de numéro : utiliser **GitHub Codespaces**
(section suivante), qui ne demande que le compte GitHub.

## Alternative sans vérification téléphonique — GitHub Codespaces

Gratuit (120 heures-cœurs + 15 Go de stockage/mois), directement dans le
navigateur, depuis le dépôt :

1. <https://github.com/kairosdeamon/FR_SAT> → bouton **Code** → onglet
   **Codespaces** → **Create codespace on main** ;
2. le dossier [.devcontainer](../.devcontainer/devcontainer.json) fait tout :
   image Python 3.12, `pip install -r requirements.txt`, `run_demo.py` de
   contrôle au premier démarrage (compter ~3-5 min) ;
3. dans le terminal : `make data` (téléchargements ~300 Mo) puis `make landes` ;
4. récupérer `outputs/` : clic droit sur le fichier dans l'explorateur VS Code
   → **Download**, ou `git add -f outputs/landes-sufosat/indicateurs.csv` sur
   une branche (déconseillé en main, outputs/ est ignoré).

Machine par défaut 2 cœurs / 8 Go de RAM : suffisant pour le pilote Landes
(~1 Go) ; passer à 4 cœurs / 16 Go (Codespaces → Change machine type) pour
les grosses emprises.

## Mise en route Kaggle (une fois)

1. **Compte Kaggle vérifié par téléphone** (obligatoire pour activer Internet) :
   kaggle.com → Settings → Phone verification ;
2. **Code → New Notebook** → **File → Import Notebook** → coller l'URL du
   fichier [`notebooks/frsat_kaggle.ipynb`](../notebooks/frsat_kaggle.ipynb)
   sur GitHub (ou copier les cellules à la main) ;
3. **Settings du notebook** : Internet **ON** (pas d'accélérateur nécessaire,
   aucun GPU dans ce pipeline).

## Ce que fait le notebook

1. Clone le dépôt dans `/kaggle/working/FR_SAT` (persisté entre sessions) ;
2. Installe `requirements.txt` (geopandas, rasterio, matplotlib sont
   préinstallés sur Kaggle) + `run_demo.py` de contrôle ;
3. Télécharge les données : raster SUFOSAT (Zenodo, ~250 Mo — **sans
   authentification**) et BD Forêt v2 Landes (API ouverte IGN) ;
4. Lance le run pilote Landes (`make landes` équivalent) ;
5. Affiche les indicateurs annuels et la carte des mailles hexagonales 2 km.

## Limites et contournements

| Limite Kaggle | Contournement |
|---|---|
| Session max ~12 h (CPU) | Le run Landes prend < 30 min ; sauvegarder les sorties (Save Version / Output) |
| Internet ~30 h/semaine (quota gratuit) | Les téléchargements ne se font qu'une fois : les données restent dans `/kaggle/working` tant que la session vit ; pour les conserver, créer un Kaggle Dataset avec `data/` |
| Pas de secret/token | La voie SUFOSAT n'a besoin d'aucune authentification (Zenodo + API IGN ouvertes) ; la voie FORMS-T (STAC authentifié) demande `teledetection login` interactif — à éviter sur Kaggle, préférer les fichiers Zenodo téléversés en Dataset privé |
| Disque /kaggle/working ~20 Go | Suffisant pour le national par départements si les `.7z` intermédiaires sont supprimés (comportement par défaut des scripts) |

## Variante Colab

Le même notebook fonctionne sur Google Colab (~12,7 Go de RAM) en remplaçant
`/kaggle/working` par `/content` — le run pilote Landes tient dans cette RAM ;
pour le national, préférer Kaggle.
