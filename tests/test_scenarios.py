from fastapi.testclient import TestClient
from src.dialogue.flow import ConversationState, DialogueManager
from src.safety.guardrails import sanitize_user_input, filter_sensitive_facts
from src.api.main import app


def test_privacy_guardrails_redact_aadhaar_and_otp():
    raw = "My aadhaar is 1234 5678 9012 and OTP is 482910"
    cleaned, warned, msg = sanitize_user_input(raw)
    assert warned is True
    assert "1234 5678 9012" not in cleaned
    assert "482910" not in cleaned
    assert "Aadhaar" in msg

    filtered = filter_sensitive_facts({"aadhaar_number": "123456789012", "course_mode": "regular"})
    assert "aadhaar_number" not in filtered
    assert filtered["course_mode"] == "regular"


def test_dialogue_one_question_per_turn_and_early_exit():
    dm = DialogueManager()
    state = ConversationState(session_id="s1")

    t1 = dm.step(state, "Hi, I want to check eligibility")
    assert t1["turn_type"] == "ask_question"
    assert t1["field"] == "application_type"

    t2 = dm.step(state, "Fresh application", {"application_type": "fresh"})
    assert t2["turn_type"] == "ask_question"
    assert t2["field"] == "in_board_top_20_percentile_list"

    t3 = dm.step(state, "I am doing a diploma", {"course_type": "diploma"})
    assert t3["turn_type"] == "final_decision"
    assert t3["status"] == "not_eligible"


def test_full_fresh_eligible_flow_resolves_checklist():
    dm = DialogueManager()
    state = ConversationState(session_id="s2")

    out = dm.step(
        state,
        "1st year regular degree, top 20 percentile, no drop, income 2.8 lakh, no other scholarship",
        {
            "application_type": "fresh",
            "in_board_top_20_percentile_list": True,
            "course_mode": "regular",
            "course_type": "degree",
            "took_drop_after_12th": False,
            "is_first_year_regular_graduation": True,
            "annual_family_income_lakhs": 2.8,
            "receiving_other_scholarship": False,
        },
    )
    assert out["turn_type"] == "ask_question"
    assert out["field"] == "category"

    out2 = dm.step(state, "OBC", {"category": "OBC"})
    assert out2["turn_type"] == "ask_question"
    assert out2["field"] == "is_benchmark_disabled"

    final = dm.step(state, "No disability", {"is_benchmark_disabled": False})
    assert final["turn_type"] == "final_decision"
    assert final["status"] == "eligible"
    doc_names = [d["item"] for d in final["checklist"]["documents"]]
    assert "Category / caste certificate" in doc_names
    assert "Disability certificate" not in doc_names


def test_api_chat_progresses_without_getting_stuck():
    client = TestClient(app)
    res1 = client.post("/api/chat", json={"text": "applying for fresh scholarship", "include_audio": False})
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["turn_type"] == "ask_question"
    assert body1["field"] == "in_board_top_20_percentile_list"

    rst = client.post(f"/api/reset?session_id={body1['session_id']}")
    assert rst.status_code == 200
    assert rst.json()["status"] == "reset"
