from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    VERIFICATION_FAILED = "verification_failed"
    VERIFICATION_UNAVAILABLE = "verification_unavailable"
    PENDING_RECHECK = "pending_recheck"
    NOT_CHECKED = "not_checked"


@dataclass(frozen=True)
class ActionResult:
    action_id: str
    operation_type: str
    executed_at: str
    initial_value: dict | None
    requested_value: dict | None
    observed_value: dict | None
    execution_status: str
    verification_status: VerificationStatus
    command_executed: bool
    change_applied: bool | None
    persistence_verified: bool
    rollback_available: bool
    status: str
    message: str
    verification_evidence: dict = field(default_factory=dict)
    errors: tuple[str, ...] = ()
    after_metrics: dict = field(default_factory=dict)
    measurement: dict = field(default_factory=dict)
    legacy_data: dict = field(default_factory=dict)
    result_schema_version: int = 2

    @property
    def verified(self):
        return self.verification_status == VerificationStatus.VERIFIED

    def to_dict(self):
        result = dict(self.legacy_data)
        result.update({
            "action_id": self.action_id,
            "action_type": self.operation_type,
            "operation_type": self.operation_type,
            "executed_at": self.executed_at,
            "initial_value": self.initial_value,
            "requested_value": self.requested_value,
            "observed_value": self.observed_value,
            "execution_status": self.execution_status,
            "verification_status": self.verification_status.value,
            "command_executed": self.command_executed,
            "applied": self.change_applied,
            "change_applied": self.change_applied,
            "verified": self.verified,
            "modification_verified": self.verified,
            "persistence_verified": self.persistence_verified,
            "rollback_available": self.rollback_available,
            "status": self.status,
            "message": self.message,
            "verification_evidence": self.verification_evidence,
            "errors": list(self.errors),
            "after_metrics": self.after_metrics,
            "measurement": self.measurement,
            "improvement_demonstrated": (
                self.measurement.get("improvement_demonstrated") is True
            ),
            "improvement_status": (
                "measured"
                if self.measurement.get("improvement_demonstrated") is True
                else "undemonstrated"
            ),
            "result_schema_version": self.result_schema_version,
        })
        return result


def create_action_result(
    *,
    proposal,
    status,
    message,
    execution_status,
    verification_status=VerificationStatus.NOT_CHECKED,
    command_executed=False,
    applied: bool | None = False,
    persistence_verified=False,
    rollback_available=False,
    observed_value=None,
    verification_evidence=None,
    errors=(),
    after_metrics=None,
    measurement=None,
):
    return ActionResult(
        action_id=proposal.action_id,
        operation_type=proposal.action_type,
        executed_at=datetime.now().astimezone().isoformat(),
        initial_value=proposal.current_value,
        requested_value=proposal.desired_value,
        observed_value=observed_value,
        execution_status=execution_status,
        verification_status=verification_status,
        command_executed=command_executed,
        change_applied=applied,
        persistence_verified=persistence_verified,
        rollback_available=rollback_available,
        status=status,
        message=message,
        verification_evidence=verification_evidence or {},
        errors=tuple(errors),
        after_metrics=after_metrics or {
            "available": False,
            "reason": "The operation did not produce a post-change sample.",
        },
        measurement=measurement or {
            "improvement_demonstrated": False,
            "interpretation": "No improvement measurement was produced.",
        },
        legacy_data=asdict(proposal),
    )
