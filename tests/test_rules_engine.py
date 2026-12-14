import copy
from src.engine.rules_engine import load_rules, check_eligibility, build_checklist

DATA = load_rules()

FRESH_OK = {
    "in_board_top_20_percentile_list": True,
    "course_mode": "regular",
    "course_type": "degree",
    "took_drop_after_12th": False,
    "is_first_year_regular_graduation": True,
    "annual_family_income_lakhs": 3.0,
    "receiving_other_scholarship": False,
}

RENEWAL_OK = {
    "received_csss_previously": True,
    "course_category": "btech_be",
    "years_already_received": 2,
    "prev_year_marks_pct": 60.0,
    "prev_year_attendance_pct": 80.0,
    "receiving_other_scholarship": False,
}


def facts_with(base, **changes):
    f = copy.deepcopy(base)
    f.update(changes)
    return f


def ids(items):
    return [i["id"] for i in items]


def test_fresh_eligible():
    r = check_eligibility(FRESH_OK, DATA)
    assert r["status"] == "eligible"


def test_income_too_high():
    r = check_eligibility(facts_with(FRESH_OK, annual_family_income_lakhs=6.0), DATA)
    assert r["status"] == "not_eligible"
    assert "FRESH_06_INCOME_LIMIT" in ids(r["failed"])


def test_income_exactly_limit():
    r = check_eligibility(facts_with(FRESH_OK, annual_family_income_lakhs=4.5), DATA)
    assert r["status"] == "eligible"


def test_missing_income():
    facts = copy.deepcopy(FRESH_OK)
    del facts["annual_family_income_lakhs"]
    r = check_eligibility(facts, DATA)
    assert r["status"] == "unsure"
    assert "FRESH_06_INCOME_LIMIT" in ids(r["missing"])


def test_other_scholarship_is_conflict_not_failure():
    r = check_eligibility(facts_with(FRESH_OK, receiving_other_scholarship=True), DATA)
    assert r["status"] == "unsure"
    assert "FRESH_07_NO_OTHER_SCHOLARSHIP" in ids(r["conflicts"])
    assert r["failed"] == []


def test_diploma_not_eligible():
    r = check_eligibility(facts_with(FRESH_OK, course_type="diploma"), DATA)
    assert r["status"] == "not_eligible"
    assert "FRESH_03_NO_DIPLOMA" in ids(r["failed"])


def test_hard_failure_beats_conflict():
    facts = facts_with(FRESH_OK, annual_family_income_lakhs=6.0, receiving_other_scholarship=True)
    r = check_eligibility(facts, DATA)
    assert r["status"] == "not_eligible"


def test_renewal_eligible():
    r = check_eligibility(RENEWAL_OK, DATA, mode="renewal")
    assert r["status"] == "eligible"


def test_renewal_btech_four_years_done():
    r = check_eligibility(facts_with(RENEWAL_OK, years_already_received=4), DATA, mode="renewal")
    assert r["status"] == "not_eligible"
    assert "REN_02_DURATION_LIMIT" in ids(r["failed"])


def test_renewal_low_attendance():
    r = check_eligibility(facts_with(RENEWAL_OK, prev_year_attendance_pct=70.0), DATA, mode="renewal")
    assert r["status"] == "not_eligible"
    assert "REN_04_MIN_ATTENDANCE" in ids(r["failed"])


def test_renewal_other_technical_is_unsure():
    r = check_eligibility(facts_with(RENEWAL_OK, course_category="other_technical"), DATA, mode="renewal")
    assert r["status"] == "unsure"
    assert "REN_02_DURATION_LIMIT" in ids(r["conflicts"])


def test_renewal_course_missing_asks_course_question():
    facts = copy.deepcopy(RENEWAL_OK)
    del facts["course_category"]
    r = check_eligibility(facts, DATA, mode="renewal")
    assert r["status"] == "unsure"
    assert any(m["field"] == "course_category" for m in r["missing"])


def test_checklist_sc_student_gets_category_certificate():
    c = build_checklist(facts_with(FRESH_OK, category="SC", is_benchmark_disabled=False), DATA)
    names = [d["item"] for d in c["documents"]]
    assert "Category / caste certificate" in names
    assert "Disability certificate" not in names


def test_checklist_unknown_category_is_unresolved():
    c = build_checklist(FRESH_OK, DATA)
    assert "category" in c["unresolved_fields"]
