"""Tracker loading, normalisation, validation, duplicate detection and reporting."""

from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from rapidfuzz import fuzz

COLUMNS = [
    "posting_id",
    "company",
    "role_title",
    "posting_url",
    "team_from_jd",
    "contact_name",
    "contact_role",
    "contact_type",
    "source_1",
    "source_2",
    "source_3",
    "date_checked",
    "confidence",
    "status",
    "notes",
]
REQUIRED = ["posting_id", "company", "role_title", "posting_url", "date_checked", "status"]
CONTACT_REQUIRED = ["contact_name", "contact_role", "contact_type", "source_1"]
CONTACT_TYPES = {"hiring_manager", "recruiter", "leader"}
STATUSES = {"Verified", "Probable", "Unverified", "Rejected"}
CONFIDENCES = {"high", "medium", "low"}
DUP_THRESHOLD = 90

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,}\d|\d{3}[-. ]\d{4})(?!\d)")
TITLES_RE = re.compile(r"\b(dr|mr|mrs|ms|prof|phd|mba)\b\.?", re.I)


def normalize_name(name: str) -> str:
    n = (name or "").strip()
    if "," in n:
        last, _, first = n.partition(",")
        n = f"{first} {last}"
    n = TITLES_RE.sub(" ", n)
    n = re.sub(r"[^\w\s'-]", " ", n.lower(), flags=re.UNICODE)
    n = re.sub(r"\b[a-z]\b", " ", n)  # drop single-letter middle initials
    return re.sub(r"\s+", " ", n).strip()


