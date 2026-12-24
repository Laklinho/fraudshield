from pathlib import Path

import pandas as pd
import pytest
import requests
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from fraudshield.api import app

PAGE = str(Path(__file__).parents[1] / "src" / "fraudshield" / "interface.py")
client = TestClient(app)


@pytest.fixture
def api(monkeypatch):
    """Relie l'interface à la vraie API, sans ouvrir de port."""
    def request(method, url, timeout=None, **kwargs):
        reply = client.request(method, url.removeprefix("http://localhost:8000"), **kwargs)
        response = requests.Response()
        response.status_code, response._content = reply.status_code, reply.content
        return response

    monkeypatch.setattr(requests, "request", request)


def run_page(name: str) -> AppTest:
    """Exécute une seule page : AppTest ne suit pas les liens du menu."""
    def script(path, name):
        import runpy

        import streamlit as st
        navigation = st.navigation
        st.navigation = lambda pages: type("Page", (), {"run": staticmethod(lambda: None)})
        try:
            module = runpy.run_path(path)
        finally:
            st.navigation = navigation
        module[name]()

    page = AppTest.from_function(script, kwargs={"path": PAGE, "name": name}, default_timeout=30).run()
    assert not page.exception
    return page


def test_alert_page_shows_the_riskiest_transaction_and_saves_a_decision(api):
    page = AppTest.from_file(PAGE, default_timeout=30).run()
    assert not page.exception and not page.error
    assert page.metric[0].value == "300"
    next(button for button in page.button if button.label == "C'est une fraude").click().run()
    assert not page.exception
    assert "En réalité" in (page.success or page.warning)[0].value
    assert sum(item["decision"] == "fraude" for item in client.get("/transactions").json()) == 1


@pytest.mark.parametrize("name", ["file_page", "threshold_page", "performance_page", "help_page"])
def test_other_pages_open(api, name):
    assert run_page(name).title


def test_threshold_page_reacts_to_costs(api):
    page = run_page("threshold_page")
    before = page.info[0].value
    page.number_input[0].set_value(5000).run()
    assert not page.exception and page.info[0].value != before


def test_file_page_scores_a_file_and_explains_errors(api):
    good = pd.DataFrame(client.get("/exemples").json())
    page = run_page("file_page")
    page.file_uploader[0].upload("ok.csv", good.to_csv(index=False).encode(), "text/csv").run()
    assert not page.exception and not page.error
    assert page.metric[0].value == str(len(good))

    bad = good.copy()
    bad.loc[2, "V4"] = None
    for table, message in [(good.drop(columns="V9"), "V9"), (bad, "ligne 4")]:
        page = run_page("file_page")
        page.file_uploader[0].upload("x.csv", table.to_csv(index=False).encode(), "text/csv").run()
        assert not page.exception and message in page.error[0].value


def test_page_explains_when_api_is_down(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("refus")
    monkeypatch.setattr(requests, "request", fail)
    page = AppTest.from_file(PAGE, default_timeout=30).run()
    assert not page.exception
    assert "L'API ne répond pas" in page.error[0].value
