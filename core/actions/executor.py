import subprocess
from dataclasses import asdict, dataclass
from typing import Callable, Protocol
from uuid import uuid4

from core.actions.action_result import (
    VerificationStatus,
    create_action_result,
)
from core.actions.registry import ActionRegistry, create_power_plan_registry
from core.actions.rollback import RollbackManager
from core.actions.verifier import ActionVerifier
from core.actions.windows_power import PowerPlan, WindowsPowerPlanAdapter


class PowerPlanAdapter(Protocol):
    def get_power_plans(self) -> list[PowerPlan]: ...

    def get_active_power_plan(self) -> PowerPlan: ...

    def set_active_power_plan(self, guid: str) -> None: ...


@dataclass(frozen=True)
class ActionProposal:
    action_id: str
    action_type: str
    name: str
    description: str
    problem: str
    evidence: dict
    probable_cause: str
    reason: str
    current_value: dict
    desired_value: dict
    permissions: dict
    method: str
    verification_method: str
    restoration_method: str
    expected_benefits: str
    risks: str
    baseline: dict
    restore_of_action_id: str | None = None
    schema_version: int = 1

    def to_dict(self):
        return asdict(self)


class WindowsActionExecutor:
    def __init__(
        self,
        history,
        experience,
        snapshot_provider: Callable | None = None,
        adapter: PowerPlanAdapter | None = None,
        logger=None,
        registry: ActionRegistry | None = None,
        verifier: ActionVerifier | None = None,
    ):
        self.history = history
        self.experience = experience
        self.snapshot_provider = snapshot_provider
        self.adapter = adapter or WindowsPowerPlanAdapter()
        self.logger = logger
        self.registry = registry or create_power_plan_registry(self.adapter)
        self.verifier = verifier or ActionVerifier()
        self._pending: dict[str, ActionProposal] = {}
        self.rollback_manager = RollbackManager(
            adapter=self.adapter,
            history=self.history,
            registry=self.registry,
            proposal_factory=self._make_proposal,
            stage_proposal=self._stage_proposal,
        )

    def get_power_plans(self):
        return [plan.to_dict() for plan in self.adapter.get_power_plans()]

    def get_active_power_plan(self):
        return self.adapter.get_active_power_plan().to_dict()

    def propose_power_plan(
        self,
        target_guid: str,
        reason: str = "The user requested a power plan change.",
        problem: str = "A power plan change was requested by the user.",
        evidence: dict | None = None,
    ):
        self.registry.validate_parameters(
            "power_plan.change",
            {"target_guid": target_guid},
        )
        target_guid = target_guid.lower()
        plans = self.adapter.get_power_plans()
        target = next(
            (plan for plan in plans if plan.guid == target_guid),
            None,
        )
        if target is None:
            raise ValueError("The selected power plan is not currently installed.")

        current = self.adapter.get_active_power_plan()
        if current.guid == target.guid:
            raise ValueError("The selected power plan is already active.")

        proposal = self._make_proposal(
            current=current,
            target=target,
            reason=reason,
            problem=problem,
            evidence=evidence or {},
        )
        self._stage_proposal(proposal)
        return proposal.to_dict()

    def propose_restore(self, action_id: str):
        return self.rollback_manager.propose_restore(action_id)

    def _stage_proposal(self, proposal):
        self._record_history("WINDOW_ACTION_PROPOSED", proposal.to_dict())
        self._record_experience("proposed", proposal, proposal.to_dict())
        self._pending[proposal.action_id] = proposal

    def _make_proposal(
        self,
        current,
        target,
        reason,
        problem,
        evidence,
        restore_of_action_id=None,
    ):
        action_type = (
            "power_plan.restore"
            if restore_of_action_id is not None
            else "power_plan.change"
        )
        definition = self.registry.get(action_type)
        baseline = self._capture_metrics()
        return ActionProposal(
            action_id=uuid4().hex,
            action_type=definition.type_id,
            name=definition.name,
            description=definition.description,
            problem=problem,
            evidence={
                "active_power_plan": current.to_dict(),
                "requested_power_plan": target.to_dict(),
                **evidence,
            },
            probable_cause=(
                "This is a user-directed settings change; no automatic fault "
                "diagnosis is inferred."
            ),
            reason=reason,
            current_value=current.to_dict(),
            desired_value=target.to_dict(),
            permissions={
                **definition.permissions,
                "note": "Windows policy can still deny this operation.",
            },
            method=definition.method,
            verification_method=definition.verification_method,
            restoration_method=definition.restoration_method,
            expected_benefits=(
                "The selected plan's Windows power/performance policy will be active; "
                "the effect depends on the device, power source, and workload."
            ),
            risks=definition.risks,
            baseline=baseline,
            restore_of_action_id=restore_of_action_id,
        )

    def execute(self, action_id: str, approved: bool):
        if not isinstance(approved, bool):
            raise TypeError("Approval must be an explicit boolean value.")
        proposal = self._pending.pop(action_id, None)
        if proposal is None:
            raise ValueError("The action proposal is unknown or has already been used.")

        if not approved:
            result = create_action_result(
                proposal=proposal,
                status="refused",
                message="The user declined the proposed Windows change.",
                execution_status="not_executed",
            )
            return self._record_result(
                "WINDOW_ACTION_REFUSED",
                proposal,
                result,
                experience_event="refused",
            )

        self._record_history("WINDOW_ACTION_APPROVED", proposal.to_dict())
        self._record_experience("approved", proposal, proposal.to_dict())

        try:
            definition = self.registry.get(proposal.action_type)
            target_guid = proposal.desired_value.get("guid")
            self.registry.validate_parameters(
                proposal.action_type,
                {"target_guid": target_guid},
            )
        except (
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
            subprocess.SubprocessError,
        ) as error:
            result = create_action_result(
                proposal=proposal,
                status="failed",
                message=f"The approved action could not be validated: {error}",
                execution_status="not_executed",
                errors=(str(error),),
            )
            return self._record_result("WINDOW_ACTION_FAILED", proposal, result)

        try:
            current = definition.read_state()
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = create_action_result(
                proposal=proposal,
                status="verification_unavailable",
                message=f"The current Windows state could not be read: {error}",
                execution_status="not_executed",
                verification_status=VerificationStatus.VERIFICATION_UNAVAILABLE,
                verification_evidence={
                    "precondition_read_error": str(error),
                },
                errors=(str(error),),
            )
            return self._record_result("WINDOW_ACTION_FAILED", proposal, result)

        expected_current = proposal.current_value.get("guid")
        if current.get("guid") != expected_current:
            result = create_action_result(
                proposal=proposal,
                status="stale",
                message=(
                    "The active power plan changed after approval was requested; "
                    "no setting was modified."
                ),
                execution_status="not_executed",
                observed_value=current,
                verification_evidence={
                    "precondition_read": current,
                    "matches_approved_initial_value": False,
                },
            )
            return self._record_result("WINDOW_ACTION_FAILED", proposal, result)

        command_executed = False
        execution_error = None
        try:
            definition.execute({"target_guid": target_guid})
            command_executed = True
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            execution_error = str(error)

        verification = self.verifier.verify(
            action_id=proposal.action_id,
            read_value=definition.read_state,
            desired_value=proposal.desired_value,
            compare=definition.verify_value,
        )
        if verification.status == VerificationStatus.PENDING_RECHECK:
            verification = self.verifier.recheck(
                previous=verification,
                action_id=proposal.action_id,
                read_value=definition.read_state,
                delay_seconds=0.2,
                compare=definition.verify_value,
            )

        immediate = next(
            (
                item for item in verification.evidence
                if item.get("stage") == "immediate"
            ),
            {},
        )
        delayed = next(
            (
                item for item in verification.evidence
                if item.get("stage") == "delayed"
            ),
            {},
        )
        verified = verification.verified
        status = verification.status.value
        message = {
            VerificationStatus.VERIFIED: (
                "The requested Windows state was read back immediately and "
                "persisted through the delayed check."
            ),
            VerificationStatus.VERIFICATION_FAILED: (
                "The Windows state did not match the requested value."
            ),
            VerificationStatus.VERIFICATION_UNAVAILABLE: (
                "The operation may have run, but Windows state could not be "
                "verified."
            ),
        }.get(verification.status, "The Windows state remains unverified.")
        if execution_error:
            message += f" The command reported an error: {execution_error}"

        after_metrics = self._capture_metrics()
        measurement = self._compare_metrics(proposal.baseline, after_metrics)
        errors = list(verification.errors)
        if execution_error:
            errors.insert(0, execution_error)
        verification_evidence = {
            "immediate_read": immediate.get("observed_value"),
            "delayed_read": delayed.get("observed_value"),
            "reads_match_desired": verified,
            "evidence": list(verification.evidence),
            "errors": list(verification.errors),
        }
        result = create_action_result(
            proposal=proposal,
            status=status,
            message=message,
            execution_status=(
                "executed" if command_executed else "execution_failed"
            ),
            verification_status=verification.status,
            command_executed=command_executed,
            applied=immediate.get("matches_desired"),
            persistence_verified=verified,
            rollback_available=(
                verified and proposal.action_type == "power_plan.change"
            ),
            observed_value=verification.observed_value,
            verification_evidence=verification_evidence,
            errors=errors,
            after_metrics=after_metrics,
            measurement=measurement,
        )
        event = (
            "WINDOW_ACTION_VERIFIED"
            if verified
            else "WINDOW_ACTION_FAILED"
        )
        return self._record_result(event, proposal, result)

    def get_latest_reversible_action(self):
        return self.rollback_manager.get_latest_reversible_action()

    def _record_result(
        self,
        event,
        proposal,
        action_result,
        experience_event="execution",
    ):
        result = action_result.to_dict()
        persistence_errors = []
        try:
            self._record_history(event, result)
        except (OSError, RuntimeError, ValueError, TypeError, UnicodeError) as error:
            persistence_errors.append(f"History persistence failed: {error}")
            if self.logger is not None:
                self.logger.exception("Could not persist Windows action history")
        try:
            self._record_experience(experience_event, proposal, result)
        except (OSError, RuntimeError, ValueError, TypeError, UnicodeError) as error:
            persistence_errors.append(f"Experience persistence failed: {error}")
            if self.logger is not None:
                self.logger.exception("Could not persist Windows action experience")
        if persistence_errors:
            result["errors"].extend(persistence_errors)
            result["persistence_errors"] = persistence_errors
        return result

    def _capture_metrics(self):
        if self.snapshot_provider is None:
            return {"available": False, "reason": "No system metric provider is configured."}
        try:
            snapshot = self.snapshot_provider()
        except (OSError, RuntimeError, ValueError) as error:
            if self.logger is not None:
                self.logger.exception("Could not collect action measurement snapshot")
            return {"available": False, "reason": str(error)}

        if hasattr(snapshot, "to_dict"):
            snapshot = snapshot.to_dict()
        if not isinstance(snapshot, dict):
            return {"available": False, "reason": "Metric provider returned no snapshot."}

        network = snapshot.get("network")
        network = network if isinstance(network, dict) else {}
        battery = snapshot.get("battery")
        battery = battery if isinstance(battery, dict) else {}
        partitions = snapshot.get("disk_partitions")
        free_bytes = (
            sum(
                item.get("free_bytes", 0)
                for item in partitions
                if isinstance(item, dict)
                and isinstance(item.get("free_bytes"), (int, float))
            )
            if isinstance(partitions, list) and partitions
            else None
        )
        return {
            "available": True,
            "captured_at": str(snapshot.get("timestamp", "")),
            "cpu_percent": snapshot.get("cpu"),
            "ram_percent": snapshot.get("ram"),
            "disk_free_bytes": free_bytes,
            "battery_percent": (
                battery.get("percent")
                if battery.get("available", False)
                else None
            ),
            "download_bytes_per_sec": (
                network.get("download_speed")
                if network.get("traffic_sampled", False)
                else None
            ),
            "upload_bytes_per_sec": (
                network.get("upload_speed")
                if network.get("traffic_sampled", False)
                else None
            ),
            "temperature_celsius": None,
            "energy_watts": None,
            "startup_duration_ms": None,
        }

    @staticmethod
    def _compare_metrics(before, after):
        comparable = (
            "cpu_percent",
            "ram_percent",
            "disk_free_bytes",
            "battery_percent",
            "download_bytes_per_sec",
            "upload_bytes_per_sec",
        )
        deltas = {}
        if before.get("available") and after.get("available"):
            for name in comparable:
                old_value = before.get(name)
                new_value = after.get(name)
                if (
                    isinstance(old_value, (int, float))
                    and isinstance(new_value, (int, float))
                ):
                    deltas[name] = new_value - old_value

        return {
            "before": before,
            "after": after,
            "observed_deltas": deltas,
            "improvement_demonstrated": False,
            "interpretation": (
                "These are single-sample observations; they do not demonstrate "
                "that the power-plan change caused an improvement."
            ),
        }

    def _record_history(self, action, details):
        self.history.add(action=action, details=details)

    def _record_experience(self, event_type, proposal, details):
        self.experience.record(
            issue=proposal.problem,
            action=proposal.action_type,
            success=details.get("verified", False),
            event_type=event_type,
            metadata=details,
        )
