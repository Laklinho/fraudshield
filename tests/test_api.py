import pytest
from fastapi.testclient import TestClient

from fraudshield.api import app

client = TestClient(app)
MISSED_FRAUD, DETECTED_FRAUD = 152739, 86832


@pytest.fixture
def transaction():
    return client.get("/exemples").json()[0]


def test_health():
    assert client.get("/sante").json()["statut"] == "ok"


def test_indicators():
    assert 0 < client.get("/indicateurs").json()["test"]["auc_pr"] <= 1


def test_prediction_is_consistent(transaction):
    body = client.post("/predictions", json=transaction).json()
    assert 0 <= body["score"] <= 1
    assert body["suspecte"] == (body["score"] >= body["seuil"]) == (body["niveau"] == "alerte")


@pytest.mark.parametrize("change", [{"Amount": -1}, {"V1": "abc"}, {"V1": None}, {"V99": 1}])
def test_invalid_values_are_rejected(transaction, change):
    assert client.post("/predictions", json=transaction | change).status_code == 422


def test_missing_feature_is_rejected(transaction):
    del transaction["V3"]
    assert client.post("/predictions", json=transaction).status_code == 422


def test_batch_gives_the_same_scores_as_single_calls():
    transactions = client.get("/exemples").json()[:5]
    batch = client.post("/predictions/lot", json={"transactions": transactions}).json()
    single = [client.post("/predictions", json=t).json()["score"] for t in transactions]
    assert [item["score"] for item in batch] == pytest.approx(single)


def test_empty_batch_is_rejected():
    assert client.post("/predictions/lot", json={"transactions": []}).status_code == 422


def test_reasons_are_sorted_and_really_lower_the_score():
    item = client.get(f"/transactions/{DETECTED_FRAUD}").json()
    reasons = item["analyse"]["raisons"]
    drops = [reason["baisse"] for reason in reasons]
    assert len(reasons) == 3 and drops == sorted(drops, reverse=True)
    changed = item["transaction"] | {reasons[0]["variable"]: reasons[0]["habituelle"]}
    after = client.post("/predictions", json=changed).json()["score"]
    assert item["score"] - after == pytest.approx(drops[0])


def test_queue_is_sorted_and_hides_the_answer():
    items = client.get("/transactions").json()
    assert len(items) == 300
    assert [i["score"] for i in items] == sorted((i["score"] for i in items), reverse=True)
    assert all(item["fraude"] is None and item["decision"] is None for item in items)


def test_decision_is_saved_and_reveals_the_answer():
    url = f"/transactions/{MISSED_FRAUD}"
    assert client.put(url + "/decision", json={"decision": "legitime"}).json()["fraude"] is True
    assert client.get(url).json()["decision"] == "legitime"
    client.put(url + "/decision", json={"decision": "fraude"})
    assert client.get(url).json()["decision"] == "fraude"
    assert client.delete("/decisions").status_code == 204
    assert client.get(url).json()["decision"] is None


def test_unknown_transaction_and_decision():
    assert client.get("/transactions/1000000000").status_code == 404
    assert client.put("/transactions/1000000000/decision", json={"decision": "fraude"}).status_code == 404
    assert client.put(f"/transactions/{MISSED_FRAUD}/decision", json={"decision": "?"}).status_code == 422


def test_lower_threshold_means_fewer_missed_frauds():
    rows = client.get("/seuils").json()["points"]
    missed, alerts = [r["fraudes_manquees"] for r in rows], [r["fausses_alertes"] for r in rows]
    assert missed == sorted(missed) and alerts == sorted(alerts, reverse=True)
