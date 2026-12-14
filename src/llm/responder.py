import json
import os
import re
from typing import Any, Dict, List, Optional
from google import genai
from google.genai import types
from groq import Groq
from src.llm.prompts import EXTRACTOR_SYSTEM_PROMPT, RESPONDER_SYSTEM_PROMPT


def _parse_yes_no(text: str) -> Optional[bool]:
    t = text.lower().strip()
    if re.search(r"\b(yes|yeah|yep|haan|ha|hanji|bilkul|true|correct)\b", t):
        return True
    if re.search(r"\b(no|nope|nah|nahi|nahin|false|not)\b", t):
        return False
    return None


def deterministic_extract(
    user_text: str,
    last_asked_field: Optional[str] = None,
) -> Dict[str, Any]:
    t = user_text.lower().strip()
    facts: Dict[str, Any] = {}

    is_question = "?" in t or any(
        w in t for w in ["how to", "how do i", "what is", "kaise", "kya hota", "otr", "npci", "faceauth", "nodal"]
    )
    intent = "faq_question" if is_question and not last_asked_field else "eligibility_flow"

    if any(k in t for k in ["fresh", "first year", "1st year", "naya", "new application"]):
        facts["application_type"] = "fresh"
    elif "renew" in t:
        facts["application_type"] = "renewal"

    if "diploma" in t:
        facts["course_type"] = "diploma"
    elif any(k in t for k in ["degree", "b.tech", "btech", "be", "b.sc", "bsc", "b.com", "bcom", "ba", "b.a"]):
        facts["course_type"] = "degree"

    if any(k in t for k in ["b.tech", "btech", "b.e.", "be "]):
        facts["course_category"] = "btech_be"
    elif any(k in t for k in ["bsc", "bcom", "ba", "general", "postgrad", "msc", "mcom", "ma"]):
        facts["course_category"] = "general_ug_pg"

    if "regular" in t:
        facts["course_mode"] = "regular"
    elif any(k in t for k in ["distance", "correspondence", "open university"]):
        facts["course_mode"] = "distance"

    if any(k in t for k in ["1st year", "first year"]):
        facts["is_first_year_regular_graduation"] = True

    if "no drop" in t or "no gap" in t or "without drop" in t:
        facts["took_drop_after_12th"] = False
    elif "drop year" in t or "gap year" in t or "took a drop" in t:
        facts["took_drop_after_12th"] = True

    if "top 20" in t or "80th percentile" in t or "above 80" in t:
        facts["in_board_top_20_percentile_list"] = True

    inc_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs|lpa)", t)
    if inc_match:
        facts["annual_family_income_lakhs"] = float(inc_match.group(1))

    if "no other scholarship" in t:
        facts["receiving_other_scholarship"] = False

    if re.search(r"\bsc\b", t):
        facts["category"] = "SC"
    elif re.search(r"\bst\b", t):
        facts["category"] = "ST"
    elif re.search(r"\bobc\b", t):
        facts["category"] = "OBC"
    elif re.search(r"\bgeneral\b", t):
        facts["category"] = "General"

    yn = _parse_yes_no(t)
    if yn is not None and last_asked_field:
        bool_fields = {
            "in_board_top_20_percentile_list",
            "took_drop_after_12th",
            "is_first_year_regular_graduation",
            "receiving_other_scholarship",
            "received_csss_previously",
            "is_benchmark_disabled",
        }
        if last_asked_field in bool_fields and last_asked_field not in facts:
            facts[last_asked_field] = yn

    num_match = re.search(r"(\d+(?:\.\d+)?)", t)
    if num_match and last_asked_field:
        val = float(num_match.group(1))
        if last_asked_field == "annual_family_income_lakhs" and "annual_family_income_lakhs" not in facts:
            facts["annual_family_income_lakhs"] = val / 100000.0 if val > 1000 else val
        elif last_asked_field == "prev_year_marks_pct":
            facts["prev_year_marks_pct"] = val
        elif last_asked_field == "prev_year_attendance_pct":
            facts["prev_year_attendance_pct"] = val
        elif last_asked_field == "years_already_received":
            facts["years_already_received"] = int(val)

    lang = "hi" if re.search(r"[\u0900-\u097F]", user_text) else "en"
    return {"language": lang, "intent": intent, "facts": facts}


