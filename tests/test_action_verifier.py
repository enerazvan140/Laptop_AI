from core.actions.action_result import VerificationStatus
from core.actions.verifier import ActionVerifier


def test_matching_immediate_read_waits_for_persistence_recheck():
    verifier = ActionVerifier()
    pending = verifier.verify(
        action_id="action-1",
        read_value=lambda: {"guid": "target"},
        desired_value={"guid": "target"},
    )

    assert pending.status == VerificationStatus.PENDING_RECHECK
    assert pending.verified is False

    verified = verifier.recheck(
        previous=pending,
        action_id="action-1",
        read_value=lambda: {"guid": "target"},
        delay_seconds=0,
    )

    assert verified.status == VerificationStatus.VERIFIED
    assert verified.verified is True
    assert [item["stage"] for item in verified.evidence] == [
        "immediate",
        "delayed",
    ]


def test_delayed_overwrite_fails_but_preserves_immediate_evidence():
    verifier = ActionVerifier()
    pending = verifier.verify(
        action_id="action-2",
        read_value=lambda: "requested",
        desired_value="requested",
    )
    result = verifier.recheck(
        previous=pending,
        action_id="action-2",
        read_value=lambda: "external",
        delay_seconds=0,
    )

    assert result.status == VerificationStatus.VERIFICATION_FAILED
    assert result.evidence[0]["observed_value"] == "requested"
    assert result.evidence[1]["observed_value"] == "external"


def test_read_error_is_unavailable_and_immediate_mismatch_is_failed():
    verifier = ActionVerifier()

    unavailable = verifier.verify(
        action_id="action-3",
        read_value=lambda: (_ for _ in ()).throw(OSError("read denied")),
        desired_value="requested",
    )
    mismatch = verifier.verify(
        action_id="action-4",
        read_value=lambda: "other",
        desired_value="requested",
    )

    assert unavailable.status == VerificationStatus.VERIFICATION_UNAVAILABLE
    assert unavailable.errors == ("read denied",)
    assert mismatch.status == VerificationStatus.VERIFICATION_FAILED
    assert mismatch.evidence[0]["matches_desired"] is False
