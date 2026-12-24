import numpy as np
import pandas as pd
import pytest

from fraudshield.data import FEATURES, TARGET, clean, split
from fraudshield.models import best_threshold, candidates, evaluate


@pytest.fixture
def df():
    rng = np.random.default_rng(0)
    data = pd.DataFrame(rng.normal(size=(500, 29)), columns=FEATURES)
    data["Amount"] = data["Amount"].abs() * 100
    data[TARGET] = 0
    data.loc[:49, TARGET] = 1
    data.loc[:49, "V1"] += 6
    data["Time"] = range(500)
    return data


def test_clean_removes_duplicates_even_if_time_differs(df):
    copy = df.iloc[[0]].assign(Time=9999)
    assert len(clean(pd.concat([df, copy]))) == len(df)


def test_clean_removes_missing_values(df):
    df.loc[3, "V5"] = np.nan
    assert len(clean(df)) == len(df) - 1


def test_clean_rejects_missing_column(df):
    with pytest.raises(ValueError, match="V7"):
        clean(df.drop(columns="V7"))


def test_split_is_stratified_and_disjoint(df):
    X_train, X_test, y_train, y_test = split(df)
    assert not set(X_train.index) & set(X_test.index)
    assert y_train.mean() == y_test.mean() == 0.1
    assert "Time" not in X_train


def test_threshold_and_metrics():
    y, scores = [0, 0, 1, 1], [0.1, 0.4, 0.6, 0.9]
    threshold = best_threshold(y, scores)
    assert threshold == 0.6
    result = evaluate(y, scores, threshold)
    assert result["f1"] == 1 and result["faux_positifs"] == 0


@pytest.mark.parametrize("name", [n for n in candidates() if not n.startswith("Référence")])
def test_models_learn_a_simple_signal(df, name):
    X_train, X_test, y_train, y_test = split(df)
    model = candidates()[name].fit(X_train, y_train)
    assert evaluate(y_test, model.predict_proba(X_test)[:, 1], 0.5)["auc_pr"] > 0.9
