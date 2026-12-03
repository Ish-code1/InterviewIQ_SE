"""Builds actionable recommendations from session aggregation."""

from datetime import datetime
from uuid import UUID, uuid4

from app.domain.entities import Recommendation
from app.modules.evaluation.aggregator import SessionAggregation


def build_recommendations(
    session_id: UUID,
    aggregation: SessionAggregation,
    now: datetime,
) -> list[Recommendation]:
    """Generate at least one recommendation per weak topic."""
    recs: list[Recommendation] = []
    for idx, topic in enumerate(aggregation.weak_topics, start=1):
        recs.append(
            Recommendation(
                id=uuid4(),
                session_id=session_id,
                topic=topic,
                text=(
                    f"Review core concepts and practice structured answers in {topic} "
                    f"to raise your score above the target threshold."
                ),
                priority=idx,
                created_at=now,
            )
        )
    if not recs and aggregation.overall_score is not None:
        recs.append(
            Recommendation(
                id=uuid4(),
                session_id=session_id,
                topic="General",
                text="Strong overall performance. Try Hard difficulty or Mixed sessions next.",
                priority=1,
                created_at=now,
            )
        )
    return recs
