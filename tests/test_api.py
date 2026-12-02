from fastapi.testclient import TestClient

from api.index import app

c = TestClient(app)


def test_summary_and_tracker():
    assert c.get("/api/summary").json()["summary"]["rejected_leads"] == 1
    assert len(c.get("/api/tracker").json()) == 5


def test_parse_endpoint_returns_queries():
    r = c.post(
        "/api/parse",
        json={"text": "Reports to the Head of Data.", "title": "Data Analyst", "company": "Acme"},
    )
    d = r.json()
    assert d["signals"]["predicted_manager_title"] == "Head of Data"
    assert d["search"]["queries"]


def test_home_serves_dashboard():
    r = c.get("/")
    assert r.status_code == 200 and "Hiring Contact Mapper" in r.text
