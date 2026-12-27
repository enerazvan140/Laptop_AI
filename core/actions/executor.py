import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Callable, Protocol
from uuid import uuid4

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
    ):
        self.history = history
        self.experience = experience
        self.snapshot_provider = snapshot_provider
        self.adapter = adapter or WindowsPowerPlanAdapter()
        self.logger = logger
        self._pending: dict[str, ActionProposal] = {}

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
        if not isinstance(target_guid, str):
            raise ValueError("A valid installed power plan identifier is required.")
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
        self._pending[proposal.action_id] = proposal
        self._record_history("WINDOW_ACTION_PROPOSED", proposal.to_dict())
        self._record_experience("proposed", proposal, proposal.to_dict())
        return proposal.to_dict()

    def propose_restore(self, action_id: str):
        original = self._find_reversible_action(action_id)
        if original is None:
            raise ValueError(
                "This action is not available for restoration or was already restored."
            )

        current = self.adapter.get_active_power_plan()
        expected_current = original["desired_value"]["guid"]
        if current.guid != expected_current:
            raise ValueError(
                "Restoration was not proposed because the active power plan "
                "changed after the original action."
            )

        plans = self.adapter.get_power_plans()
        target_guid = original["current_value"]["guid"]
        target = next((plan for plan in plans if plan.guid == target_guid), None)
        if target is None:
            raise ValueError("The original power plan is no longer installed.")

        proposal = self._make_proposal(
            current=current,
            target=target,
            reason=f"Restore the power plan changed by action {action_id}.",
            problem="The user requested restoration of a verified power plan change.",
            evidence={"original_action_id": action_id},
            restore_of_action_id=action_id,
        )
        self._pending[proposal.action_id] = proposal
        self._record_history("WINDOW_ACTION_PROPOSED", proposal.to_dict())
        self._record_experience("proposed", proposal, proposal.to_dict())
        return proposal.to_dict()

    def _make_proposal(
        self,
        current,
        target,
        reason,
        problem,
        evidence,
        restore_of_action_id=None,
    ):
        baseline = self._capture_metrics()
        return ActionProposal(
            action_id=uuid4().hex,
            action_type=(
                "power_plan.restore"
                if restore_of_action_id is not None
                else "power_plan.change"
            ),
            name=(
                "Restore previous Windows power plan"
                if restore_of_action_id is not None
                else "Change active Windows power plan"
            ),
            description=(
                "Reactivate the saved original power plan."
                if restore_of_action_id is not None
                else "Activate one of the power plans currently installed in Windows."
            ),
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
                "administrator_required": False,
                "scope": "Windows active power scheme",
                "note": "Windows policy can still deny this operation.",
            },
            method="Fixed powercfg /setactive call with a validated installed plan GUID.",
            verification_method=(
                "Read the active scheme immediately after applying, then read it "
                "again after a short delay."
            ),
            restoration_method=(
                "After a fresh approval, reactivate the saved original plan and "
                "verify it with the same two reads."
            ),
            expected_benefits=(
                "The selected plan's Windows power/performance policy will be active; "
                "the effect depends on the device, power source, and workload."
            ),
            risks=(
                "The selected plan may change responsiveness, power use, or sleep "
                "behavior. No performance or battery-life improvement is guaranteed."
            ),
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
            record = self._result_record(
                proposal,
                status="refused",
                message="The user declined the proposed Windows change.",
            )
            self._record_history("WINDOW_ACTION_REFUSED", record)
            self._record_experience("refused", proposal, record)
            return record

        self._record_history("WINDOW_ACTION_APPROVED", proposal.to_dict())
        self._record_experience("approved", proposal, proposal.to_dict())

        try:
            current = self.adapter.get_active_power_plan()
            if current.guid != proposal.current_value["guid"]:
                record = self._result_record(
                    proposal,
                    status="stale",
                    message=(
                        "The active power plan changed after approval was requested; "
                        "no setting was modified."
                    ),
                )
                self._record_history("WINDOW_ACTION_FAILED", record)
                self._record_experience("execution", proposal, record)
                return record

            self.adapter.set_active_power_plan(proposal.desired_value["guid"])
            immediate = self.adapter.get_active_power_plan()
            time.sleep(0.2)
            persisted = self.adapter.get_active_power_plan()
            verified = (
                immediate.guid == proposal.desired_value["guid"]
                and persisted.guid == proposal.desired_value["guid"]
            )
            after_metrics = self._capture_metrics()
            comparison = self._compare_metrics(
                proposal.baseline,
                after_metrics,
            )
            record = self._result_record(
                proposal,
                status="verified" if verified else "verification_failed",
                message=(
                    "The active power plan was read back and verified."
                    if verified
                    else "Windows did not retain the requested active power plan."
                ),
                applied=immediate.guid == proposal.desired_value["guid"],
                verified=verified,
                verification_evidence={
                    "immediate_read": immediate.to_dict(),
                    "delayed_read": persisted.to_dict(),
                    "reads_match_desired": verified,
                },
                after_metrics=after_metrics,
                measurement=comparison,
            )
        except (
            OSError,
            RuntimeError,
            ValueError,
            subprocess.SubprocessError,
        ) as error:
            record = self._result_record(
                proposal,
                status="failed",
                message=f"Windows rejected or failed the operation: {error}",
            )

        event = (
            "WINDOW_ACTION_VERIFIED"
            if record["verified"]
            else "WINDOW_ACTION_FAILED"
        )
        self._record_history(event, record)
        self._record_experience("execution", proposal, record)
        return record

    def get_latest_reversible_action(self):
        for record in reversed(self._verified_records()):
            if record.get("action_type") != "power_plan.change":
                continue
            if record.get("restore_of_action_id") is not None:
                continue
            action_id = record["action_id"]
            if any(
                candidate.get("restore_of_action_id") == action_id
                for candidate in self._verified_records()
            ):
                continue
            current = self.adapter.get_active_power_plan()
            if current.guid == record["desired_value"]["guid"]:
                return record
        return None

    def _find_reversible_action(self, action_id):
        if not isinstance(action_id, str):
            return None
        record = next(
            (
                item for item in self._verified_records()
                if item.get("action_id") == action_id
                and item.get("action_type") == "power_plan.change"
                and item.get("restore_of_action_id") is None
            ),
            None,
        )
        if record is None:
            return None
        if any(
            item.get("restore_of_action_id") == action_id
            for item in self._verified_records()
        ):
            return None
        return record

    def _verified_records(self):
        records = []
        for item in self.history.get_all():
            if item.get("action") != "WINDOW_ACTION_VERIFIED":
                continue
            details = item.get("details")
            if isinstance(details, dict) and details.get("verified") is True:
                records.append(details)
        return records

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

    @staticmethod
    def _result_record(
        proposal,
        status,
        message,
        applied=False,
        verified=False,
        verification_evidence=None,
        after_metrics=None,
        measurement=None,
    ):
        return {
            **proposal.to_dict(),
            "status": status,
            "message": message,
            "applied": applied,
            "verified": verified,
            "verification_evidence": verification_evidence or {},
            "after_metrics": after_metrics or {
                "available": False,
                "reason": "The operation did not produce a post-change sample.",
            },
            "measurement": measurement or {
                "improvement_demonstrated": False,
                "interpretation": "No improvement measurement was produced.",
            },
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
