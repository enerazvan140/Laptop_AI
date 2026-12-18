from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Recommendation:
    """
    Reprezinta o recomandare generata
    de sistemul Laptop AI.
    """

    code: str
    title: str
    description: str

    severity: str = "low"

    solutions: list[str] = field(
        default_factory=list
    )

    action: Optional[str] = None

    def to_dict(self) -> dict:
        """
        Converteste recomandarea intr-un
        dictionar compatibil cu interfata.
        """

        return {
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "severity": self.severity,
            "solutions": self.solutions,
            "action": self.action
        }

    def has_action(self) -> bool:
        """
        Verifica daca exista o actiune
        automata asociata.
        """

        return bool(self.action)

    def get_solution_count(self) -> int:
        """
        Returneaza numarul de solutii.
        """

        return len(self.solutions)