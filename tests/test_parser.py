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
