import os
import subprocess

from core.actions.windows_power import is_valid_power_plan_guid
from core.capabilities.capability_result import (
    CapabilityResult,
    CapabilityStatus,
)


class CapabilityManager:
    def __init__(self, registry, adapter=None, platform_provider=None):
        if registry is None:
            raise ValueError("A registry is required.")
        self.registry = registry
        self.adapter = adapter
        self.platform_provider = (
            platform_provider
            if platform_provider is not None
            else lambda: os.name == "nt"
        )

    def get_capability(self, capability_id):
        definition = self._get_registered_definition(capability_id)
        return self._metadata_result(definition)

    def list_capabilities(self):
        results = []
        for metadata in self.registry.list_actions():
            capability_id = metadata["type_id"]
            definition = self._get_registered_definition(capability_id)
            results.append(self._metadata_result(definition))
        return results

    def check_capability(self, capability_id):
        definition = self._get_registered_definition(capability_id)
        if capability_id == "power_plan.restore":
            platform_result = self._check_platform(
                definition,
                capability_id=capability_id,
            )
            if platform_result is not None:
                if platform_result.status.value == "unknown":
                    return platform_result
                return platform_result
            return CapabilityResult(
                capability_id=capability_id,
                name=definition.name,
                implemented=True,
                status=CapabilityStatus.UNKNOWN,
                reason=(
                    "Restoration cannot be confirmed because no concrete prior "
                    "action and saved initial power-plan state were supplied."
                ),
                permissions=dict(definition.permissions),
                limitations=(
                    "A previous verified change and a still-installed original "
                    "plan are required.",
                    str(definition.limitations),
                ),
                verification_supported=True,
                rollback_supported=True,
                evidence=(),
            )

        if capability_id != "power_plan.change":
            return CapabilityResult(
                capability_id=capability_id,
                name=definition.name,
                implemented=True,
                status=CapabilityStatus.UNKNOWN,
                reason="This registered capability has no implemented read-only detector.",
                permissions=dict(definition.permissions),
                limitations=(str(definition.limitations),),
                verification_supported=bool(definition.verification_method),
                rollback_supported=bool(definition.restoration_method),
                evidence=(),
            )

        platform_result = self._check_platform(
            definition,
            capability_id=capability_id,
        )
        if platform_result is not None:
            return platform_result
        if self.adapter is None:
            return self._unknown_result(
                definition,
                "No Windows adapter is available for capability detection.",
            )

        try:
            plans = self.adapter.get_power_plans()
        except subprocess.TimeoutExpired as error:
            return self._unknown_result(
                definition,
                f"Power-plan detection timed out: {error}",
                evidence={"stage": "get_power_plans", "error": "timeout"},
            )
        except (OSError, subprocess.SubprocessError) as error:
            return self._unknown_result(
                definition,
                f"Power-plan information could not be read: {error}",
                evidence={
                    "stage": "get_power_plans",
                    "error": type(error).__name__,
                },
            )
        except (TypeError, ValueError) as error:
            return self._unknown_result(
                definition,
                f"Power-plan read returned invalid data: {error}",
                evidence={
                    "stage": "get_power_plans",
                    "error": type(error).__name__,
                },
            )

        normalized_plans = self._normalize_plans(plans)
        if normalized_plans is None:
            return self._unknown_result(
                definition,
                "Power-plan list data is missing or invalid.",
                evidence={"stage": "get_power_plans", "error": "invalid_data"},
            )
        if not normalized_plans:
            return self._unknown_result(
                definition,
                "Windows returned no installed power plans.",
                evidence={"stage": "get_power_plans", "error": "no_plans"},
            )

        try:
            active = self.adapter.get_active_power_plan()
        except subprocess.TimeoutExpired as error:
            return self._unknown_result(
                definition,
                f"Active power-plan detection timed out: {error}",
                evidence={"stage": "get_active_power_plan", "error": "timeout"},
            )
        except (OSError, subprocess.SubprocessError) as error:
            return self._unknown_result(
                definition,
                f"The active power plan could not be identified: {error}",
                evidence={
                    "stage": "get_active_power_plan",
                    "error": type(error).__name__,
                },
            )
        except (TypeError, ValueError) as error:
            return self._unknown_result(
                definition,
                f"Active power-plan data is invalid: {error}",
                evidence={
                    "stage": "get_active_power_plan",
                    "error": type(error).__name__,
                },
            )

        active_guid = self._guid_from_plan(active)
        if active_guid is None:
            return self._unknown_result(
                definition,
                "The active power plan could not be identified because "
                "its data contains an invalid GUID.",
                evidence={
                    "stage": "get_active_power_plan",
                    "error": "invalid_active_plan",
                },
            )

        plan_guids = [plan["guid"] for plan in normalized_plans]
        if active_guid not in plan_guids:
            return self._unknown_result(
                definition,
                "The active power plan was not found in the installed-plan list.",
                evidence={
                    "stage": "cross_check",
                    "error": "active_plan_not_in_list",
                    "active_guid": active_guid,
                },
            )

        alternatives = [
            plan for plan in normalized_plans
            if plan["guid"] != active_guid
        ]
        evidence = (
            {
                "stage": "power_plan_check",
                "installed_plan_count": len(normalized_plans),
                "alternative_plan_count": len(alternatives),
                "active_guid": active_guid,
            },
        )
        if alternatives:
            return CapabilityResult(
                capability_id=capability_id,
                name=definition.name,
                implemented=True,
                status=CapabilityStatus.AVAILABLE,
                reason=(
                    "Windows read-only checks found an active plan and at least "
                    "one alternative installed plan."
                ),
                permissions=dict(definition.permissions),
                limitations=(str(definition.limitations),),
                verification_supported=True,
                rollback_supported=True,
                evidence=evidence,
            )

        return CapabilityResult(
            capability_id=capability_id,
            name=definition.name,
            implemented=True,
            status=CapabilityStatus.UNAVAILABLE,
            reason=(
                "Only the active power plan is installed; no alternative can "
                "be selected."
            ),
            permissions=dict(definition.permissions),
            limitations=(str(definition.limitations),),
            verification_supported=True,
            rollback_supported=True,
            evidence=evidence,
        )

    def check_all_capabilities(self):
        results = []
        seen = set()
        for metadata in self.registry.list_actions():
            capability_id = metadata["type_id"]
            if capability_id in seen:
                continue
            seen.add(capability_id)
            results.append(self.check_capability(capability_id))
        return results

    def _get_registered_definition(self, capability_id):
        if not isinstance(capability_id, str) or not capability_id:
            raise ValueError("A valid capability identifier is required.")
        try:
            return self.registry.get(capability_id)
        except ValueError as error:
            raise ValueError(f"Unknown capability: {capability_id}") from error

    def _metadata_result(self, definition):
        return CapabilityResult(
            capability_id=definition.type_id,
            name=definition.name,
            implemented=True,
            status=CapabilityStatus.UNKNOWN,
            reason=(
                "Metadata is registered. Availability has not been checked "
                "because no read-only Windows verification was requested."
            ),
            permissions=dict(definition.permissions),
            limitations=(
                str(definition.limitations),
                "Listing metadata does not execute Windows commands.",
            ),
            verification_supported=bool(definition.verification_method),
            rollback_supported=bool(definition.restoration_method),
            evidence=(),
        )

    def _check_platform(self, definition, capability_id=None):
        capability_id = capability_id or definition.type_id
        try:
            is_windows = self.platform_provider()
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            return CapabilityResult(
                capability_id=capability_id,
                name=definition.name,
                implemented=True,
                status=CapabilityStatus.UNKNOWN,
                reason=f"Platform detection failed: {error}",
                permissions=dict(definition.permissions),
                limitations=(str(definition.limitations),),
                verification_supported=True,
                rollback_supported=(
                    capability_id == "power_plan.restore"
                    or bool(definition.restoration_method)
                ),
                evidence=(
                    {
                        "stage": "platform",
                        "error": type(error).__name__,
                    },
                ),
            )

        if is_windows is True or (
            isinstance(is_windows, str)
            and is_windows.lower() in {"nt", "windows"}
        ):
            return None
        if is_windows is False or (
            isinstance(is_windows, str)
            and is_windows.lower() in {"posix", "linux", "darwin", "non-windows"}
        ):
            return CapabilityResult(
                capability_id=capability_id,
                name=definition.name,
                implemented=True,
                status=CapabilityStatus.UNAVAILABLE,
                reason="Power-plan management is unavailable outside Windows.",
                permissions=dict(definition.permissions),
                limitations=(str(definition.limitations),),
                verification_supported=True,
                rollback_supported=(
                    capability_id == "power_plan.restore"
                    or bool(definition.restoration_method)
                ),
                evidence=({"stage": "platform", "platform": "non-windows"},),
            )
        return CapabilityResult(
            capability_id=capability_id,
            name=definition.name,
            implemented=True,
            status=CapabilityStatus.UNKNOWN,
            reason="Platform detection returned an invalid result.",
            permissions=dict(definition.permissions),
            limitations=(str(definition.limitations),),
            verification_supported=True,
            rollback_supported=(
                capability_id == "power_plan.restore"
                or bool(definition.restoration_method)
            ),
            evidence=(
                {
                    "stage": "platform",
                    "error": "invalid_platform_result",
                },
            ),
        )

    def _unknown_result(self, definition, reason, evidence=None):
        return CapabilityResult(
            capability_id=definition.type_id,
            name=definition.name,
            implemented=True,
            status=CapabilityStatus.UNKNOWN,
            reason=reason,
            permissions=dict(definition.permissions),
            limitations=(str(definition.limitations),),
            verification_supported=True,
            rollback_supported=bool(
                definition.type_id == "power_plan.restore"
                or definition.restoration_method
            ),
            evidence=((evidence,) if isinstance(evidence, dict) else ()),
        )

    @staticmethod
    def _normalize_plans(plans):
        if not isinstance(plans, (list, tuple)):
            return None
        normalized = []
        for plan in plans:
            guid = CapabilityManager._guid_from_plan(plan)
            if guid is None:
                return None
            name = (
                plan.name
                if hasattr(plan, "name")
                else plan.get("name") if isinstance(plan, dict) else None
            )
            if not isinstance(name, str):
                name = guid
            normalized.append({"guid": guid, "name": name})
        return normalized

    @staticmethod
    def _guid_from_plan(plan):
        guid = (
            plan.guid
            if hasattr(plan, "guid")
            else plan.get("guid") if isinstance(plan, dict) else None
        )
        if not is_valid_power_plan_guid(guid):
            return None
        return guid.lower()
