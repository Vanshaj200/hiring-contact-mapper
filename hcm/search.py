"""Search helper: GENERATES query strings and a source checklist only.

This module never performs a network request. A human runs the queries manually.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .parser import JDSignals

MANAGER_TERMS = ["manager", "director", "head of", "lead", "vp"]
RECRUITER_TERMS = ["recruiter", "talent acquisition", "technical recruiter", "sourcer"]

CHECKLIST = [
    "Company careers page (the posting itself: look for 'meet the team', recruiter tag, contact)",
    "Company leadership / team / about page",
    "Company engineering or product blog (author bylines and team names)",
    "Company press releases and newsroom (leadership announcements)",
    "Conference talks / speaker pages naming the person and their team",
    "Public GitHub organisation or maintainers list (for engineering roles)",
    "Google X-ray queries below, run manually by a person",
    "Record source URL + date for each finding; require 2+ independent sources to mark Verified",
]


@dataclass
class SearchPlan:
    queries: list[dict]
    checklist: list[str]


def _q(s: str) -> str:
    return '"' + re.sub(r'["]', "", s.strip()) + '"'


def _or(terms: list[str]) -> str:
    return "(" + " OR ".join(_q(t) for t in terms) + ")"


def build_queries(company: str, signals: JDSignals, domain: str = "") -> list[dict]:
    c = _q(company)
    fn = signals.function
    team = signals.team
    loc = signals.location.split(",")[0].strip() if signals.location else ""
    out: list[dict] = []

    def add(purpose: str, q: str) -> None:
        out.append({"purpose": purpose, "query": " ".join(q.split())})

    pred = signals.predicted_manager_title.split(" (")[0]
    if pred:
        add("Predicted hiring manager title", f"{_q(pred.split(' or ')[0])} {c}")
    focus = " ".join(x for x in [_q(team) if team else (_q(fn) if fn else "")] if x)
    add(
        "Manager/director of the team (X-ray, profiles)",
        f"site:linkedin.com/in {c} {focus} {_or(MANAGER_TERMS)} {_q(loc) if loc else ''}",
    )
    add(
        "Recruiter for this role (X-ray, profiles)",
        f"site:linkedin.com/in {c} {_or(RECRUITER_TERMS)} {_q(loc) if loc else ''}",
    )
    if signals.recruiter_tags:
        add("Recruiter tag lead", f"{c} {_or(signals.recruiter_tags)}")
    if domain:
        add(
            "Company team / leadership pages",
            f"site:{domain} (inurl:team OR inurl:about OR inurl:leadership) {focus}",
        )
        add("Company blog bylines", f"site:{domain} (inurl:blog OR inurl:engineering) {focus}")
    add(
        "Press / announcements",
        f"{c} {focus} {_or(['appointed', 'joins as', 'promoted to', 'announces'])}",
    )
    if signals.reports_to:
        add("Stated reporting line from JD", f"{c} {_q(signals.reports_to)}")
    return out


def build_plan(company: str, signals: JDSignals, domain: str = "") -> SearchPlan:
    return SearchPlan(build_queries(company, signals, domain), list(CHECKLIST))


def to_markdown(company: str, plan: SearchPlan) -> str:
    lines = [
        f"# Search plan: {company}",
        "",
        "Run these manually. Do not automate.",
        "",
        "## Queries",
    ]
    lines += [f"- **{q['purpose']}**: `{q['query']}`" for q in plan.queries]
    lines += ["", "## Source checklist"] + [f"- [ ] {c}" for c in plan.checklist]
    return "\n".join(lines) + "\n"
