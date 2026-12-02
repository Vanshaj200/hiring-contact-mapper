"""Vercel serverless API (FastAPI). Serves fictional sample data; stateless parse/search only.
LLM mode is intentionally NOT exposed here so no API keys live on the hosted app."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from hcm import search, verify
from hcm.parser import parse_jd

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="Hiring Contact Mapper")


class JDIn(BaseModel):
    text: str
    title: str = ""
    company: str = ""
    domain: str = ""


@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT / "public" / "index.html").read_text(encoding="utf-8")


@app.get("/api/tracker")
def tracker():
    return verify.load_tracker(ROOT / "data" / "tracker.csv")


@app.get("/api/summary")
def summary():
    s, issues, dups = verify.analyse(verify.load_tracker(ROOT / "data" / "tracker.csv"))
    return {
        "summary": s.__dict__,
        "issues": [i.__dict__ for i in issues],
        "duplicates": [{"a": a, "b": b, "score": sc} for a, b, sc in dups],
    }


@app.post("/api/parse")
def parse(body: JDIn):
    sig = parse_jd(body.text[:20000], body.title)
    out = {"signals": sig.to_dict()}
    if body.company:
        plan = search.build_plan(body.company, sig, body.domain)
        out["search"] = {"queries": plan.queries, "checklist": plan.checklist}
    return out
