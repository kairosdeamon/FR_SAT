"""Étape 2 — Détection des pertes de hauteur (carte de perte de hauteur par année).

Un pixel est « perturbé » entre l'année n et n+1 si :
  * la perte de hauteur h[n] - h[n+1] >= seuil (5 m, limite de détection fiable de FORMS-T) ;
  * la perte persiste : les hauteurs suivantes restent au niveau post-perturbation
    (h[k] <= h[n+1] + tolérance) pendant au moins `persistance_annees` années (2 ans),
    sauf pour le dernier couple d'années de la série (exception du rapport).

Renvoie un tableau booléen (T-1, H, W) : perturbations par couple d'années.

La pile `stack` (T, H, W) doit être exprimée en mètres (diviser les rasters
FORMS-T, exprimés en centimètres, par 100 avant l'appel).
"""
import numpy as np


def detecter_pertes(
    stack: np.ndarray,
    seuil_m: float = 5.0,
    persistance_annees: int = 2,
    tolerance_repousse_m: float = 2.5,
) -> np.ndarray:
    T = stack.shape[0]
    if T < 2:
        raise ValueError("Il faut au moins deux années de cartes de hauteur.")
    pertes = (stack[:-1] - stack[1:]) >= seuil_m
    persiste = np.zeros_like(pertes, dtype=bool)
    for n in range(T - 1):
        reference = stack[n + 1]
        futures = stack[n + 2 :]
        if futures.shape[0] == 0:
            persiste[n] = pertes[n]
            continue
        requis = min(persistance_annees, futures.shape[0])
        stables = (futures <= reference + tolerance_repousse_m).sum(axis=0)
        persiste[n] = pertes[n] & (stables >= requis)
    return persiste


def premiere_detection(pertes: np.ndarray) -> np.ndarray:
    """Indice du couple d'années de la première perturbation, -1 si aucune."""
    indice = np.full(pertes.shape[1:], -1, dtype=np.int16)
    for n in range(pertes.shape[0] - 1, -1, -1):
        indice[pertes[n]] = n
    return indice
