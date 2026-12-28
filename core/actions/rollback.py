from typing import Callable


class RollbackManager:
    def __init__(
        self,
        adapter,
        history,
        registry,
        proposal_factory: Callable,
        stage_proposal: Callable,
    ):
        self.adapter = adapter
        self.history = history
        self.registry = registry
        self.proposal_factory = proposal_factory
        self.stage_proposal = stage_proposal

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

        definition = self.registry.get("power_plan.restore")
        parameters = definition.restoration_parameters(original["current_value"])
        target_guid = parameters["target_guid"]
        self.registry.validate_parameters(
            definition.type_id,
            parameters,
        )
        target = next(
            (
                plan for plan in self.adapter.get_power_plans()
                if plan.guid == target_guid
            ),
            None,
        )
        if target is None:
            raise ValueError("The original power plan is no longer installed.")

        proposal = self.proposal_factory(
            current=current,
            target=target,
            reason=f"Restore the power plan changed by action {action_id}.",
            problem="The user requested restoration of a verified power plan change.",
            evidence={"original_action_id": action_id},
            restore_of_action_id=action_id,
        )
        self.stage_proposal(proposal)
        return proposal.to_dict()

    def get_latest_reversible_action(self):
        records = self._verified_records()
        for record in reversed(records):
            if record.get("action_type") != "power_plan.change":
                continue
            if record.get("restore_of_action_id") is not None:
                continue
            action_id = record["action_id"]
            if any(
                candidate.get("restore_of_action_id") == action_id
                for candidate in records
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
        return [
            details
            for item in self.history.get_all()
            if item.get("action") == "WINDOW_ACTION_VERIFIED"
            and isinstance((details := item.get("details")), dict)
            and details.get("verified") is True
        ]
