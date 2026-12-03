"""Validation rules for AI-generated interview questions."""

from app.domain.errors import InvalidAIResponse
from app.domain.ports.question_generator import GeneratedQuestion


def validate_generated_question(
    q: GeneratedQuestion,
    exclude_texts: tuple[str, ...] = (),
) -> GeneratedQuestion:
    """Validate non-empty, length, format, and non-duplication of an AI question."""
    text = q.text.strip()
    topic = q.topic.strip()
    if len(text) < 15 or len(text) > 1000:
        raise InvalidAIResponse("Generated question length out of bounds")
    if not topic:
        raise InvalidAIResponse("Generated question missing topic")
    normalized_existing = {t.strip().lower() for t in exclude_texts}
    if text.lower() in normalized_existing:
        raise InvalidAIResponse("Generated question duplicates an existing question")
    return GeneratedQuestion(text=text, topic=topic, answer_guidance=q.answer_guidance)