class ScholarshipResponder:
    def __init__(self, model: str = "gemini-2.5-flash"):
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        self.gemini_client = genai.Client(api_key=gemini_key) if gemini_key else None
        self.groq_client = Groq(api_key=groq_key) if groq_key else None
        self.model = model

    def extract_turn_info(
        self,
        user_text: str,
        last_asked_field: Optional[str] = None,
    ) -> Dict[str, Any]:
        baseline = deterministic_extract(user_text, last_asked_field)
        user_prompt = (
            f"Last question asked by assistant was for field: {last_asked_field or 'none'}\n"
            f"Student message: {user_text}"
        )

        # 1. Try Gemini if configured
        if self.gemini_client:
            try:
                response = self.gemini_client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=EXTRACTOR_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        temperature=0.0,
                    ),
                )
                parsed = json.loads(response.text.strip())
                merged = {**baseline["facts"], **parsed.get("facts", {})}
                parsed["facts"] = merged
                return parsed
            except Exception:
                pass

        # 2. Try Groq Llama fallback if Gemini key is unavailable/invalid
        if self.groq_client:
            try:
                chat = self.groq_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": EXTRACTOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.0,
                )
                parsed = json.loads(chat.choices[0].message.content.strip())
                merged = {**baseline["facts"], **parsed.get("facts", {})}
                parsed["facts"] = merged
                return parsed
            except Exception:
                pass

        # 3. Always succeed with deterministic parser
        return baseline

    def _fallback_reply(
        self,
        engine_payload: Optional[Dict[str, Any]] = None,
        retrieved_chunks: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        if engine_payload and engine_payload.get("turn_type") == "ask_question":
            return engine_payload["question"]
        if engine_payload and engine_payload.get("turn_type") == "final_decision":
            status = engine_payload["status"]
            res = engine_payload["result"]
            if status == "eligible":
                docs = ", ".join(d["item"] for d in engine_payload.get("checklist", {}).get("documents", []))
                return f"You appear ELIGIBLE for PM-USP CSSS ({res['mode']}). Keep ready: {docs}."
            if status == "not_eligible":
                reasons = " ".join(f"{f['fail_reason']} [{f['source']}]" for f in res.get("failed", []))
                return f"You are NOT ELIGIBLE: {reasons}"
            notes = " ".join(f"{c['note']} [{c['source']}]" for c in res.get("conflicts", []))
            return (
                f"Eligibility requires official confirmation: {notes} "
                "Please contact MoE Helpdesk (011-20862360 / ns1-scholarship@gov.in)."
            )
        if retrieved_chunks:
            top = retrieved_chunks[0]
            return f"{top['text']} [{top['citation']}]"
        return (
            "I could not find this in the official NSP/CSSS documents. Please contact "
            "your Institute Nodal Officer or MoE Helpdesk (011-20862360 / ns1-scholarship@gov.in)."
        )

    def generate_reply(
        self,
        user_text: str,
        language: str,
        engine_payload: Optional[Dict[str, Any]] = None,
        retrieved_chunks: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        context = {
            "target_language": language,
            "student_message": user_text,
            "engine_decision": engine_payload,
            "official_faq_passages": retrieved_chunks or [],
        }
        prompt_str = f"CONTEXT JSON:\n{json.dumps(context, ensure_ascii=False, indent=2)}"

        if self.gemini_client:
            try:
                response = self.gemini_client.models.generate_content(
                    model=self.model,
                    contents=prompt_str,
                    config=types.GenerateContentConfig(
                        system_instruction=RESPONDER_SYSTEM_PROMPT,
                        temperature=0.1,
                    ),
                )
                if response.text:
                    return response.text.strip()
            except Exception:
                pass

        if self.groq_client:
            try:
                chat = self.groq_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": RESPONDER_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt_str},
                    ],
                    temperature=0.1,
                )
                content = chat.choices[0].message.content
                if content:
                    return content.strip()
            except Exception:
                pass

        return self._fallback_reply(engine_payload, retrieved_chunks)
