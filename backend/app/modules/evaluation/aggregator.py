"""Score aggregation and topic strength/weakness analysis."""

from collections import defaultdict
from dataclasses import dataclass

from app.domain.entities import Evaluation, SessionQuestion
from app.domain.enums import EvaluationStatus


@dataclass(frozen=True)
class TopicScoreSummary:
    """Aggregated score metrics for a single topic."""

    topic: str
    average_score: float
    question_count: int


@dataclass(frozen=True)
class SessionAggregation:
    """Aggregated evaluation summary for an interview session."""

    overall_score: float | None
    has_pending: bool
    topic_summaries: tuple[TopicScoreSummary, ...]
    strong_topics: tuple[str, ...]
    weak_topics: tuple[str, ...]


def aggregate_session_evaluations(
    questions: list[SessionQuestion],
    answer_to_sq: dict[str, str],
    evaluations: list[Evaluation],
    thresholds: tuple[float, float] = (7.0, 5.0),
) -> SessionAggregation:
    """Compute overall mean score, pending flag, and strong/weak topics."""
    strong_min, weak_max = thresholds
    sq_topic = {str(q.id): q.topic for q in questions}
    has_pending = any(e.status == EvaluationStatus.PENDING for e in evaluations)
    completed = [
        e for e in evaluations if e.status == EvaluationStatus.COMPLETED and e.score is not None
    ]
    scores = [e.score for e in completed if e.score is not None]
    overall = round(sum(scores) / len(scores), 2) if scores else None
    by_topic: dict[str, list[float]] = defaultdict(list)
    for ev in completed:
        sq_id = answer_to_sq.get(str(ev.answer_id))
        if sq_id and sq_id in sq_topic and ev.score is not None:
            by_topic[sq_topic[sq_id]].append(ev.score)
    summaries = tuple(
        TopicScoreSummary(t, round(sum(v) / len(v), 2), len(v)) for t, v in sorted(by_topic.items())
    )
    return SessionAggregation(
        overall_score=overall,
        has_pending=has_pending,
        topic_summaries=summaries,
        strong_topics=tuple(s.topic for s in summaries if s.average_score >= strong_min),
        weak_topics=tuple(s.topic for s in summaries if s.average_score <= weak_max),
    )
