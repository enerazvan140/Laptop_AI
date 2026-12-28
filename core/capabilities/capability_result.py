from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType


def _freeze(value):
    if isinstance(value, MappingProxyType):
        return MappingProxyType({
            str(key): _freeze(item)
            for key, item in value.items()
        })
    if isinstance(value, dict):
        return MappingProxyType({
            str(key): _freeze(item)
            for key, item in value.items()
        })
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return tuple(sorted(
            (_freeze(item) for item in value),
            key=repr,
        ))
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return deepcopy(value)


def _to_json_value(value):
    if isinstance(value, MappingProxyType):
        return {
            key: _to_json_value(item)
            for key, item in value.items()
        }
    if isinstance(value, dict):
        return {
            key: _to_json_value(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_to_json_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_to_json_value(item) for item in value]
    return deepcopy(value)


class CapabilityStatus(str, Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CapabilityResult:
    capability_id: str
    name: str
    implemented: bool
    status: CapabilityStatus
    reason: str
    permissions: dict = field(default_factory=dict)
    limitations: tuple[str, ...] = ()
    verification_supported: bool = False
    rollback_supported: bool = False
    evidence: tuple[dict, ...] = ()

    def __post_init__(self):
        if not isinstance(self.status, CapabilityStatus):
            raise TypeError("status must be a CapabilityStatus.")
        if not isinstance(self.implemented, bool):
            raise TypeError("implemented must be a boolean.")
        if not isinstance(self.permissions, dict):
            raise TypeError("permissions must be an object.")
        object.__setattr__(
            self,
            "permissions",
            _freeze(deepcopy(self.permissions)),
        )
        limitation_values = (
            (self.limitations,)
            if isinstance(self.limitations, str)
            else tuple(self.limitations)
        )
        object.__setattr__(
            self,
            "limitations",
            tuple(_freeze(item) for item in limitation_values),
        )
        object.__setattr__(
            self,
            "evidence",
            tuple(_freeze(dict(item)) for item in self.evidence),
        )

    def to_dict(self):
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "implemented": self.implemented,
            "status": self.status.value,
            "reason": self.reason,
            "permissions": _to_json_value(self.permissions),
            "limitations": _to_json_value(self.limitations),
            "verification_supported": self.verification_supported,
            "rollback_supported": self.rollback_supported,
            "evidence": _to_json_value(self.evidence),
        }
