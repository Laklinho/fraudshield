"""Analyse les données, compare les modèles et enregistre le meilleur.

Usage : PYTHONPATH=src python -m fraudshield.train
"""
import json

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.base import clone
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from .data import FEATURES, ROOT, SEED, TARGET, clean, load_raw, split
from .demo import save_app_files
from .models import best_threshold, candidates, evaluate

REPORTS, MODELS = ROOT / "reports", ROOT / "models"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COLORS = ["#257de0", "#f47230", "#00b894"]


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=INK, fontsize=12, pad=12)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)


def plot_correlations(df):
    corr = df[FEATURES].corrwith(df[TARGET])
    top = corr[corr.abs().sort_values(ascending=False).index[:10]][::-1]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.barh(top.index, top.values, height=0.6, color=COLORS[0])
    ax.bar_label(bars, fmt="%.2f", padding=4, color=INK, fontsize=9)
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.margins(x=0.12)
    ax.grid(axis="x", color=GRID)
    style(ax, "Variables les plus corrélées à la fraude", "Corrélation avec la classe", "")
    fig.tight_layout()
    fig.savefig(REPORTS / "correlations.png", dpi=150)
    plt.close(fig)


def plot_pr(y_true, scores_by_model):
    fig, ax = plt.subplots(figsize=(7, 4.8))
    for (name, scores), color in zip(scores_by_model.items(), COLORS):
        precision, recall, _ = precision_recall_curve(y_true, scores)
        ap = average_precision_score(y_true, scores)
        ax.plot(recall, precision, color=color, lw=2, label=f"{name} (AUC-PR {ap:.3f})")
    ax.set(xlim=(0, 1), ylim=(0, 1.02))
    ax.grid(color=GRID)
    ax.legend(frameon=False, loc="lower left", labelcolor=INK)
    style(ax, "Précision et rappel en validation croisée", "Rappel", "Précision")
    fig.tight_layout()
    fig.savefig(REPORTS / "precision_rappel.png", dpi=150)
    plt.close(fig)


def main():
    REPORTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    raw = load_raw()
    df = clean(raw)
    data_summary = {
        "lignes_brutes": len(raw), "lignes_nettoyees": len(df),
        "valeurs_manquantes": int(raw.isna().sum().sum()),
        "fraudes": int(df[TARGET].sum()), "taux_fraude": float(df[TARGET].mean()),
        "montant_median": {
            "legitime": float(df.loc[df[TARGET] == 0, "Amount"].median()),
            "fraude": float(df.loc[df[TARGET] == 1, "Amount"].median()),
        },
    }
    print(json.dumps(data_summary, indent=2, ensure_ascii=False), flush=True)
    X_train, X_test, y_train, y_test = split(df)
    plot_correlations(df.loc[X_train.index])

    # Le choix du modèle et du seuil n'utilise que les données d'entraînement.
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    validation, scores_by_model, thresholds = {}, {}, {}
    for name, model in candidates().items():
        scores = cross_val_predict(
            clone(model), X_train, y_train, cv=cv, method="predict_proba")[:, 1]
        thresholds[name] = best_threshold(y_train, scores)
        validation[name] = evaluate(y_train, scores, thresholds[name])
        if not name.startswith("Référence"):
            scores_by_model[name] = scores
        print(name, validation[name], flush=True)
    plot_pr(y_train, scores_by_model)
    best = max(scores_by_model, key=lambda name: validation[name]["auc_pr"])

    # Le jeu de test ne sert qu'une fois, pour le modèle retenu.
    model = clone(candidates()[best]).fit(X_train, y_train)
    test = evaluate(y_test, model.predict_proba(X_test)[:, 1], thresholds[best])
    print("Retenu :", best, thresholds[best], test, flush=True)

    joblib.dump(
        {"model": model, "name": best, "threshold": thresholds[best], "features": FEATURES},
        MODELS / "fraudshield.joblib", compress=3)
    save_app_files(X_train, y_train, X_test, y_test, scores_by_model[best])
    (REPORTS / "metrics.json").write_text(json.dumps({
        "donnees": data_summary, "validation_croisee": validation,
        "modele_retenu": best, "seuil": thresholds[best], "test": test,
    }, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
