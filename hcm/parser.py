"""Rule-based JD signal parser. Predicts the likely hiring-manager title with reasoning."""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass, field

SENIORITY = [  # (label, level, regex)
    ("intern", 0, r"\bintern(ship)?\b"),
    ("junior", 1, r"\b(junior|jr\.?|associate|entry[- ]level|graduate)\b"),
    ("mid", 2, r"\b(mid[- ]level|intermediate)\b"),
    ("senior", 3, r"\b(senior|sr\.?)\b"),
    ("staff", 4, r"\b(staff|principal|lead)\b"),
    ("manager", 5, r"\b(manager|head of)\b"),
    ("director", 6, r"\b(director|vp|vice president)\b"),
]

FUNCTIONS = {
    "Engineering": r"\b(engineer(ing)?|developer|software|backend|frontend|full[- ]stack|devops|sre)\b",
    "Data": r"\b(data (scien|analy|engineer)\w*|analytics|machine learning|\bml\b|bi\b)",
    "Product": r"\b(product (manager|management|owner)|\bpm\b)",
    "Design": r"\b(designer|ux|ui|design)\b",
    "Marketing": r"\b(marketing|growth|seo|content)\b",
    "Sales": r"\b(sales|account executive|business development|sdr|bdr)\b",
    "Operations": r"\b(operations|ops|supply chain|logistics)\b",
    "Research": r"\b(research(er)?|associate)\b",
    "Finance": r"\b(finance|accounting|fp&a)\b",
    "People": r"\b(recruit(er|ing)|talent|people ops|hr)\b",
}

REPORTS_RE = re.compile(
    r"report(?:s|ing|ed)?\s+(?:directly\s+)?(?:in)?to\b\s*:?\s*(?:the\s+)?"
    r"([A-Z][\w&/\-, ]{2,60}?)(?=[.;\n]|$| and |,? who\b)",
    re.IGNORECASE,
)
PARTNER_RE = re.compile(
    r"(?:partner(?:ing)?|work(?:ing)?|collaborat(?:e|ing))\s+(?:closely\s+)?with\s+(?:the\s+)?"
    r"([A-Za-z&/\-, ]{3,80}?)(?=[.;\n]|$)",
    re.IGNORECASE,
)
TITLE_WORD_RE = re.compile(
    r"\b(manager|director|head|vp|vice president|chief|cto|ceo|cfo|coo|cpo|cio|cmo|ciso|lead|"
    r"founder|president|officer|supervisor|principal|owner|gm|general manager)\b",
    re.IGNORECASE,
)
TEAM_RE = re.compile(
    r"(?i:(?:join(?:ing)?|lead(?:ing)?|part of|within|on|be)\s+(?:the|our)\s+|\bour\s+)"
    r"([A-Z][\w&/\-]*(?:\s+[A-Z][\w&/\-]*){0,3})\s+(?i:team)\b",
)
LINE_TEAM_RE = re.compile(r"^([A-Z][\w&/\-]*(?:\s+[A-Z][\w&/\-]*){0,2})\s+team\b", re.MULTILINE)
IC_MANAGER_RE = re.compile(
    r"\b(product|project|program|account|customer success|community|brand|content|category|"
    r"business|partnership|partner|talent|office|campaign|relationship)\s+manager\b",
    re.IGNORECASE,
)
LOCATION_RE = re.compile(
    r"(?:location|based in|office in|located in)\s*[:\-]?\s*([A-Z][\w ,.\-]{2,50}?)(?=[.;\n]|$)",
    re.IGNORECASE,
)
LOCATION_IN_RE = re.compile(
    r"\b(?:team|internship|role|office|position|hub)\s+in\s+"
    r"([A-Z][\w]+(?:,?\s+[A-Z][\w]+){0,2})"
)
REMOTE_RE = re.compile(r"\b(remote|hybrid|on-?site)\b", re.IGNORECASE)
RECRUITER_TAG_RE = re.compile(r"#LI-[A-Za-z0-9]{2,6}")

