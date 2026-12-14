import io
import os
from typing import Optional
from groq import Groq


class SpeechToText:
    def __init__(self, model: str = "whisper-large-v3-turbo"):
        api_key = os.getenv("GROQ_API_KEY")
        self.client = Groq(api_key=api_key) if api_key else None
        self.model = model

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None,
    ) -> str:
        if not self.client:
            raise RuntimeError(
                "GROQ_API_KEY is not set in .env. Use browser speech recognition or add a free Groq key."
            )

        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename

        kwargs = {
            "file": audio_file,
            "model": self.model,
            "response_format": "text",
            "temperature": 0.0,
        }
        if language in ("hi", "en"):
            kwargs["language"] = language

        transcript = self.client.audio.transcriptions.create(**kwargs)
        return str(transcript).strip()
