from core.monitor.system_monitor import SystemMonitor
from core.diagnostics.diagnostic_engine import DiagnosticEngine
from core.knowledge.knowledge_base import KnowledgeBase
from core.optimization.optimizer import OptimizationEngine
from core.memory.history import History
from core.memory.experience import Experience
import time


class AIEngine:

    def __init__(self):

        # Core systems

        self.monitor = SystemMonitor()

        self.diagnostics = DiagnosticEngine()

        self.knowledge = KnowledgeBase()

        self.optimizer = OptimizationEngine()

        # Memory

        self.history = History()

        self.memory = Experience()

        # Settings

        self.auto_fix_enabled = False
        self.fixed_issues = set()
        self.last_fix_attempt = {}
        self.auto_fix_cooldown = 300

        self.ai_recommendations_enabled = True

        self.refresh_interval = 2000

    # --------------------------------------------------
    # MONITOR
    # --------------------------------------------------

    def get_snapshot(self):
        return self.monitor.get_snapshot()

    def get_processes(self):
        try:
            return self.monitor.process_manager.get_processes()

        except AttributeError:
            return []

    def kill_process(self, pid):
        try:
            return self.monitor.process_manager.kill_process(pid)

        except AttributeError:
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

        issues = self.get_issues()

        return self.knowledge.get_recommendations(
            issues
        )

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
        recommendations = self.knowledge.get_recommendations(issues)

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

        return {
            "health": health,
            "status": status,
            "snapshot": snapshot,
            "issues": issues,
            "recommendations": recommendations
        }


    # --------------------------------------------------
    # OPTIMIZATION
    # --------------------------------------------------

    def execute_action(self, action_code):

        result = self.optimizer.execute(
            action_code
        )

        self.history.add(
            action="ACTION",
            details=action_code
        )

        return result

    def fix_issue(self, issue_code):

        action = self.knowledge.get_action(
            issue_code
        )

        if not action:

            return {
                "success": False,
                "message":
                    "No action available."
            }

        result = self.optimizer.execute(
            action
        )

        self.history.add(
            action="FIX_ISSUE",
            details=issue_code
        )

        self.memory.record(
            issue=issue_code,
            action=action,
            success=result["success"]
        )

        return result

    # --------------------------------------------------
    # AUTO FIX
    # --------------------------------------------------

    def auto_fix(self):
        if not self.auto_fix_enabled:
            return []

        executed_fixes = []
        issues = self.get_issues()

        for issue in issues:
            if issue.severity.lower() != "critical":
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
        self.auto_fix_enabled = enabled

    def get_auto_fix(self):
        return self.auto_fix_enabled

    def set_refresh_interval(
        self,
        interval
    ):
        self.refresh_interval = interval

    def get_refresh_interval(self):
        return self.refresh_interval

    def enable_recommendations(
        self,
        enabled: bool
    ):
        self.ai_recommendations_enabled = enabled

    def recommendations_enabled(self):
        return (
            self.ai_recommendations_enabled
        )
    def get_last_action(self):
        return self.history.get_last_action()

    def reset_fixed_issues(self):

        active_issues = {
            issue.code
            for issue in self.get_issues()
        }

        self.fixed_issues = {
            issue
            for issue in self.fixed_issues
            if issue in active_issues
        }