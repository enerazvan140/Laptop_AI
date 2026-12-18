from pathlib import Path
from core.models.recommendation import Recommendation
from utils.helpers import safe_load_json


class KnowledgeBase:
    def __init__(self, logger=None):
        self.logger = logger
        base_dir = Path(__file__).parent

        self.problems_file = base_dir / "problems.json"
        self.solutions_file = base_dir / "solutions.json"

        self.problems = self._load_json(self.problems_file)
        self.solutions = self._load_json(self.solutions_file)
        self._validate_data()

    def _load_json(self, path):
        try:
            data = safe_load_json(path, strict=True)
            if not isinstance(data, dict):
                raise ValueError("Knowledge data must be a JSON object.")
            return data
        except (OSError, ValueError, UnicodeError) as error:
            if self.logger is not None:
                self.logger.exception(f"Could not load knowledge data from {path}")
            raise ValueError(f"Could not load knowledge data from {path}: {error}") from error

    def _validate_data(self):
        for code, problem in self.problems.items():
            if not isinstance(code, str) or not isinstance(problem, dict):
                raise ValueError("Problem knowledge contains an invalid entry.")
            for key in ("title", "description"):
                if key in problem and not isinstance(problem[key], str):
                    raise ValueError(
                        f"Problem knowledge for {code} has an invalid {key}."
                    )

        for code, solution_data in self.solutions.items():
            if not isinstance(code, str):
                raise ValueError("Solution knowledge contains an invalid code.")
            if isinstance(solution_data, list):
                if any(not isinstance(solution, str) for solution in solution_data):
                    raise ValueError(
                        f"Solutions for {code} must contain only text."
                    )
                continue
            if not isinstance(solution_data, dict):
                raise ValueError(f"Solutions for {code} have an invalid structure.")

            solutions = solution_data.get("solutions", [])
            action = solution_data.get("action")
            if not isinstance(solutions, list) or any(
                not isinstance(solution, str) for solution in solutions
            ):
                raise ValueError(
                    f"Solutions for {code} must contain a list of text."
                )
            if action is not None and not isinstance(action, str):
                raise ValueError(f"Action for {code} must be text.")

    def get_problem(self, issue_code):
        return self.problems.get(
            issue_code,
            {
                "title": "Problemă necunoscută",
                "description": "Nu există informații pentru această problemă."
            }
        )

    def get_solutions(self, issue_code):
        data = self.solutions.get(issue_code)
        if isinstance(data, dict):
            return data.get("solutions", [])
        if isinstance(data, list):
            return data
        return ["Nu există recomandări disponibile."]

    def get_action(self, issue_code):
        data = self.solutions.get(issue_code)

        if not data:
            return None

        if isinstance(data, dict):
            return data.get("action")

        return None

    def has_automatic_actions(self):
        return any(
            isinstance(data, dict) and bool(data.get("action"))
            for data in self.solutions.values()
        )

    def get_recommendation(self, issue):
        problem = self.get_problem(issue.code)
        solutions = self.get_solutions(issue.code)

        return Recommendation(
            code=issue.code,
            title=problem.get("title", issue.title),
            description=problem.get(
                "description",
                issue.description
            ),
            severity=issue.severity,
            solutions=solutions,
            action=self.get_action(issue.code),
        )

    def get_recommendations(self, issues):
        recommendations = []

        for issue in issues:
            recommendations.append(
                self.get_recommendation(issue)
            )

        return recommendations