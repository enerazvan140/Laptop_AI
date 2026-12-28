import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Callable

from core.actions.action_result import VerificationStatus


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    desired_value: object
    observed_value: object | None
    evidence: tuple[dict, ...] = ()
    errors: tuple[str, ...] = ()

    @property
    def verified(self):
        return self.status == VerificationStatus.VERIFIED

    def to_dict(self):
        return {
            **asdict(self),
            "status": self.status.value,
            "verified": self.verified,
            "evidence": list(self.evidence),
            "errors": list(self.errors),
        }


class ActionVerifier:
    def verify(
        self,
        action_id: str,
        read_value: Callable[[], object],
        desired_value: object,
        compare: Callable[[object, object], bool] | None = None,
    ) -> VerificationResult:
        try:
            observed = read_value()
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            return VerificationResult(
                status=VerificationStatus.VERIFICATION_UNAVAILABLE,
                desired_value=desired_value,
                observed_value=None,
                evidence=(self._evidence(action_id, "immediate", None, None),),
                errors=(str(error),),
            )

        comparison = compare or (lambda actual, desired: actual == desired)
        matches = comparison(observed, desired_value)
        evidence = self._evidence(action_id, "immediate", observed, matches)
        status = (
            VerificationStatus.PENDING_RECHECK
            if matches
            else VerificationStatus.VERIFICATION_FAILED
        )
        return VerificationResult(
            status=status,
            desired_value=desired_value,
            observed_value=observed,
            evidence=(evidence,),
            errors=() if matches else (
                "The immediate read-back did not match the requested value.",
            ),
        )

    def recheck(
        self,
        previous: VerificationResult,
        action_id: str,
        read_value: Callable[[], object],
        delay_seconds: float = 0.2,
        compare: Callable[[object, object], bool] | None = None,
    ) -> VerificationResult:
        if previous.status != VerificationStatus.PENDING_RECHECK:
            raise ValueError("Only a pending verification can be rechecked.")
        if delay_seconds < 0:
            raise ValueError("Recheck delay cannot be negative.")
        if delay_seconds:
            time.sleep(delay_seconds)

        try:
            observed = read_value()
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            evidence = self._evidence(action_id, "delayed", None, None)
            return VerificationResult(
                status=VerificationStatus.VERIFICATION_UNAVAILABLE,
                desired_value=previous.desired_value,
                observed_value=None,
                evidence=previous.evidence + (evidence,),
                errors=previous.errors + (str(error),),
            )

        comparison = compare or (
            lambda actual, desired: actual == desired
        )
        matches = comparison(observed, previous.desired_value)
        evidence = self._evidence(action_id, "delayed", observed, matches)
        return VerificationResult(
            status=(
                VerificationStatus.VERIFIED
                if matches
                else VerificationStatus.VERIFICATION_FAILED
            ),
            desired_value=previous.desired_value,
            observed_value=observed,
            evidence=previous.evidence + (evidence,),
            errors=previous.errors if matches else previous.errors + (
                "The delayed read-back did not match the requested value.",
            ),
        )

    @staticmethod
    def _evidence(action_id, stage, observed, matches):
        return {
            "action_id": action_id,
            "stage": stage,
            "observed_value": observed,
            "matches_desired": matches,
            "captured_at": datetime.now().astimezone().isoformat(),
        }
