"""Modèles candidats, choix du seuil et métriques."""
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score,
    precision_recall_curve, precision_score, recall_score, roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from .data import SEED


def candidates() -> dict:
    # Les montants sont très étalés : on les passe en log avant de standardiser.
    log_amount = ColumnTransformer(
        [("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one"), ["Amount"])],
        remainder="passthrough",
    )
    return {
        "Référence (hasard)": DummyClassifier(strategy="prior"),
        "Régression logistique": make_pipeline(
            log_amount, StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000),
        ),
        "Forêt aléatoire": RandomForestClassifier(
            n_estimators=200, min_samples_leaf=2,
            class_weight="balanced_subsample", n_jobs=-1, random_state=SEED,
        ),
        "Gradient boosting": HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=200, max_leaf_nodes=15,
            min_samples_leaf=50, l2_regularization=1.0,
            early_stopping=False, random_state=SEED,
        ),
    }


def best_threshold(y_true, scores) -> float:
    """Seuil qui maximise le F1 (équilibre entre précision et rappel)."""
    precision, recall, thresholds = precision_recall_curve(y_true, scores)
    precision, recall = precision[:-1], recall[:-1]
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return float(thresholds[np.argmax(f1)])


def evaluate(y_true, scores, threshold: float) -> dict:
    predicted = (np.asarray(scores) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, predicted, labels=[0, 1]).ravel()
    return {
        "auc_pr": float(average_precision_score(y_true, scores)),
        "auc_roc": float(roc_auc_score(y_true, scores)),
        "precision": float(precision_score(y_true, predicted, zero_division=0)),
        "rappel": float(recall_score(y_true, predicted)),
        "f1": float(f1_score(y_true, predicted)),
        "vrais_positifs": int(tp), "faux_positifs": int(fp),
        "faux_negatifs": int(fn), "vrais_negatifs": int(tn),
    }
