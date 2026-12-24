"""API de FraudShield.

Usage : PYTHONPATH=src uvicorn fraudshield.api:app
"""
import json
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, create_model

from . import journal
from .data import FEATURES, ROOT
from .scoring import explain, level, load_json, load_model, score

Number = Annotated[float, Field(allow_inf_nan=False)]
Amount = Annotated[float, Field(ge=0, allow_inf_nan=False)]
# Les 29 variables sont obligatoires ; toute variable inconnue est refusée.
Transaction = create_model(
    "Transaction", __config__=ConfigDict(extra="forbid"),
    **{name: (Amount if name == "Amount" else Number, ...) for name in FEATURES},
)


class Reason(BaseModel):
    variable: str
    baisse: float = Field(description="Baisse du score si la variable reprend sa valeur habituelle.")
    valeur: float
    habituelle: float
    ecart: float = Field(description="Distance à la valeur habituelle, en écarts-types.")


class Prediction(BaseModel):
    score: float = Field(description="Score de risque entre 0 et 1. Ce n'est pas une probabilité calibrée.")
    seuil: float
    niveau: Literal["faible", "surveiller", "alerte"]
    suspecte: bool
    raisons: list[Reason]


class Batch(BaseModel):
    transactions: list[Transaction] = Field(min_length=1, max_length=5000)


class Decision(BaseModel):
    decision: Literal["fraude", "legitime"]


app = FastAPI(
    title="FraudShield",
    description="Aide à l'analyse : le résultat doit être vérifié par une personne.",
)


def predict(transaction: dict) -> Prediction:
    value = score([transaction])[0]
    threshold = load_model()["threshold"]
    return Prediction(score=value, seuil=threshold, niveau=level(value),
                      suspecte=value >= threshold, raisons=explain(transaction))


@lru_cache
def scored_transactions() -> dict[int, dict]:
    items = load_json("transactions.json")
    scores = score([item["transaction"] for item in items])
    return {item["id"]: item | {"score": value} for item, value in zip(items, scores)}


def find(transaction_id: int) -> dict:
    if transaction_id not in scored_transactions():
        raise HTTPException(404, "Transaction inconnue")
    return scored_transactions()[transaction_id]


def summary(item: dict, decisions: dict) -> dict:
    """La vraie réponse n'est donnée qu'une fois la décision prise."""
    decision = decisions.get(item["id"])
    return {
        "id": item["id"], "montant": item["transaction"]["Amount"],
        "score": item["score"], "niveau": level(item["score"]),
        "decision": decision["decision"] if decision else None,
        "fraude": item["fraude"] if decision else None,
    }


@app.get("/sante", tags=["Service"])
def health():
    return {"statut": "ok", "modele": load_model()["name"]}


@app.get("/indicateurs", tags=["Modèle"])
def indicators():
    return json.loads((ROOT / "reports" / "metrics.json").read_text(encoding="utf-8"))


@app.get("/seuils", tags=["Modèle"])
def thresholds():
    return load_json("seuils.json")


@app.get("/reference", tags=["Modèle"])
def usual_values():
    return load_json("reference.json")["mediane"]


@app.post("/predictions", response_model=Prediction, tags=["Prédiction"])
def predict_one(transaction: Transaction):
    return predict(transaction.model_dump())


@app.post("/predictions/lot", tags=["Prédiction"])
def predict_batch(batch: Batch):
    scores = score([transaction.model_dump() for transaction in batch.transactions])
    return [{"score": value, "niveau": level(value)} for value in scores]


@app.get("/exemples", tags=["Prédiction"])
def examples():
    """30 transactions prêtes à être envoyées à /predictions, dont quelques-unes à risque."""
    ranked = sorted(scored_transactions().values(), key=lambda item: -item["score"])
    chosen = ranked[:6] + ranked[6::12][:24]
    return [item["transaction"] for item in sorted(chosen, key=lambda item: item["id"])]


@app.get("/transactions", tags=["Alertes"])
def list_transactions():
    decisions = journal.read()
    items = [summary(item, decisions) for item in scored_transactions().values()]
    return sorted(items, key=lambda item: -item["score"])


@app.get("/transactions/{transaction_id}", tags=["Alertes"])
def read_transaction(transaction_id: int):
    item = find(transaction_id)
    return summary(item, journal.read()) | {
        "transaction": item["transaction"], "analyse": predict(item["transaction"])}


@app.put("/transactions/{transaction_id}/decision", tags=["Alertes"])
def decide(transaction_id: int, body: Decision):
    item = find(transaction_id)
    journal.save(transaction_id, body.decision)
    return summary(item, journal.read())


@app.delete("/decisions", status_code=204, tags=["Alertes"])
def reset_decisions():
    journal.clear()
