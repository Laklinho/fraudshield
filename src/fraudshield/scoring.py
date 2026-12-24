"""Score, niveau de risque et explication d'une transaction."""
import json
from functools import lru_cache

import joblib
import pandas as pd

from .data import ROOT

MODELS = ROOT / "models"
# En dessous du seuil d'alerte, mais assez élevé pour mériter un coup d'œil.
WATCH_LEVEL = 0.10


@lru_cache
def load_model() -> dict:
    bundle = joblib.load(MODELS / "fraudshield.joblib")
    if hasattr(bundle["model"], "n_jobs"):
        bundle["model"].n_jobs = 1  # plus rapide pour peu de transactions
    return bundle


@lru_cache
def load_json(name: str):
    return json.loads((MODELS / name).read_text(encoding="utf-8"))


def score(transactions: list[dict]) -> list[float]:
    bundle = load_model()
    rows = pd.DataFrame(transactions)[bundle["features"]].astype(float)
    return [float(value) for value in bundle["model"].predict_proba(rows)[:, 1]]


def level(value: float) -> str:
    if value >= load_model()["threshold"]:
        return "alerte"
    return "surveiller" if value >= WATCH_LEVEL else "faible"


def explain(transaction: dict, count: int = 3) -> list[dict]:
    """Variables qui font le plus monter le score.

    Chaque variable est remplacée à tour de rôle par sa valeur habituelle. Si le
    score baisse, c'est qu'elle contribuait au risque. Les baisses ne s'additionnent
    pas : plusieurs variables peuvent porter la même information.
    """
    features = load_model()["features"]
    reference = load_json("reference.json")
    usual, spread = reference["mediane"], reference["ecart_type"]
    variants = [transaction | {name: usual[name]} for name in features]
    before, *after = score([transaction] + variants)
    reasons = [
        {"variable": name, "baisse": before - value, "valeur": transaction[name],
         "habituelle": usual[name],
         "ecart": abs(transaction[name] - usual[name]) / spread[name]}
        for name, value in zip(features, after) if before - value >= 0.01
    ]
    return sorted(reasons, key=lambda reason: -reason["baisse"])[:count]
