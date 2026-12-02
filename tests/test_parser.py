from hcm.parser import parse_jd

JD = """Join the Platform team. Senior Backend Engineer.
Location: Berlin, Germany. Hybrid.
You will report to the Director of Engineering. Partner with Product and Design. #LI-AB1"""


def test_reports_to_drives_prediction():
    s = parse_jd(JD, "Senior Backend Engineer")
    assert s.reports_to == "Director of Engineering"
    assert s.predicted_manager_title == "Director of Engineering"
    assert s.confidence == "high"


def test_signals_extracted():
    s = parse_jd(JD, "Senior Backend Engineer")
    assert s.team == "Platform"
    assert s.seniority == "senior"
    assert s.function == "Engineering"
    assert s.location.startswith("Berlin")
    assert s.work_mode == "hybrid"
    assert s.recruiter_tags == ["#LI-AB1"]
    assert any("Product" in p for p in s.partners)


def test_heuristic_when_no_reports_to():
    s = parse_jd("Join the Growth team. Marketing work.", "Senior Marketing Specialist")
    assert s.reports_to == ""
    assert "Marketing" in s.predicted_manager_title
    assert s.confidence == "medium"
    assert any("heuristic" in r for r in s.reasoning)


def test_empty_input_does_not_crash():
    s = parse_jd("", "")
    assert s.confidence == "low"


import pytest  # noqa: E402

CASES = [
    # title, jd, function, seniority, team, reports_to
    (
        "Data Analyst, Growth",
        "Join our Growth Analytics team in London (hybrid). Partner with Product Managers. "
        "This role reports into the Head of Data.",
        "Data",
        "mid",
        "Growth Analytics",
        "Head of Data",
    ),
    (
        "Machine Learning Intern",
        "Join our Applied ML team for an internship in Bangalore, India. You will report to the ML "
        "Engineering Manager.",
        "Data",
        "intern",
        "Applied ML",
        "ML Engineering Manager",
    ),
    (
        "Staff Software Engineer, Payments",
        "You will be part of the Payments Infrastructure team. Reporting to: VP of Engineering.",
        "Engineering",
        "staff",
        "Payments Infrastructure",
        "VP of Engineering",
    ),
    (
        "Senior Product Manager",
        "Our Product team is hiring. Reports directly to the Director of Product.",
        "Product",
        "senior",
        "Product",
        "Director of Product",
    ),
    (
        "Account Executive, Enterprise",
        "Join the Enterprise Sales team. Reports to the Regional Sales Director.",
        "Sales",
        "mid",
        "Enterprise Sales",
        "Regional Sales Director",
    ),
]


@pytest.mark.parametrize("title,jd,fn,sen,team,rep", CASES)
def test_varied_jds(title, jd, fn, sen, team, rep):
    s = parse_jd(jd, title)
    assert (s.function, s.seniority, s.team, s.reports_to) == (fn, sen, team, rep)
    assert s.predicted_manager_title == rep


def test_boss_title_in_body_does_not_set_seniority():
    s = parse_jd("Reports to the Regional Sales Director.", "Account Executive")
    assert s.seniority != "director"


def test_noun_reports_is_not_a_reporting_line():
    s = parse_jd("You will prepare reports to share with clients.", "Analyst")
    assert s.reports_to == "" and s.confidence == "low"


def test_html_input_and_junk_input():
    assert parse_jd("<p>Report to the <b>Head of Engineering</b>.</p>", "Engineer").reports_to == (
        "Head of Engineering"
    )
    assert "function unclear" in parse_jd("!!!", "").predicted_manager_title
    parse_jd("word " * 50000, "Engineer")  # must not hang or crash
