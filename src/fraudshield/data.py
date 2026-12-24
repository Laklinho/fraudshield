"""Téléchargement, nettoyage et découpage du jeu de transactions ULB."""
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "creditcard.csv"
DATA_URL = "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv"

FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]
TARGET = "Class"
SEED = 42


def load_raw(path: Path = DATA_PATH) -> pd.DataFrame:
    """Lit le CSV, en le téléchargeant (environ 150 Mo) s'il est absent."""
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        urlretrieve(DATA_URL, partial)
        partial.rename(path)
    return pd.read_csv(path)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Vérifie les colonnes, puis retire les lignes incomplètes et les doublons.

    `Time` (secondes depuis la première transaction) n'est pas une variable du
    modèle. Les doublons sont donc cherchés sans elle : sinon, deux lignes
    identiques pour le modèle pourraient tomber dans l'entraînement et le test.
    """
    missing = set(FEATURES + [TARGET]) - set(df.columns)
    if missing:
        raise ValueError(f"Colonnes manquantes : {sorted(missing)}")
    df = df.dropna(subset=FEATURES + [TARGET])
    df = df.drop_duplicates(subset=FEATURES + [TARGET])
    if (df["Amount"] < 0).any():
        raise ValueError("Certains montants sont négatifs.")
    return df.reset_index(drop=True)


def split(df: pd.DataFrame, test_size: float = 0.2):
    """Découpage stratifié : la proportion de fraudes est la même des deux côtés."""
    return train_test_split(
        df[FEATURES], df[TARGET], test_size=test_size,
        stratify=df[TARGET], random_state=SEED,
    )