# seniority level -> typical manager title pattern. Heuristic, not a fact.
MANAGER_LADDER = {
    0: "{fn} Manager or Team Lead",
    1: "{fn} Manager",
    2: "{fn} Manager",
    3: "{fn} Manager or Senior Manager",
    4: "{fn} Manager or Director of {fn}",
    5: "Director of {fn}",
    6: "VP of {fn} or C-level",
}


@dataclass
class JDSignals:
    title: str = ""
    function: str = ""
    team: str = ""
    seniority: str = ""
    seniority_level: int = -1
    location: str = ""
    work_mode: str = ""
    reports_to: str = ""
    partners: list[str] = field(default_factory=list)
    recruiter_tags: list[str] = field(default_factory=list)
    predicted_manager_title: str = ""
    confidence: str = "low"
    reasoning: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(" ,.-")


def parse_jd(text: str, title: str = "") -> JDSignals:
    sig = JDSignals(title=title.strip())
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    head = f"{title}\n{text}"
    first_line = text.strip().splitlines()[0] if text.strip() else ""
    low_title = (title or first_line).lower()
    why = sig.reasoning

    title_for_level = IC_MANAGER_RE.sub(" ", low_title)  # "Product Manager" is an IC role
    for label, level, rx in SENIORITY:
        if re.search(rx, title_for_level, re.IGNORECASE):
            sig.seniority, sig.seniority_level = label, level
    if sig.seniority_level < 0:
        # Body text often names the boss ("Director of X"), so only trust IC-level words here.
        for label, level, rx in SENIORITY:
            if level < 5 and re.search(rx, text, re.IGNORECASE):
                sig.seniority, sig.seniority_level = label, level
                why.append(f"Seniority '{label}' inferred from body text (title had no signal).")
                break
    if sig.seniority_level < 0:
        sig.seniority, sig.seniority_level = "mid", 2
        why.append("No seniority keyword found; defaulted to mid.")

    for fn, rx in FUNCTIONS.items():
        if re.search(rx, low_title, re.IGNORECASE):
            sig.function = fn
            break
    if not sig.function:
        for fn, rx in FUNCTIONS.items():
            if re.search(rx, text, re.IGNORECASE):
                sig.function = fn
                why.append(f"Function '{fn}' inferred from body text.")
                break

    if m := TEAM_RE.search(head) or LINE_TEAM_RE.search(text):
        sig.team = _clean(m.group(1))
        why.append(f"Team name '{sig.team}' stated in JD.")
    elif "," in title:
        sig.team = _clean(title.split(",", 1)[1])
        why.append(f"Team '{sig.team}' taken from the title suffix (weak signal).")
    for m in REPORTS_RE.finditer(head):
        cand = _clean(m.group(1))
        if TITLE_WORD_RE.search(cand) and len(cand.split()) <= 8:  # skips "reports to share ..."
            sig.reports_to = cand
            why.append(f"JD states reporting line: '{sig.reports_to}'.")
            break
    sig.partners = [_clean(p) for p in PARTNER_RE.findall(head)][:3]
    if m := LOCATION_RE.search(head) or LOCATION_IN_RE.search(head):
        sig.location = _clean(m.group(1))
    if m := REMOTE_RE.search(head):
        sig.work_mode = m.group(1).lower()
    sig.recruiter_tags = sorted(set(RECRUITER_TAG_RE.findall(head)))
    if sig.recruiter_tags:
        why.append(
            f"Recruiter tag(s) {sig.recruiter_tags} found: a lead to the recruiter, not proof."
        )

    if sig.reports_to:
        sig.predicted_manager_title = sig.reports_to
        sig.confidence = "high"
    else:
        fn = sig.function or "Hiring"
        base = MANAGER_LADDER[sig.seniority_level].format(fn=fn)
        if not sig.function:
            base += " (function unclear)"
        sig.predicted_manager_title = f"{base} ({sig.team})" if sig.team else base
        sig.confidence = "medium" if sig.function and sig.team else "low"
        why.append(
            f"No 'reports to' clue; predicted from seniority '{sig.seniority}' "
            f"and function '{sig.function or 'unknown'}' via a one-to-two-level-up heuristic."
        )
    return sig
