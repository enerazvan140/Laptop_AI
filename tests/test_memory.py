import json
from concurrent.futures import ThreadPoolExecutor
import pytest

from core.memory.experience import Experience
from core.memory.history import History


def test_history_persists_actions_in_order(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    history = History(data_dir=tmp_path)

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
    experience = Experience(data_dir=tmp_path)

    experience.record("HIGH_CPU", "OPTIMIZE_MEMORY", True)
    experience.record("HIGH_CPU", "OPTIMIZE_MEMORY", False)
    experience.record("LOW_RAM", "OPTIMIZE_MEMORY", True)

    assert experience.get_stats("HIGH_CPU") == {
        "count": 2,
        "success_rate": 50.0,
    }
    assert experience.get_stats("MISSING") == {"count": 0, "success_rate": 0}
    assert len(experience.get_all()) == 3


def test_experience_lifecycle_events_do_not_skew_execution_success_rate(tmp_path):
    experience = Experience(data_dir=tmp_path)

    experience.record(
        "POWER_PLAN_CHANGE",
        "power_plan.change",
        False,
        event_type="proposed",
        metadata={"action_id": "proposal"},
    )
    experience.record(
        "POWER_PLAN_CHANGE",
        "power_plan.change",
        False,
        event_type="refused",
        metadata={"action_id": "proposal"},
    )
    experience.record(
        "POWER_PLAN_CHANGE",
        "power_plan.change",
        True,
        event_type="execution",
        metadata={"action_id": "proposal", "verified": True},
    )

    assert experience.get_stats("POWER_PLAN_CHANGE") == {
        "count": 1,
        "success_rate": 100.0,
    }
    assert [item["event_type"] for item in experience.get_all()] == [
        "proposed",
        "refused",
        "execution",
    ]


def test_history_persists_structured_action_evidence(tmp_path):
    history = History(data_dir=tmp_path)
    details = {
        "action_id": "change-1",
        "status": "verified",
        "verification_evidence": {
            "immediate_read": {"guid": "plan-guid"},
        },
    }

    history.add("WINDOW_ACTION_VERIFIED", details)

    assert history.get_all()[0]["details"] == details


def test_corrupt_history_is_not_treated_as_empty_or_overwritten(tmp_path):
    history = History(data_dir=tmp_path)
    history.file.write_text("{bad json", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not read action history"):
        history.add("ACTION", "details")

    assert history.file.read_text(encoding="utf-8") == "{bad json"


def test_corrupt_experience_data_is_not_treated_as_empty(tmp_path):
    experience = Experience(data_dir=tmp_path)
    experience.file.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not read experience data"):
        experience.record("HIGH_CPU", "ACTION", True)

    assert experience.file.read_text(encoding="utf-8") == "{}"


def test_history_preserves_concurrent_appends(tmp_path):
    history = History(data_dir=tmp_path)

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(
            lambda index: history.add("ACTION", str(index)),
            range(50),
        ))

    assert len(history.get_all()) == 50


def test_experience_preserves_concurrent_records(tmp_path):
    experience = Experience(data_dir=tmp_path)

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(
            lambda index: experience.record(
                "HIGH_CPU",
                str(index),
                index % 2 == 0,
            ),
            range(50),
        ))

    assert len(experience.get_all()) == 50
    assert experience.get_stats("HIGH_CPU") == {
        "count": 50,
        "success_rate": 50.0,
    }
