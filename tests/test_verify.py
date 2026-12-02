import pytest

from hcm import verify as v

BASE = {
    "posting_id": "T1",
    "company": "Acme Inc",
    "role_title": "Eng",
    "posting_url": "https://acme.example.com/jobs/1",
    "team_from_jd": "Platform",
    "contact_name": "Jane Doe",
    "contact_role": "Director",
    "contact_type": "hiring_manager",
    "source_1": "https://acme.example.com/team",
    "source_2": "https://press.example.org/a",
    "source_3": "",
    "date_checked": "2026-01-10",
    "confidence": "high",
    "status": "Verified",
    "notes": "",
}


def row(**kw):
    return {**BASE, **kw}


def msgs(r):
    return [i.message for i in v.validate_row(r) if i.level == "error"]


def test_valid_verified_row():
    assert msgs(row()) == []


def test_verified_needs_two_sources():
    assert any("2+" in m for m in msgs(row(source_2="")))


def test_same_domain_sources_count_once():
    r = row(source_2="https://acme.example.com/about")
    assert any("2+" in m for m in msgs(r))


def test_duplicate_source_counts_once():
    assert any("2+" in m for m in msgs(row(source_2=BASE["source_1"])))


def test_required_fields():
    assert any("company" in m for m in msgs(row(company="")))


def test_rejects_email_and_phone():
    assert any("email" in m for m in msgs(row(notes="mail jane@acme.com")))
    assert any("phone" in m for m in msgs(row(notes="call +1 415 555 0132")))


def test_dates_and_urls_not_flagged_as_phone():
    assert msgs(row(source_1="https://x.example.com/p/1234567890123")) == []


def test_invalid_enums():
    assert any("status" in m for m in msgs(row(status="Done")))
    assert any("contact_type" in m for m in msgs(row(contact_type="ceo")))


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Dr. Jane Q. Doe", "jane doe"),
        ("Doe, Jane", "jane doe"),
        ("  JANE   DOE ", "jane doe"),
    ],
)
def test_normalize_name(raw, expected):
    assert v.normalize_name(raw) == expected


def test_confidence_rules():
    assert v.suggest_confidence(row()) == "high"
    assert v.suggest_confidence(row(source_2="")) == "medium"  # one first-party source
    assert v.suggest_confidence(row(source_1="https://a.example.org/x", source_2="")) == "low"


def test_duplicate_detection_same_company_only():
    a = row(posting_id="A", contact_name="Jane Q. Doe")
    b = row(posting_id="B", contact_name="Doe, Jane", company="ACME, Inc.")
    c = row(posting_id="C", contact_name="Jane Doe", company="Other Corp")
    d = row(posting_id="D", contact_name="John Smith")
    pairs = {(x, y) for x, y, _ in v.find_duplicates([a, b, c, d])}
    assert pairs == {("A", "B")}


def test_rejected_count_and_reports(tmp_path):
    rows = [
        row(),
        row(
            posting_id="T2",
            contact_name="Sam Lee",
            status="Rejected",
            notes="wrong team",
            confidence="low",
        ),
    ]
    s, _, _ = v.analyse(rows)
    assert s.rejected_leads == 1 and s.verified == 1
    md, csv_path = v.write_reports(rows, tmp_path)
    assert "Rejected leads: 1" in md.read_text()
    assert "rejected_leads,1" in csv_path.read_text()


def test_sample_tracker_is_clean():
    rows = v.load_tracker("data/tracker.csv")
    s, _, dups = v.analyse(rows)
    assert s.errors == 0
    assert dups  # sample intentionally contains a duplicate pair


def test_compound_surname_flagged_but_different_people_not():
    base = row()
    a = row(posting_id="A", contact_name="Maria Garcia")
    b = row(posting_id="B", contact_name="Maria Garcia-Lopez")
    c = row(posting_id="C", contact_name="Sam Kim")
    d = row(posting_id="D", contact_name="Sam Park")
    pairs = {(x, y) for x, y, _ in v.find_duplicates([a, b, c, d])}
    assert pairs == {("A", "B")}
    assert base["contact_name"] == "Jane Doe"


def test_short_phone_number_rejected():
    assert any("phone" in m for m in msgs(row(notes="call 555-1234")))
