import base64
import uuid
from pathlib import Path
from typing import Dict, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv(override=True)

from src.dialogue.flow import ConversationState, DialogueManager
from src.llm.responder import ScholarshipResponder
from src.retrieval.search import PackRetriever
from src.voice.stt import SpeechToText
from src.voice.tts import synthesize_speech

app = FastAPI(title="PM-USP CSSS Voice Scholarship Navigator")

STATIC_DIR = Path("app/static")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

dialogue_manager = DialogueManager()
responder = ScholarshipResponder()
stt_engine = SpeechToText()

try:
    retriever: Optional[PackRetriever] = PackRetriever()
except FileNotFoundError:
    retriever = None

SESSIONS: Dict[str, ConversationState] = {}


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    text: str
    language: Optional[str] = None
    include_audio: bool = False


async def _process_turn(
    session_id: Optional[str],
    user_text: str,
    preferred_lang: Optional[str],
    include_audio: bool,
) -> Dict:
    sid = session_id or str(uuid.uuid4())
    state = SESSIONS.setdefault(sid, ConversationState(session_id=sid))

    extracted = responder.extract_turn_info(
        user_text=user_text,
        last_asked_field=state.last_asked_field,
    )
    lang = preferred_lang or extracted.get("language") or state.language
    state.language = lang
    intent = extracted.get("intent", "eligibility_flow")

    if intent == "faq_question" and retriever is not None:
        chunks = retriever.search(user_text, top_k=3)
        reply_text = responder.generate_reply(
            user_text=user_text,
            language=lang,
            retrieved_chunks=chunks,
        )
        payload = {
            "session_id": sid,
            "turn_type": "faq_answer",
            "user_text": user_text,
            "reply_text": reply_text,
            "citations": [c["citation"] for c in chunks],
            "facts": state.facts,
        }
    else:
        step_out = dialogue_manager.step(
            state=state,
            user_text=user_text,
            extracted_facts=extracted.get("facts", {}),
        )
        reply_text = responder.generate_reply(
            user_text=user_text,
            language=lang,
            engine_payload=step_out,
        )
        if step_out.get("privacy_warning"):
            reply_text = f"{step_out['privacy_warning']}\n\n{reply_text}"

        payload = {
            "session_id": sid,
            "user_text": user_text,
            "reply_text": reply_text,
            **step_out,
        }

    if include_audio:
        try:
            mp3_bytes = await synthesize_speech(reply_text, language=lang)
            payload["audio_base64"] = base64.b64encode(mp3_bytes).decode("utf-8")
        except Exception:
            payload["audio_base64"] = None

    return payload


@app.get("/")
def serve_home():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"status": "ok", "message": "API running."}


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    return await _process_turn(req.session_id, req.text, req.language, req.include_audio)


@app.post("/api/voice")
async def voice_endpoint(
    audio: UploadFile = File(...),
    session_id: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
):
    audio_bytes = await audio.read()
    try:
        transcript = stt_engine.transcribe(
            audio_bytes=audio_bytes,
            filename=audio.filename or "recording.webm",
            language=language if language in ("hi", "en") else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return await _process_turn(session_id, transcript, language, include_audio=True)


@app.post("/api/reset")
def reset_session(session_id: str):
    SESSIONS.pop(session_id, None)
    return {"status": "reset", "session_id": session_id}
