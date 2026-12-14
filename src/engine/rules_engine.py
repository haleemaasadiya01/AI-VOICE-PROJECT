from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

DEFAULT_RULES_PATH = Path("rules/rules.yaml")


def load_rules(path: Path = DEFAULT_RULES_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _compare(actual: Any, operator: str, expected: Any) -> bool:
    if operator == "eq":
        return actual == expected
    if operator == "ne":
        return actual != expected
    if operator == "lt":
        return actual < expected
    if operator == "lte":
        return actual <= expected
    if operator == "gt":
        return actual > expected
    if operator == "gte":
        return actual >= expected
    raise ValueError(f"Unsupported operator: {operator}")


def check_eligibility(
    facts: Dict[str, Any],
    rules: Optional[Dict[str, Any]] = None,
    mode: str = "fresh",
) -> Dict[str, Any]:
    data = rules if isinstance(rules, dict) else load_rules()
    section = "renewal_eligibility" if mode == "renewal" else "fresh_eligibility"
    rule_list = data.get(section, [])
    fact_questions = data.get("fact_questions", {})

    passed: List[Dict[str, Any]] = []
    failed: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []

    for rule in rule_list:
        field = rule["field"]
        dep = rule.get("depends_on")

        if dep and dep not in facts:
            missing.append({
                "id": rule["id"],
                "field": dep,
                "ask": fact_questions.get(dep, f"Please specify {dep}."),
            })
            continue

        if field not in facts or facts[field] is None:
            missing.append({
                "id": rule["id"],
                "field": field,
                "ask": rule["ask"],
            })
            continue

        target_val = rule.get("value")
        if dep:
            course_val = facts[dep]
            target_val = rule.get("value_by_course", {}).get(course_val, "unsure")
            if target_val == "unsure":
                conflicts.append({
                    "id": rule["id"],
                    "field": field,
                    "note": f"Duration rule for '{course_val}' requires official confirmation.",
                    "source": rule["source"],
                })
                continue

        ok = _compare(facts[field], rule["operator"], target_val)
        if ok:
            passed.append({"id": rule["id"], "field": field, "source": rule["source"]})
        else:
            conflict_cfg = rule.get("conflict")
            if conflict_cfg and conflict_cfg.get("on_true") == "unsure_and_escalate":
                conflicts.append({
                    "id": rule["id"],
                    "field": field,
                    "note": conflict_cfg["note"],
                    "source": f"{rule['source']} vs {conflict_cfg['source']}",
                })
            else:
                failed.append({
                    "id": rule["id"],
                    "field": field,
                    "fail_reason": rule["fail_reason"],
                    "source": rule["source"],
                })

    if failed:
        status = "not_eligible"
    elif missing or conflicts:
        status = "unsure"
    else:
        status = "eligible"

    return {
        "status": status,
        "mode": mode,
        "passed": passed,
        "failed": failed,
        "missing": missing,
        "conflicts": conflicts,
    }


def build_checklist(
    facts: Dict[str, Any],
    rules: Optional[Dict[str, Any]] = None,
    mode: str = "fresh",
) -> Dict[str, Any]:
    data = rules if isinstance(rules, dict) else load_rules()
    chk_cfg = data.get("document_checklists", {})
    items = chk_cfg.get("renewal" if mode == "renewal" else "fresh", [])

    docs: List[Dict[str, Any]] = []
    unresolved: List[str] = []

    for entry in items:
        if entry.get("mandatory"):
            docs.append({"item": entry["item"], "source": entry["source"]})
            continue

        cond = entry.get("condition", {})
        c_field = cond.get("field")
        if c_field not in facts or facts[c_field] is None:
            unresolved.append(c_field)
            continue

        val = facts[c_field]
        if "in" in cond and val in cond["in"]:
            docs.append({"item": entry["item"], "source": entry["source"]})
        elif "eq" in cond and val == cond["eq"]:
            docs.append({"item": entry["item"], "source": entry["source"]})

    return {
        "note": chk_cfg.get("note", ""),
        "note_source": chk_cfg.get("note_source", ""),
        "documents": docs,
        "unresolved_fields": unresolved,
    }
