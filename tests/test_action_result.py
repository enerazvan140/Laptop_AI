from dataclasses import asdict, dataclass

from core.actions.action_result import (
    VerificationStatus,
    create_action_result,
)


@dataclass
class Proposal:
    action_id: str = "action-1"
    action_type: str = "power_plan.change"
    current_value: dict | None = None
    desired_value: dict | None = None
    schema_version: int = 1

    def __post_init__(self):
        self.current_value = {"guid": "before"}
        self.desired_value = {"guid": "after"}

    def to_dict(self):
        return asdict(self)


def test_action_result_preserves_legacy_fields_and_separates_outcomes():
    result = create_action_result(
        proposal=Proposal(),
        status="verification_failed",
        message="Windows kept the old value.",
        execution_status="executed",
        verification_status=VerificationStatus.VERIFICATION_FAILED,
        command_executed=True,
        applied=False,
        persistence_verified=False,
        verification_evidence={"reads_match_desired": False},
        errors=("Read-back mismatch.",),
    ).to_dict()

    assert result["schema_version"] == 1
    assert result["result_schema_version"] == 2
    assert result["execution_status"] == "executed"
    assert result["verification_status"] == "verification_failed"
    assert result["command_executed"] is True
    assert result["change_applied"] is False
    assert result["verified"] is False
    assert result["modification_verified"] is False
    assert result["improvement_demonstrated"] is False
    assert result["improvement_status"] == "undemonstrated"
    assert result["errors"] == ["Read-back mismatch."]
