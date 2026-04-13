"""
Audio router — /api/audio/*.

Handles voice message uploads (Whisper STT) and
text-to-speech generation (OpenAI TTS).
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/upload")
async def upload_audio():
    """
    Upload a student voice message for STT transcription.
    Accepts multipart file upload (wav, mp3, ogg, webm).
    Returns: transcription text, Whisper confidence, word-level confidences.
    """
    return {"message": "audio upload endpoint — implementation pending"}


@router.get("/tts/{message_id}")
async def get_tts_audio(message_id: str):
    """
    Generate or stream TTS audio for an AI assistant message.
    Returns: audio file stream (mp3).
    """
    return {"message": "tts endpoint — implementation pending"}
