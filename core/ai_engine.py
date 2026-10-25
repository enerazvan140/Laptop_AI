from core.monitor.system_monitor import SystemMonitor
from core.diagnostics.diagnostic_engine import DiagnosticEngine
from core.knowledge.knowledge_base import KnowledgeBase
from core.optimization.optimizer import OptimizationEngine

from core.memory.history import History
from core.memory.experience import Experience


class AIEngine:
    def __init__(self):
        self.monitor = SystemMonitor()

        self.diagnostics = DiagnosticEngine()

        self.knowledge = KnowledgeBase()

        self.optimizations = OptimizationEngine()

        self.history = History()

        self.memory = Experience()

    def get_snapshot(self):
        return self.monitor.get_snapshot()

    def get_issues(self):
        snapshot = self.get_snapshot()

        return self.diagnostics.analyze(
            snapshot
        )

    def get_recommendations(self):
        issues = self.get_issues()

        return self.knowledge.get_recommendations(
            issues
        )

    def get_system_report(self):
        return {
            "snapshot": self.get_snapshot(),
            "issues": self.get_issues(),
            "recommendations":
                self.get_recommendations()
        }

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

        result = self.optimizations.execute(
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

    def get_experience_stats(
        self,
        issue_code
    ):
        return self.memory.get_stats(
            issue_code
        )