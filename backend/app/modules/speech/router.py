"""HTTP router for voice answer transcription."""

from app.api.deps import AuthenticatedUser, get_container, rate_limit_ai
from app.container import Container
from app.domain.errors import ValidationError
from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/speech", tags=["speech"])


class TranscribeResponse(BaseModel):
    """Transcribed audio text response."""

    text: str


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    file: UploadFile = File(...),
    _: AuthenticatedUser = Depends(rate_limit_ai),
    container: Container = Depends(get_container),
) -> TranscribeResponse:
    """Transcribe an uploaded audio recording to text."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise ValidationError("Audio recording is empty")
    mime_type = (file.content_type or "audio/webm").split(";")[0].strip()
    text = await container.speech_to_text.transcribe(audio_bytes, mime_type)
    return TranscribeResponse(text=text)
