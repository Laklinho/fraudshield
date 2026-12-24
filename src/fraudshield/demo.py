"""Prépare les fichiers dont l'application a besoin, en plus du modèle.

- transactions.json : 300 transactions du jeu de test, avec la vraie réponse ;
- reference.json    : à quoi ressemble une transaction normale ;
- seuils.json       : erreurs commises selon le seuil, en validation croisée.
"""
import json

import numpy as np
import pandas as pd

from .data import FEATURES, ROOT, SEED, TARGET

MODELS = ROOT / "models"
FRAUDS, TOTAL = 10, 300


def demo_transactions(X_test, y_test) -> list:
    """Tirage au hasard, sans regarder les prédictions : le modèle peut se tromper.

    Il y a 10 fraudes sur 300, bien plus que dans la réalité (0,17 %) :
    avec la vraie proportion, la démonstration n'en contiendrait souvent aucune.
    """
    test = pd.concat([X_test, y_test], axis=1)
    sample = test.groupby(TARGET, group_keys=False).sample(FRAUDS, random_state=SEED)
    others = test[test[TARGET] == 0].drop(sample.index, errors="ignore")
    sample = pd.concat([sample, others.sample(TOTAL - len(sample), random_state=SEED)])
    return [
        {"id": int(index), "fraude": bool(row[TARGET]),
         "transaction": {name: float(row[name]) for name in FEATURES}}
        for index, row in sample.sort_index().iterrows()
    ]


def reference(X_train, y_train) -> dict:
    """Médiane et écart-type des transactions légitimes d'entraînement."""
    normal = X_train[y_train == 0]
    return {"mediane": normal.median().to_dict(), "ecart_type": normal.std().to_dict()}


def threshold_curve(y_true, scores) -> dict:
    y_true, scores = np.asarray(y_true), np.asarray(scores)
    points = []
    for threshold in np.arange(2, 99) / 100:
        alerts = scores >= threshold
        points.append({
            "seuil": float(threshold),
            "fraudes_manquees": int((~alerts & (y_true == 1)).sum()),
            "fausses_alertes": int((alerts & (y_true == 0)).sum()),
        })
    return {"transactions": len(y_true), "fraudes": int(y_true.sum()), "points": points}


def save_app_files(X_train, y_train, X_test, y_test, scores):
    files = {
        "transactions.json": demo_transactions(X_test, y_test),
        "reference.json": reference(X_train, y_train),
        "seuils.json": threshold_curve(y_train, scores),
    }
    for name, content in files.items():
        (MODELS / name).write_text(json.dumps(content), encoding="utf-8")
