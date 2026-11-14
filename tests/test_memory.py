import json

from core.memory.experience import Experience
from core.memory.history import History


def test_history_persists_actions_in_order(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    history = History()

    history.add("ACTION", "OPTIMIZE_MEMORY")
    history.add("FIX_ISSUE", "HIGH_CPU")

    records = history.get_all()
    assert [record["action"] for record in records] == ["ACTION", "FIX_ISSUE"]
    assert records[0]["details"] == "OPTIMIZE_MEMORY"
    assert records[0]["timestamp"]
    assert json.loads(history.file.read_text(encoding="utf-8")) == records


def test_experience_records_results_and_calculates_per_issue_success_rate(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    experience = Experience()

    experience.record("HIGH_CPU", "OPTIMIZE_MEMORY", True)
    experience.record("HIGH_CPU", "OPTIMIZE_MEMORY", False)
    experience.record("LOW_RAM", "OPTIMIZE_MEMORY", True)

    assert experience.get_stats("HIGH_CPU") == {
        "count": 2,
        "success_rate": 50.0,
    }
    assert experience.get_stats("MISSING") == {"count": 0, "success_rate": 0}
    assert len(experience.get_all()) == 3
