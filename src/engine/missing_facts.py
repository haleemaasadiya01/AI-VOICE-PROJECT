from typing import Any, Dict
from src.engine.rules_engine import check_eligibility, build_checklist


def get_next_question(facts: Dict[str, Any], rules: Dict[str, Any]) -> Dict[str, Any]:
    mode = facts.get("application_type")
    if mode not in ("fresh", "renewal"):
        return {
            "done": False,
            "field": "application_type",
            "question": "Are you applying for a fresh scholarship in your first year, or renewing an existing PM-USP CSSS scholarship?",
        }

    result = check_eligibility(facts, rules, mode=mode)

    if result["status"] == "not_eligible":
        return {"done": True, "field": None, "question": None, "result": result}

    if result["missing"]:
        first_missing = result["missing"][0]
        return {
            "done": False,
            "field": first_missing["field"],
            "question": first_missing["ask"],
        }

    if result["status"] == "eligible":
        checklist = build_checklist(facts, rules, mode=mode)
        if checklist["unresolved_fields"]:
            next_field = checklist["unresolved_fields"][0]
            q_map = rules.get("fact_questions", {}) if isinstance(rules, dict) else {}
            question = q_map.get(next_field, f"Please provide your {next_field}.")
            return {
                "done": False,
                "field": next_field,
                "question": question,
            }

    return {"done": True, "field": None, "question": None, "result": result}
