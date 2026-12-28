from dataclasses import asdict, dataclass, field
from datetime import datetime
from uuid import uuid4


@dataclass(frozen=True)
class InvestigationResult:
    investigation_id: str
    issue_code: str
    category: str
    investigated_at: str
    analyzed_data: dict = field(default_factory=dict)
    evidence: list[dict] = field(default_factory=list)
    possible_causes: list[dict] = field(default_factory=list)
    probable_cause: dict | None = None
    confidence: str = "low"
    missing_data: list[str] = field(default_factory=list)
    recommended_checks: list[str] = field(default_factory=list)
    possible_solutions: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    status: str = "insufficient_data"
    explanation: str = ""

    @classmethod
    def create(
        cls,
        issue_code,
        category,
        *,
        analyzed_data=None,
        evidence=None,
        possible_causes=None,
        probable_cause=None,
        confidence="low",
        missing_data=None,
        recommended_checks=None,
        possible_solutions=None,
        risks=None,
        status="insufficient_data",
        explanation="",
    ):
        if status not in {"completed", "inconclusive", "insufficient_data", "failed"}:
            raise ValueError(f"Unknown investigation status: {status}")
        if confidence not in {"low", "medium", "high"}:
            raise ValueError(f"Unknown confidence level: {confidence}")
        if not isinstance(issue_code, str) or not issue_code:
            raise ValueError("A valid issue code is required.")
        return cls(
            investigation_id=uuid4().hex,
            issue_code=issue_code,
            category=category,
            investigated_at=datetime.now().astimezone().isoformat(),
            analyzed_data=analyzed_data or {},
            evidence=evidence or [],
            possible_causes=possible_causes or [],
            probable_cause=probable_cause,
            confidence=confidence,
            missing_data=missing_data or [],
            recommended_checks=recommended_checks or [],
            possible_solutions=possible_solutions or [],
            risks=risks or [],
            status=status,
            explanation=explanation,
        )

    def to_dict(self):
        return asdict(self)
