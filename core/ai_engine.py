from core.monitor.system_monitor import SystemMonitor
from core.diagnostics.diagnostic_engine import DiagnosticEngine
from core.knowledge.knowledge_base import KnowledgeBase
from core.optimization.optimizer import OptimizationEngine
from core.memory.history import History
from core.memory.experience import Experience
from core.actions.executor import WindowsActionExecutor
from core.capabilities.capability_manager import CapabilityManager
from core.investigation.investigation_engine import InvestigationEngine
from core.logger import Logger
from utils.helpers import safe_load_json
from utils.paths import get_app_data_dir
import time
import json


class AIEngine:

    def __init__(self):

        # Core systems
        self.logger = Logger()
        self.logger.info("AIEngine initialized")

        self.monitor = SystemMonitor()

        self.diagnostics = DiagnosticEngine()

        self.knowledge = KnowledgeBase(logger=self.logger)

        self.optimizer = OptimizationEngine()

        # Memory

        self.history = History(logger=self.logger)

        self.memory = Experience(logger=self.logger)
        self.windows_actions = WindowsActionExecutor(
            history=self.history,
            experience=self.memory,
            snapshot_provider=self.get_snapshot,
            logger=self.logger,
        )
        self.capabilities = CapabilityManager(
            registry=self.windows_actions.registry,
            adapter=self.windows_actions.adapter,
        )
        self.investigation = InvestigationEngine(
            monitor=self.monitor,
            knowledge=self.knowledge,
            history=self.history,
            experience=self.memory,
            logger=self.logger,
            investigation_interval=30,
        )

        # Settings

        self.auto_fix_enabled = False
        self.fixed_issues = set()
        self.last_fix_attempt = {}
        self.auto_fix_cooldown = 300

        self.ai_recommendations_enabled = True

        self.refresh_interval = 2000
        self.settings_file = get_app_data_dir() / "settings.json"
        self._load_settings()

    # --------------------------------------------------
    # MONITOR
    # --------------------------------------------------

    def get_snapshot(self):
        return self.monitor.get_snapshot()

    def close(self):
        if hasattr(self, "investigation"):
            self.investigation.stop()
        self.monitor.close()

    def get_performance_history(self, limit=None):
        getter = getattr(self.monitor, "get_history", None)
        if getter is None:
            return []
        return getter(limit=limit)

    def flush_performance_history(self):
        flusher = getattr(self.monitor, "flush_history", None)
        if flusher is not None:
            flusher()

    def get_processes(self):
        try:
            return self.monitor.process_manager.get_processes()

        except AttributeError:
            return []

    def kill_process(self, pid):
        logger = getattr(self, "logger", None)
        if logger is not None:
            logger.warning(
                f"Process termination for PID {pid} is disabled until it has "
                "an explicit action proposal flow."
            )
        return False

    # --------------------------------------------------
    # DIAGNOSTICS
    # --------------------------------------------------

    def get_issues(self):

        snapshot = self.get_snapshot()

        issues = self.diagnostics.analyze(snapshot)

        return issues

    # --------------------------------------------------
    # KNOWLEDGE
    # --------------------------------------------------

    def get_recommendations(self):
        if not self.ai_recommendations_enabled:
            return []

        issues = self.get_issues()

        return self._serialize_recommendations(
            self.knowledge.get_recommendations(issues)
        )

    @staticmethod
    def _serialize_recommendations(recommendations):
        return [
            recommendation.to_dict()
            if hasattr(recommendation, "to_dict")
            else recommendation
            for recommendation in recommendations
        ]

    # --------------------------------------------------
    # HEALTH
    # --------------------------------------------------

    def get_health_score(self):

        score = 100

        issues = self.get_issues()

        for issue in issues:

            severity = issue.severity.lower()

            if severity == "critical":
                score -= 25

            elif severity == "high":
                score -= 15

            elif severity == "medium":
                score -= 10

            elif severity == "low":
                score -= 5

        return max(score, 0)

    def get_system_status(self):

        health = self.get_health_score()

        if health >= 90:
            return "Excellent"

        if health >= 75:
            return "Good"

        if health >= 50:
            return "Warning"

        return "Critical"

    # --------------------------------------------------
    # REPORTS
    # --------------------------------------------------

    def get_system_report(self):
        # Colectam informatiile o singura data
        snapshot = self.get_snapshot()

        # Executam diagnosticarea o singura data
        issues = self.diagnostics.analyze(snapshot)

        # Generam recomandarile
        recommendations = (
            self._serialize_recommendations(
                self.knowledge.get_recommendations(issues)
            )
            if self.ai_recommendations_enabled
            else []
        )

        # Calculam scorul de sanatate
        score = 100

        for issue in issues:
            severity = issue.severity.lower()

            if severity == "critical":
                score -= 25
            elif severity == "high":
                score -= 15
            elif severity == "medium":
                score -= 10
            elif severity == "low":
                score -= 5

        health = max(score, 0)

        # Determinam starea sistemului
        if health >= 90:
            status = "Excellent"
        elif health >= 75:
            status = "Good"
        elif health >= 50:
            status = "Warning"
        else:
            status = "Critical"

        investigations = []
        if hasattr(self, "investigation"):
            investigations = [
                result.to_dict()
                for result in self.investigation.investigate_all(
                    issues,
                    snapshot=snapshot,
                )
            ]

        return {
            "health": health,
            "status": status,
            "snapshot": snapshot,
            "issues": issues,
            "recommendations": recommendations,
            "investigations": investigations,
        }


    # --------------------------------------------------
    # OPTIMIZATION
    # --------------------------------------------------

    def _run_optimization(self, action_code):
        """Returneaza intotdeauna un rezultat compatibil cu interfata."""
        if not isinstance(action_code, str) or action_code not in {
            "OPTIMIZE_MEMORY",
            "OPTIMIZE_STARTUP",
            "OPTIMIZE_DISK",
        }:
            return {
                "success": False,
                "message": (
                    "This action is not available through the legacy executor. "
                    "System changes require a detailed proposal and explicit approval."
                ),
            }
        try:
            result = self.optimizer.execute(action_code)
            if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
                raise ValueError("Optimizer returned an invalid result.")
            return {
                "success": result["success"],
                "message": str(result.get("message", "")),
            }
        except Exception as error:
            logger = getattr(self, "logger", None)
            if logger is not None:
                logger.exception(f"Optimization failed: {action_code}")
            return {"success": False, "message": str(error)}

    def _record_action_safely(self, action, details):
        """Erorile din istoric nu anuleaza rezultatul optimizarii."""
        try:
            self.history.add(action=action, details=details)
        except Exception:
            logger = getattr(self, "logger", None)
            if logger is not None:
                logger.exception("Could not record action history")

    def execute_action(self, action_code):
        result = self._run_optimization(action_code)
        self._record_action_safely("ACTION", action_code)
        return result

    def fix_issue(self, issue_code):
        try:
            action = self.knowledge.get_action(issue_code)
        except Exception as error:
            logger = getattr(self, "logger", None)
            if logger is not None:
                logger.exception(f"Could not resolve action for {issue_code}")
            return {"success": False, "message": str(error)}

        if not action:
            return {"success": False, "message": "No action available."}

        result = self._run_optimization(action)
        self._record_action_safely("FIX_ISSUE", issue_code)
        try:
            self.memory.record(
                issue=issue_code,
                action=action,
                success=result["success"],
            )
        except Exception:
            logger = getattr(self, "logger", None)
            if logger is not None:
                logger.exception("Could not record optimization experience")
        return result

    def get_power_plans(self):
        return self.windows_actions.get_power_plans()

    def get_active_power_plan(self):
        return self.windows_actions.get_active_power_plan()

    def propose_power_plan_change(self, target_guid):
        return self.windows_actions.propose_power_plan(target_guid)

    def propose_power_plan_restore(self, action_id):
        return self.windows_actions.propose_restore(action_id)

    def execute_windows_action(self, action_id, approved):
        return self.windows_actions.execute(action_id, approved)

    def get_latest_reversible_power_plan_action(self):
        return self.windows_actions.get_latest_reversible_action()

    def get_capabilities(self):
        if not hasattr(self, "capabilities"):
            return []
        return [
            result.to_dict()
            for result in self.capabilities.list_capabilities()
        ]

    def check_capability(self, capability_id):
        if not hasattr(self, "capabilities"):
            raise ValueError(
                f"Unknown capability: {capability_id}"
            )
        return self.capabilities.check_capability(
            capability_id
        ).to_dict()

    def check_all_capabilities(self):
        if not hasattr(self, "capabilities"):
            return []
        return [
            result.to_dict()
            for result in self.capabilities.check_all_capabilities()
        ]

    # --------------------------------------------------
    # AUTO FIX
    # --------------------------------------------------

    def auto_fix(self, issues=None):
        if not self.auto_fix_enabled:
            return []

        if not hasattr(self, "fixed_issues"):
            self.fixed_issues = set()

        if not hasattr(self, "last_fix_attempt"):
            self.last_fix_attempt = {}

        if not hasattr(self, "auto_fix_cooldown"):
            self.auto_fix_cooldown = 300

        executed_fixes = []
        if issues is None:
            issues = self.get_issues()

        for issue in issues:
            if issue.severity.lower() != "critical":
                continue

            if not self.knowledge.get_action(issue.code):
                continue

            if issue.code in self.fixed_issues:
                continue

            current_time = time.monotonic()

            last_attempt = self.last_fix_attempt.get(
                issue.code, float("-inf")
            )

            if current_time - last_attempt < self.auto_fix_cooldown:
                continue

            # Înregistrăm încercarea înainte de executare.
            self.last_fix_attempt[issue.code] = current_time

            try:
                result = self.fix_issue(issue.code)
            except Exception as error:
                if hasattr(self, "logger"):
                    self.logger.exception(f"Auto fix failed for {issue.code}")
                result = {
                    "success": False,
                    "message": str(error)
                }

            success = (
                bool(result.get("success"))
                if isinstance(result, dict)
                else False
            )

            if success:
                self.fixed_issues.add(issue.code)

            executed_fixes.append({
                "issue": issue.code,
                "result": result
            })

        return executed_fixes

    # --------------------------------------------------
    # MEMORY
    # --------------------------------------------------

    def get_experience_stats(
        self,
        issue_code
    ):
        return self.memory.get_stats(
            issue_code
        )

    def get_history(self):
        return self.history.get_all()

    # --------------------------------------------------
    # SETTINGS
    # --------------------------------------------------

    def set_auto_fix(
        self,
        enabled: bool
    ):
        if enabled and not self.has_auto_fix_actions():
            logger = getattr(self, "logger", None)
            if logger is not None:
                logger.warning(
                    "Auto Fix was not enabled because no safe actions are configured."
                )
            self.auto_fix_enabled = False
            return

        previous = self.auto_fix_enabled
        self.auto_fix_enabled = enabled
        try:
            self._save_settings()
        except Exception:
            self.auto_fix_enabled = previous
            raise

    def has_auto_fix_actions(self):
        if not hasattr(self, "knowledge"):
            return False
        if not hasattr(self.knowledge, "has_automatic_actions"):
            return True
        return self.knowledge.has_automatic_actions()

    def get_auto_fix(self):
        return self.auto_fix_enabled

    def set_refresh_interval(
        self,
        interval
    ):
        if isinstance(interval, bool) or not isinstance(interval, int) or interval <= 0:
            raise ValueError("Refresh interval must be a positive integer.")
        previous = self.refresh_interval
        self.refresh_interval = interval
        try:
            self._save_settings()
        except Exception:
            self.refresh_interval = previous
            raise

    def get_refresh_interval(self):
        return self.refresh_interval

    def enable_recommendations(
        self,
        enabled: bool
    ):
        previous = self.ai_recommendations_enabled
        self.ai_recommendations_enabled = enabled
        try:
            self._save_settings()
        except Exception:
            self.ai_recommendations_enabled = previous
            raise

    def _load_settings(self):
        if not self.settings_file.exists():
            return

        try:
            settings = safe_load_json(self.settings_file, strict=True)
            if not isinstance(settings, dict):
                raise ValueError("Application settings must be a JSON object.")

            auto_fix = settings.get("auto_fix", self.auto_fix_enabled)
            recommendations = settings.get(
                "recommendations_enabled",
                self.ai_recommendations_enabled,
            )
            refresh_interval = settings.get(
                "refresh_interval",
                self.refresh_interval,
            )
            if not isinstance(auto_fix, bool):
                raise ValueError("The auto_fix setting must be a boolean.")
            if not isinstance(recommendations, bool):
                raise ValueError(
                    "The recommendations_enabled setting must be a boolean."
                )
            if (
                isinstance(refresh_interval, bool)
                or not isinstance(refresh_interval, int)
                or refresh_interval <= 0
            ):
                raise ValueError(
                    "The refresh_interval setting must be a positive integer."
                )

            clear_unsafe_auto_fix = (
                auto_fix and not self.has_auto_fix_actions()
            )
            if clear_unsafe_auto_fix:
                self.logger.warning(
                    "Saved Auto Fix setting was ignored because no safe actions are configured."
                )
                auto_fix = False

            self.auto_fix_enabled = auto_fix
            self.ai_recommendations_enabled = recommendations
            self.refresh_interval = refresh_interval
            if clear_unsafe_auto_fix:
                self._save_settings()
        except (OSError, ValueError, TypeError, UnicodeError) as error:
            self.logger.exception("Could not read application settings")
            raise ValueError(f"Could not read application settings: {error}") from error

    def _save_settings(self):
        settings_file = getattr(self, "settings_file", None)
        if settings_file is None:
            return

        temporary_file = settings_file.with_suffix(".tmp")
        settings = {
            "auto_fix": self.auto_fix_enabled,
            "recommendations_enabled": self.ai_recommendations_enabled,
            "refresh_interval": self.refresh_interval,
        }
        try:
            temporary_file.write_text(
                json.dumps(settings, indent=4),
                encoding="utf-8",
            )
            temporary_file.replace(settings_file)
        except Exception:
            self.logger.exception("Could not save application settings")
            try:
                temporary_file.unlink(missing_ok=True)
            except OSError as cleanup_error:
                self.logger.warning(
                    f"Could not remove temporary settings file: {cleanup_error}"
                )
            raise

    def recommendations_enabled(self):
        return (
            self.ai_recommendations_enabled
        )
    def get_last_action(self):
        return self.history.get_last_action()

    def investigate_issue(self, issue, snapshot=None):
        if not hasattr(self, "investigation"):
            return None
        result = self.investigation.investigate(issue, snapshot=snapshot)
        return result.to_dict() if result is not None else None

    def get_investigations(self, issue_code=None):
        if not hasattr(self, "investigation"):
            return []
        return [
            result.to_dict()
            for result in self.investigation.get_investigations(issue_code)
        ]

    def reset_fixed_issues(self, issues=None):

        if issues is None:
            issues = self.get_issues()

        active_issues = {issue.code for issue in issues}

        self.fixed_issues = {
            issue
            for issue in self.fixed_issues
            if issue in active_issues
        }