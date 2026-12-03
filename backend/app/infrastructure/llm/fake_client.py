"""Deterministic fake LLM client for tests and local development."""

import json
from collections.abc import Callable

_RESUME_ANALYSIS = {
    "skills": ["Python", "FastAPI", "SQL", "React"],
    "experience_summary": "Engineer experienced in backend APIs and web apps.",
    "projects": ["InterviewIQ Platform", "REST API Service"],
    "education": ["B.Tech Computer Science"],
    "suggested_topics": ["APIs", "Databases", "System Design"],
}
_RESUME_FEEDBACK = {
    "strengths": ["Clear backend engineering skills", "Relevant projects"],
    "gaps": ["Add quantifiable impact metrics"],
    "recommendations": ["Highlight latency or throughput improvements"],
}
_QUESTION_GEN = {
    "text": "Explain how database indexing improves query performance.",
    "topic": "Databases",
    "answer_guidance": "Discuss B-tree structure and read vs write trade-offs.",
}
_EVAL_RESP = {
    "score": 7.5,
    "rationale": "Good structured answer covering core concepts clearly.",
    "criteria_scores": {"clarity": 8.0, "relevance": 7.5, "depth": 7.0, "structure": 7.5},
}


class FakeLLMClient:
    """In-memory LLMClient returning structured JSON responses."""

    def __init__(self, handler: Callable[[str, str], str] | None = None) -> None:
        self._handler = handler
        self.calls: list[tuple[str, str]] = []

    async def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        timeout_s: int = 30,
    ) -> str:
        """Return deterministic JSON based on the prompt type."""
        _ = (max_tokens, timeout_s)
        self.calls.append((system, user))
        if self._handler is not None:
            return self._handler(system, user)
        sys_lower = system.lower()
        if "resume_analysis" in sys_lower:
            return json.dumps(_RESUME_ANALYSIS)
        if "resume_feedback" in sys_lower:
            return json.dumps(_RESUME_FEEDBACK)
        if "question_generation" in sys_lower:
            return json.dumps(_QUESTION_GEN)
        return json.dumps(_EVAL_RESP)
