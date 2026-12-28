from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum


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
            deepcopy(self.permissions),
        )
        object.__setattr__(
            self,
            "limitations",
            tuple(deepcopy(tuple(self.limitations))),
        )
        object.__setattr__(
            self,
            "evidence",
            tuple(deepcopy(dict(item)) for item in self.evidence),
        )

    def to_dict(self):
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "implemented": self.implemented,
            "status": self.status.value,
            "reason": self.reason,
            "permissions": deepcopy(self.permissions),
            "limitations": list(deepcopy(self.limitations)),
            "verification_supported": self.verification_supported,
            "rollback_supported": self.rollback_supported,
            "evidence": deepcopy(list(self.evidence)),
        }
