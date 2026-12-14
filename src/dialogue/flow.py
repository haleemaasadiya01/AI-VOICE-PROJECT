from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from src.engine.rules_engine import load_rules, build_checklist
from src.engine.missing_facts import get_next_question
from src.safety.guardrails import sanitize_user_input, filter_sensitive_facts


@dataclass
class ConversationState:
    session_id: str
    language: str = "en"
    facts: Dict[str, Any] = field(default_factory=dict)
    last_asked_field: Optional[str] = None
    history: List[Dict[str, str]] = field(default_factory=list)


class DialogueManager:
    def __init__(self, rules: Optional[Any] = None):
        self.rules = rules if isinstance(rules, dict) else load_rules()

    def step(
        self,
        state: ConversationState,
        user_text: str,
        extracted_facts: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        cleaned_text, warned, warning_msg = sanitize_user_input(user_text)
        state.history.append({"role": "user", "text": cleaned_text})

        if extracted_facts:
            safe_facts = filter_sensitive_facts(extracted_facts, self.rules)
            state.facts.update(safe_facts)

        decision = get_next_question(state.facts, self.rules)

        if not decision["done"]:
            state.last_asked_field = decision["field"]
            return {
                "turn_type": "ask_question",
                "privacy_warning": warning_msg if warned else None,
                "field": decision["field"],
                "question": decision["question"],
                "facts": state.facts,
            }

        state.last_asked_field = None
        result = decision["result"]
        mode = state.facts.get("application_type", "fresh")

        payload: Dict[str, Any] = {
            "turn_type": "final_decision",
            "privacy_warning": warning_msg if warned else None,
            "status": result["status"],
            "result": result,
            "facts": state.facts,
        }

        if result["status"] == "eligible":
            payload["checklist"] = build_checklist(state.facts, self.rules, mode=mode)
            payload["prerequisites"] = self.rules.get("prerequisites", [])
        elif result["status"] == "unsure":
            payload["escalation"] = self.rules.get("scheme_meta", {}).get(
                "escalation_contact",
                {
                    "office": "Scholarship Division, Department of Higher Education, Ministry of Education",
                    "phone": "011-20862360",
                    "email": "ns1-scholarship@gov.in",
                },
            )

        return payload
