import edge_tts

VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
    "hinglish": "hi-IN-SwaraNeural",
    "en": "en-IN-NeerjaNeural",
}


async def synthesize_speech(text: str, language: str = "en") -> bytes:
    voice = VOICE_MAP.get(language, "en-IN-NeerjaNeural")
    communicate = edge_tts.Communicate(text=text, voice=voice)

    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)
