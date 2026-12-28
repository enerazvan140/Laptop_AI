from dataclasses import dataclass
from typing import Callable

from core.actions.windows_power import is_valid_power_plan_guid


@dataclass(frozen=True)
class ActionDefinition:
    type_id: str
    name: str
    description: str
    parameters: dict
    permissions: dict
    read_state: Callable[[], dict]
    execute: Callable[[dict], None]
    verify_value: Callable[[object, object], bool]
    validate_parameters: Callable[[dict], None]
    restoration_parameters: Callable[[dict], dict]
    risks: str
    limitations: str
    method: str
    verification_method: str
    restoration_method: str


class ActionRegistry:
    def __init__(self):
        self._actions: dict[str, ActionDefinition] = {}

    def register(self, definition: ActionDefinition):
        if not isinstance(definition, ActionDefinition):
            raise TypeError("Only validated ActionDefinition instances may be registered.")
        if not definition.type_id or definition.type_id in self._actions:
            raise ValueError("Action type identifiers must be non-empty and unique.")
        self._actions[definition.type_id] = definition

    def get(self, type_id: str):
        try:
            return self._actions[type_id]
        except KeyError as error:
            raise ValueError(f"Windows action type is not registered: {type_id}") from error

    def validate_parameters(self, type_id: str, parameters: dict):
        definition = self.get(type_id)
        if not isinstance(parameters, dict):
            raise ValueError("Action parameters must be an object.")
        if set(parameters) != set(definition.parameters):
            raise ValueError("Action parameters do not match the registered schema.")
        definition.validate_parameters(parameters)

    def list_actions(self):
        return [
            {
                "type_id": item.type_id,
                "name": item.name,
                "description": item.description,
                "parameters": dict(item.parameters),
                "permissions": dict(item.permissions),
                "risks": item.risks,
                "limitations": item.limitations,
                "method": item.method,
                "verification_method": item.verification_method,
                "restoration_method": item.restoration_method,
            }
            for item in self._actions.values()
        ]


def create_power_plan_registry(adapter):
    registry = ActionRegistry()

    def validate_target(parameters):
        guid = parameters["target_guid"]
        if not is_valid_power_plan_guid(guid):
            raise ValueError("A valid Windows power plan identifier is required.")
        if not any(
            plan.guid == guid.lower()
            for plan in adapter.get_power_plans()
        ):
            raise ValueError("The selected power plan is not currently installed.")

    def read_active():
        return adapter.get_active_power_plan().to_dict()

    def verify_active(actual, desired):
        return (
            isinstance(actual, dict)
            and isinstance(desired, dict)
            and actual.get("guid") == desired.get("guid")
        )

    def execute_target(parameters):
        adapter.set_active_power_plan(parameters["target_guid"])

    common = {
        "description": "Activate one of the power plans currently installed in Windows.",
        "parameters": {"target_guid": "Installed power plan GUID"},
        "permissions": {
            "administrator_required": False,
            "scope": "Windows active power scheme",
        },
        "read_state": read_active,
        "execute": execute_target,
        "verify_value": verify_active,
        "validate_parameters": validate_target,
        "risks": (
            "The selected plan may change responsiveness, power use, or sleep "
            "behavior. No performance or battery-life improvement is guaranteed."
        ),
        "limitations": (
            "Only installed power schemes are supported; Windows policy can deny "
            "an otherwise valid change."
        ),
        "method": "Fixed powercfg /setactive call with an installed plan GUID.",
        "verification_method": (
            "Read the active scheme immediately and again after a short delay."
        ),
        "restoration_method": (
            "With fresh approval, reactivate and verify the saved original scheme."
        ),
    }
    registry.register(ActionDefinition(
        type_id="power_plan.change",
        name="Change active Windows power plan",
        restoration_parameters=lambda initial: {
            "target_guid": initial["guid"],
        },
        **common,
    ))
    registry.register(ActionDefinition(
        type_id="power_plan.restore",
        name="Restore previous Windows power plan",
        description="Reactivate the saved original power plan.",
        parameters=common["parameters"],
        permissions=common["permissions"],
        read_state=read_active,
        execute=execute_target,
        verify_value=verify_active,
        validate_parameters=validate_target,
        restoration_parameters=lambda initial: {
            "target_guid": initial["guid"],
        },
        risks=common["risks"],
        limitations=common["limitations"],
        method=common["method"],
        verification_method=common["verification_method"],
        restoration_method=common["restoration_method"],
    ))
    return registry
