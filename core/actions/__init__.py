from core.actions.action_result import ActionResult, VerificationStatus
from core.actions.executor import WindowsActionExecutor
from core.actions.registry import ActionDefinition, ActionRegistry
from core.actions.rollback import RollbackManager
from core.actions.verifier import ActionVerifier, VerificationResult
from core.actions.windows_power import PowerPlan, WindowsPowerPlanAdapter

__all__ = [
    "ActionDefinition",
    "ActionRegistry",
    "ActionResult",
    "ActionVerifier",
    "PowerPlan",
    "RollbackManager",
    "VerificationResult",
    "VerificationStatus",
    "WindowsActionExecutor",
    "WindowsPowerPlanAdapter",
]
