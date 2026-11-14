from core.knowledge.knowledge_base import KnowledgeBase
from core.models.issue import Issue


def test_knowledge_base_loads_valid_json(tmp_path):
    path = tmp_path / "data.json"
    path.write_text('{"issue": {"title": "Known"}}', encoding="utf-8")

    assert KnowledgeBase()._load_json(path) == {"issue": {"title": "Known"}}


def test_knowledge_base_returns_empty_mapping_for_missing_or_invalid_json(
    tmp_path,
):
    knowledge = KnowledgeBase()

    assert knowledge._load_json(tmp_path / "missing.json") == {}
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text("{invalid", encoding="utf-8")
    assert knowledge._load_json(invalid_path) == {}


def test_knowledge_base_builds_recommendation_from_problem_and_solution_data():
    knowledge = KnowledgeBase()
    knowledge.problems = {
        "HIGH_CPU": {"title": "CPU load", "description": "Reduce CPU usage."}
    }
    knowledge.solutions = {"HIGH_CPU": ["Close unused apps."]}
    issue = Issue("HIGH_CPU", "Fallback title", "Fallback description", "high")

    assert knowledge.get_recommendations([issue]) == [
        {
            "code": "HIGH_CPU",
            "title": "CPU load",
            "description": "Reduce CPU usage.",
            "severity": "high",
            "solutions": ["Close unused apps."],
        }
    ]


def test_knowledge_base_returns_action_only_for_action_mapping():
    knowledge = KnowledgeBase()
    knowledge.solutions = {
        "FIXABLE": {"action": "OPTIMIZE_MEMORY"},
        "INFO": ["No automated action"],
    }

    assert knowledge.get_action("FIXABLE") == "OPTIMIZE_MEMORY"
    assert knowledge.get_action("INFO") is None
    assert knowledge.get_action("MISSING") is None
