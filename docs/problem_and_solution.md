# Problem & Solution

## Problem
First-generation college students applying for the PM-USP CSSS scholarship on NSP often get rejected due to subtle eligibility traps (drop-year disqualification, diploma exclusion, Aadhaar-marksheet name mismatches, inactive AISHE status, or unseeded NPCI bank accounts) and struggle with dense English PDFs.

## Solution
1. **Deterministic Gatekeeper**: `rules.yaml` encodes every Fresh and Renewal rule with exact FAQ citations. The LLM never decides eligibility; it only extracts structured facts from Hindi, Hinglish, or English input, backed by deterministic regex/keyword slot parsing.
2. **Conflict Escalation**: Conflicting rules (such as holding another scholarship under `student_FAQ.pdf` Q3 vs `FAQ_DOHE_CSSS.pdf` Q1) trigger an `unsure` escalation to the Ministry of Education helpdesk (`011-20862360` / `ns1-scholarship@gov.in`).
3. **One Question Per Turn**: `missing_facts.py` and `flow.py` ask one targeted question per turn and stop early on hard disqualifiers.