def normalize_company(name: str) -> str:
    n = re.sub(r"[^\w\s]", " ", (name or "").lower())
    n = re.sub(r"\b(inc|llc|ltd|gmbh|corp|co|plc)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def _host(url: str) -> str:
    h = urlparse(url if "//" in url else "//" + url).netloc.lower().removeprefix("www.")
    return h


def _root(host: str) -> str:
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def sources_of(row: dict) -> list[str]:
    seen, out = set(), []
    for k in ("source_1", "source_2", "source_3"):
        s = (row.get(k) or "").strip()
        key = _host(s) + urlparse(s).path.rstrip("/") if s.startswith("http") else s.lower()
        if s and key not in seen:
            seen.add(key)
            out.append(s)
    return out


def is_first_party(source: str, row: dict) -> bool:
    if source.lower().startswith("company:"):
        return True
    if source.startswith("http"):
        return _root(_host(source)) == _root(_host(row.get("posting_url", "")))
    return False


def independent_sources(row: dict) -> int:
    """Count distinct sources; two URLs on the same host count once unless first-party differs."""
    hosts = set()
    for s in sources_of(row):
        hosts.add(_root(_host(s)) if s.startswith("http") else s.lower())
    return len(hosts)


def suggest_confidence(row: dict) -> str:
    """Rules: high = 2+ independent sources incl. one first-party; medium = 2+ sources,
    or 1 first-party source; low otherwise."""
    n = independent_sources(row)
    fp = any(is_first_party(s, row) for s in sources_of(row))
    if n >= 2 and fp:
        return "high"
    if n >= 2 or fp:
        return "medium"
    return "low"


@dataclass
class Issue:
    posting_id: str
    level: str  # error | warning
    message: str


def validate_row(row: dict) -> list[Issue]:
    pid = row.get("posting_id", "?")
    issues: list[Issue] = []
    err = lambda m: issues.append(Issue(pid, "error", m))  # noqa: E731
    warn = lambda m: issues.append(Issue(pid, "warning", m))  # noqa: E731

    for f in REQUIRED:
        if not (row.get(f) or "").strip():
            err(f"missing required field '{f}'")
    for k, v in row.items():
        phone_exempt = k in {"posting_id", "posting_url", "date_checked"} or k.startswith("source_")
        if v and (EMAIL_RE.search(v) or (not phone_exempt and PHONE_RE.search(v))):
            err(
                f"field '{k}' looks like an email or phone number; personal contact data is not stored"
            )
    status = (row.get("status") or "").strip()
    if status and status not in STATUSES:
        err(f"invalid status '{status}'")
    conf = (row.get("confidence") or "").strip().lower()
    if conf and conf not in CONFIDENCES:
        err(f"invalid confidence '{conf}'")
    ctype = (row.get("contact_type") or "").strip()
    if ctype and ctype not in CONTACT_TYPES:
        err(f"invalid contact_type '{ctype}'")
    if status in {"Verified", "Probable"}:
        for f in CONTACT_REQUIRED:
            if not (row.get(f) or "").strip():
                err(f"status {status} requires '{f}'")
    if status == "Verified":
        if independent_sources(row) < 2:
            err("Verified needs 2+ independent sources")
        if conf == "low":
            err("Verified cannot have low confidence")
    if status == "Rejected" and not (row.get("notes") or "").strip():
        warn("Rejected lead should say why in notes")
    if (
        status != "Rejected"
        and conf
        and row.get("contact_name")
        and conf != suggest_confidence(row)
    ):
        warn(f"confidence '{conf}' differs from rule-based suggestion '{suggest_confidence(row)}'")
    return issues


def find_duplicates(
    rows: list[dict], threshold: int = DUP_THRESHOLD
) -> list[tuple[str, str, float]]:
    """Possible duplicate contacts: same company (fuzzy) and similar normalised names."""
    out = []
    prepared = [
        (
            r.get("posting_id", ""),
            normalize_company(r.get("company", "")),
            normalize_name(r.get("contact_name", "")),
        )
        for r in rows
    ]
    for i in range(len(prepared)):
        for j in range(i + 1, len(prepared)):
            (ida, ca, na), (idb, cb, nb) = prepared[i], prepared[j]
            if not na or not nb or fuzz.ratio(ca, cb) < 90:
                continue
            ta, tb = na.replace("-", " ").split(), nb.replace("-", " ").split()
            score = max(fuzz.ratio(na, nb), fuzz.token_sort_ratio(na, nb))
            if (
                len(ta) >= 2
                and len(tb) >= 2
                and ta[0] == tb[0]
                and (set(ta) <= set(tb) or set(tb) <= set(ta))
            ):
                score = max(score, 95.0)  # same first name, one surname set contains the other
            if score >= threshold:
                out.append((ida, idb, round(score, 1)))
    return out


@dataclass
class Summary:
    total: int = 0
    by_status: dict = field(default_factory=dict)
    by_confidence: dict = field(default_factory=dict)
    by_type: dict = field(default_factory=dict)
    rejected_leads: int = 0
    verified: int = 0
    errors: int = 0
    warnings: int = 0
    duplicates: int = 0


def load_tracker(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def save_tracker(path: str | Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def analyse(rows: list[dict]):
    issues = [i for r in rows for i in validate_row(r)]
    dups = find_duplicates(rows)
    s = Summary(total=len(rows))
    s.by_status = dict(Counter(r.get("status", "") or "(blank)" for r in rows))
    s.by_confidence = dict(Counter(r.get("confidence", "") or "(blank)" for r in rows))
    s.by_type = dict(Counter(r.get("contact_type", "") or "(blank)" for r in rows))
    s.rejected_leads = s.by_status.get("Rejected", 0)
    s.verified = s.by_status.get("Verified", 0)
    s.errors = sum(i.level == "error" for i in issues)
    s.warnings = sum(i.level == "warning" for i in issues)
    s.duplicates = len(dups)
    return s, issues, dups


def report_markdown(s: Summary, issues: list[Issue], dups: list) -> str:
    rate = f"{s.verified / s.total:.0%}" if s.total else "n/a"
    lines = [
        "# Tracker summary",
        "",
        f"- Postings/rows: {s.total}",
        f"- Verified: {s.verified} ({rate})",
        f"- Rejected leads: {s.rejected_leads}",
        f"- Possible duplicates: {s.duplicates}",
        f"- Validation errors: {s.errors}, warnings: {s.warnings}",
        "",
        "## By status",
        *[f"- {k}: {v}" for k, v in sorted(s.by_status.items())],
        "",
        "## By confidence",
        *[f"- {k}: {v}" for k, v in sorted(s.by_confidence.items())],
        "",
        "## By contact type",
        *[f"- {k}: {v}" for k, v in sorted(s.by_type.items())],
        "",
    ]
    if dups:
        lines += ["## Possible duplicates", *[f"- {a} ~ {b} (score {sc})" for a, b, sc in dups], ""]
    if issues:
        lines += ["## Issues", *[f"- [{i.level}] {i.posting_id}: {i.message}" for i in issues], ""]
    return "\n".join(lines)


def write_reports(rows: list[dict], out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s, issues, dups = analyse(rows)
    md = out / "summary.md"
    md.write_text(report_markdown(s, issues, dups), encoding="utf-8")
    csv_path = out / "summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value"])
        w.writerows(
            [
                ["total", s.total],
                ["verified", s.verified],
                ["rejected_leads", s.rejected_leads],
                ["possible_duplicates", s.duplicates],
                ["errors", s.errors],
                ["warnings", s.warnings],
                *[[f"status:{k}", v] for k, v in sorted(s.by_status.items())],
                *[[f"confidence:{k}", v] for k, v in sorted(s.by_confidence.items())],
            ]
        )
    return md, csv_path
