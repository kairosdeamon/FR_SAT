# .mistral/ — workflows et agents Mistral

Ce répertoire contient la configuration des workflows et agents Mistral qui
pilotent ou automatisent le pipeline FR_SAT.

* `workflows/coupes-rases.yaml` — définition déclarative du pipeline (étapes,
  commandes, prérequis, sorties), directement exécutable par un agent ou un
  workflow Mistral step par step.

## Conventions

* Les workflows n'exécutent jamais d'opération destructive sans approbation
  (pas de push, pas de suppression de données).
* Les exécutions longues (région entière, France entière) passent par
  `scripts/run_region.py` avec une bbox explicite — jamais de run national
  implicite.
* Toute sortie de workflow est écrite dans `outputs/` (non versionné).
* Les identifiants STAC (teledetection) sont fournis comme credential, jamais
  en dur ni dans les logs.

## Intégration Mistral Studio

Le dépôt est conçu pour être déployé comme workflow Mistral
(déploiement depuis dépôt Git) : le YAML déclare les étapes, le dépôt fournit
le code, les credentials viennent du Studio.
