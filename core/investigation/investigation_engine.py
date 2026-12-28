import threading
import time

from core.investigation.cause_analyzer import CauseAnalyzer
from core.investigation.evidence_collector import EvidenceCollector
from core.investigation.investigation_result import InvestigationResult


class InvestigationEngine:
    def __init__(
        self,
        monitor=None,
        knowledge=None,
        history=None,
        experience=None,
        evidence_collector=None,
        cause_analyzer=None,
        investigation_interval=30,
        logger=None,
    ):
        if investigation_interval < 0:
            raise ValueError("Investigation interval cannot be negative.")
        self.monitor = monitor
        self.knowledge = knowledge
        self.history = history
        self.experience = experience
        self.logger = logger
        self.evidence_collector = evidence_collector or EvidenceCollector(
            monitor=monitor,
            history_provider=(
                getattr(monitor, "get_history", None)
                if monitor is not None
                else None
            ),
        )
        self.cause_analyzer = cause_analyzer or CauseAnalyzer()
        self.investigation_interval = investigation_interval
        self._last_investigated = {}
        self._cache = {}
        self._stopped = False
        self._lock = threading.RLock()

    def stop(self):
        with self._lock:
            self._stopped = True

    def investigate(self, issue, snapshot=None):
        if issue is None:
            return None
        issue_code = str(getattr(issue, "code", "")).strip()
        if not issue_code:
            return InvestigationResult.create(
                issue_code="UNKNOWN",
                category="unknown",
                status="failed",
                missing_data=["The diagnosed issue has no valid code."],
                explanation="Investigation could not start because the issue code was missing.",
            )

        with self._lock:
            if self._stopped:
                return self._cache.get(issue_code)
            now = time.monotonic()
            last = self._last_investigated.get(issue_code)
            if last is not None and now - last < self.investigation_interval:
                return self._cache.get(issue_code)
            self._last_investigated[issue_code] = now

        try:
            if snapshot is None and self.monitor is not None:
                snapshot = self.monitor.get_snapshot()
            evidence = self.evidence_collector.collect(issue, snapshot)
            evidence_errors = evidence.get("errors", [])
            result = self.cause_analyzer.analyze(
                issue,
                evidence,
                knowledge=self.knowledge,
            )
            if evidence_errors:
                result_data = result.to_dict()
                result_data["missing_data"] = list(dict.fromkeys(
                    result_data["missing_data"] + [
                        "Some process or evidence access failed.",
                    ]
                ))
                result_data["evidence"] = list(result_data["evidence"]) + [
                    {
                        "type": "evidence_error",
                        "statement": error,
                        "supports": "unavailable",
                    }
                    for error in evidence_errors
                ]
                result_data.pop("investigation_id", None)
                result_data.pop("investigated_at", None)
                result = InvestigationResult(
                    investigation_id=InvestigationResult.create(
                        issue_code=issue_code,
                        category=result.category,
                    ).investigation_id,
                    issue_code=issue_code,
                    category=result.category,
                    investigated_at=result.investigated_at,
                    analyzed_data=result.analyzed_data,
                    evidence=result_data["evidence"],
                    possible_causes=result.possible_causes,
                    probable_cause=result.probable_cause,
                    confidence=result.confidence,
                    missing_data=result_data["missing_data"],
                    recommended_checks=result.recommended_checks,
                    possible_solutions=result.possible_solutions,
                    risks=result.risks,
                    status=result.status,
                    explanation=result.explanation,
                )
        except (OSError, RuntimeError, ValueError, TypeError) as error:
            result = InvestigationResult.create(
                issue_code=issue_code,
                category=evidence_collector_category(issue),
                status="failed",
                missing_data=["Investigation could not collect or analyze the evidence."],
                risks=["The failure may indicate restricted system access."],
                explanation=f"Investigation failed: {error}",
            )
            if self.logger is not None:
                self.logger.exception("Could not complete system investigation")

        with self._lock:
            self._cache[issue_code] = result

        self._record_result(issue, result)
        return result

    def investigate_all(self, issues, snapshot=None):
        if not isinstance(issues, list):
            return []
        results = []
        for issue in issues:
            result = self.investigate(issue, snapshot=snapshot)
            if result is not None:
                results.append(result)
        return results

    def get_investigations(self, issue_code=None):
        with self._lock:
            if issue_code is not None:
                result = self._cache.get(issue_code)
                return [] if result is None else [result]
            return list(self._cache.values())

    def _record_result(self, issue, result):
        details = result.to_dict()
        if self.history is not None:
            try:
                self.history.add("INVESTIGATION_RESULT", details)
            except (OSError, RuntimeError, ValueError, TypeError) as error:
                if self.logger is not None:
                    self.logger.exception("Could not persist investigation history")
                details["history_error"] = str(error)
        if self.experience is not None:
            try:
                self.experience.record(
                    issue=getattr(issue, "code", "UNKNOWN"),
                    action="investigate",
                    success=result.status == "completed",
                    event_type="investigation",
                    metadata=details,
                )
            except (OSError, RuntimeError, ValueError, TypeError) as error:
                if self.logger is not None:
                    self.logger.exception("Could not persist investigation experience")


def evidence_collector_category(issue):
    code = str(getattr(issue, "code", "")).upper()
    if "CPU" in code:
        return "cpu"
    if "RAM" in code:
        return "ram"
    if "DISK" in code:
        return "disk"
    if "BATTERY" in code:
        return "battery"
    if "NETWORK" in code:
        return "network"
    return "unknown"
