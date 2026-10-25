import json
from pathlib import Path


class KnowledgeBase:
    def __init__(self):
        base_dir = Path(__file__).parent

        self.problems_file = base_dir / "problems.json"
        self.solutions_file = base_dir / "solutions.json"

        self.problems = self._load_json(self.problems_file)
        self.solutions = self._load_json(self.solutions_file)

    def _load_json(self, path):
        try:
            with open(path, "r", encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError:
            return {}

    def get_problem(self, issue_code):
        return self.problems.get(
            issue_code,
            {
                "title": "Problemă necunoscută",
                "description": "Nu există informații pentru această problemă."
            }
        )

    def get_solutions(self, issue_code):
        return self.solutions.get(
            issue_code,
            ["Nu există recomandări disponibile."]
        )

    def get_action(self, issue_code):
        data = self.solutions.get(issue_code)

        if not data:
            return None

        if isinstance(data, dict):
            return data.get("action")

        return None

    def get_recommendation(self, issue):
        problem = self.get_problem(issue.code)
        solutions = self.get_solutions(issue.code)

        return {
            "code": issue.code,
            "title": problem.get("title", issue.title),
            "description": problem.get(
                "description",
                issue.description
            ),
            "severity": issue.severity,
            "solutions": solutions
        }

    def get_recommendations(self, issues):
        recommendations = []

        for issue in issues:
            recommendations.append(
                self.get_recommendation(issue)
            )

        return recommendations