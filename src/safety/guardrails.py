import re
from typing import Any, Dict, Tuple

NEVER_COLLECT_FIELDS = {"aadhaar_number", "otp", "bank_account_number"}


def sanitize_user_input(text: str) -> Tuple[str, bool, str]:
    cleaned = text
    triggered = False

    aadhaar_pattern = r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"
    if re.search(aadhaar_pattern, cleaned):
        cleaned = re.sub(aadhaar_pattern, "[REDACTED_AADHAAR]", cleaned)
        triggered = True

    otp_pattern = r"(?i)\b(otp|one[\s-]?time[\s-]?password)\s*(is|:|-)?\s*\d{4,8}\b"
    if re.search(otp_pattern, cleaned):
        cleaned = re.sub(otp_pattern, "[REDACTED_OTP]", cleaned)
        triggered = True

    bank_pattern = r"\b\d{9,18}\b"
    if re.search(bank_pattern, cleaned):
        cleaned = re.sub(bank_pattern, "[REDACTED_ACCOUNT]", cleaned)
        triggered = True

    warning = (
        "Privacy notice: Please do not share your Aadhaar number, OTP, or bank account "
        "number. I never need those details to check your scholarship eligibility."
        if triggered
        else ""
    )
    return cleaned, triggered, warning


def filter_sensitive_facts(facts: Dict[str, Any], rules: Any = None) -> Dict[str, Any]:
    blocked = set(NEVER_COLLECT_FIELDS)
    if isinstance(rules, dict):
        blocked.update(
            rules.get("scheme_meta", {})
            .get("privacy_guardrails", {})
            .get("never_collect", [])
        )
    return {k: v for k, v in facts.items() if k not in blocked}
