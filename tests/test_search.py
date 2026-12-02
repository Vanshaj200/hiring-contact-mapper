from hcm.parser import parse_jd
from hcm.search import build_plan


def test_queries_generated_without_network(monkeypatch):
    import socket

    def boom(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(socket, "socket", boom)
    sig = parse_jd("Join the Platform team. Reports to the Director of Engineering.", "Engineer")
    plan = build_plan("Acme", sig, "acme.example.com")
    qs = [q["query"] for q in plan.queries]
    assert any('"Acme"' in q and "site:linkedin.com/in" in q for q in qs)
    assert any(q.startswith("site:acme.example.com") for q in qs)
    assert plan.checklist
