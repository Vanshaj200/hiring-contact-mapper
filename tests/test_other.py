import json

import pytest

from hcm import jd_fetch, llm, sheets
from hcm.verify import COLUMNS, load_tracker


def test_greenhouse_url_parsing_and_allowlist():
    assert jd_fetch.parse_greenhouse_url("https://boards.greenhouse.io/acme/jobs/123") == (
        "acme",
        "123",
    )
    with pytest.raises(ValueError):
        jd_fetch.parse_greenhouse_url("https://www.linkedin.com/jobs/view/123")


def test_html_to_text():
    assert "Hello" in jd_fetch.html_to_text(
        "&lt;p&gt;Hello&lt;/p&gt;&lt;ul&gt;&lt;li&gt;x&lt;/li&gt;&lt;/ul&gt;"
    )


def test_llm_requires_key_and_valid_provider():
    with pytest.raises(RuntimeError):
        llm.refine("jd", "g", "groq", env={})
    with pytest.raises(ValueError):
        llm.refine("jd", "g", "nope", env={})


def test_llm_openai_compatible_and_anthropic():
    out = '{"predicted_manager_title": "Head of Data", "reasoning": "r"}'

    def fake_oa(url, headers, body):
        assert headers["Authorization"] == "Bearer k"
        return {"choices": [{"message": {"content": f"```json\n{out}\n```"}}]}

    assert (
        llm.refine("jd", "g", "groq", env={"GROQ_API_KEY": "k"}, post=fake_oa)[
            "predicted_manager_title"
        ]
        == "Head of Data"
    )

    def fake_an(url, headers, body):
        assert headers["x-api-key"] == "k"
        return {"content": [{"text": out}]}

    assert (
        llm.refine("jd", "g", "anthropic", env={"ANTHROPIC_API_KEY": "k"}, post=fake_an)["provider"]
        == "anthropic"
    )
    # ollama needs no key
    llm.refine(
        "jd",
        "g",
        "ollama",
        env={},
        post=lambda u, h, b: {"choices": [{"message": {"content": out}}]},
    )


class FakeWS:
    def __init__(self, rows=None):
        self.data, self.rows = None, rows or []

    def clear(self):
        self.data = None

    def update(self, values):
        self.data = values

    def get_all_records(self):
        return self.rows


def test_sheets_push_pull_roundtrip(tmp_path):
    ws = FakeWS()
    n = sheets.push("data/tracker.csv", "id", ws=ws)
    assert n == len(load_tracker("data/tracker.csv")) and ws.data[0] == COLUMNS
    ws2 = FakeWS([dict(zip(COLUMNS, ["x"] * len(COLUMNS), strict=True))])
    out = tmp_path / "t.csv"
    assert sheets.pull(str(out), "id", ws=ws2) == 1
    assert json.dumps(load_tracker(out)[0]["company"]) == '"x"'


def test_lever_url_parsing_and_fetch():
    url = "https://jobs.lever.co/acme/5ac21346-8e0c-4494-8e7a-3eb92ff77902"
    assert jd_fetch.parse_lever_url(url)[1:] == ("acme", "5ac21346-8e0c-4494-8e7a-3eb92ff77902")
    with pytest.raises(ValueError):
        jd_fetch.parse_lever_url("https://example.com/acme/5ac21346-8e0c-4494-8e7a-3eb92ff77902")

    payload = {
        "text": "Data Analyst",
        "categories": {"team": "Analytics", "location": "Remote"},
        "descriptionPlain": "Reports to the Head of Data.",
        "lists": [],
        "hostedUrl": url,
    }

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps(payload).encode()

    seen = {}

    def opener(req, timeout):
        seen["url"] = req.full_url
        return R()

    j = jd_fetch.fetch_job(url, opener)
    assert seen["url"].startswith("https://api.lever.co/v0/postings/acme/")
    assert j["title"] == "Data Analyst" and "Analytics team" in j["text"]
