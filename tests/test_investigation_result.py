import pytest

from core.investigation.investigation_result import InvestigationResult


def test_investigation_result_requires_valid_status_and_confidence():
    result = InvestigationResult.create(
        issue_code="HIGH_CPU",
        category="cpu",
        evidence=[{"type": "current_cpu", "statement": "CPU is 90%.", "supports": "problem_present"}],
        confidence="medium",
        status="completed",
        explanation="Multiple CPU signals were considered.",
    )

    assert result.investigation_id
    assert result.issue_code == "HIGH_CPU"
    assert result.status == "completed"
    assert result.confidence == "medium"
    assert result.to_dict()["investigation_id"] == result.investigation_id

    with pytest.raises(ValueError, match="Unknown investigation status"):
        InvestigationResult.create(
            issue_code="HIGH_CPU",
            category="cpu",
            status="done",
        )

    with pytest.raises(ValueError, match="Unknown confidence level"):
        InvestigationResult.create(
            issue_code="HIGH_CPU",
            category="cpu",
            confidence="certain",
        )
