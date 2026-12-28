import json
from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.ai_engine import AIEngine
from core.models.issue import Issue


def make_engine():
    killed_processes = []
    engine = AIEngine.__new__(AIEngine)
    setattr(engine, "monitor", SimpleNamespace(
        process_manager=SimpleNamespace(
            get_processes=lambda: [{"pid": 1}],
            kill_process=lambda pid: (
                killed_processes.append(pid) or pid == 1
            ),
        ),
        get_snapshot=lambda: "snapshot",
    ))
    setattr(engine, "killed_processes", killed_processes)
    setattr(engine, "diagnostics", SimpleNamespace(
        analyze=lambda snapshot: [
            Issue("HIGH_CPU", "CPU high", "Usage is high.", "high"),
            Issue("LOW_RAM", "RAM low", "Memory is low.", "low"),
        ]
    ))
    setattr(engine, "knowledge", SimpleNamespace(
        get_recommendations=lambda issues: [{"code": item.code} for item in issues],
        get_action=lambda code: "OPTIMIZE_MEMORY" if code == "HIGH_CPU" else None,
    ))
    setattr(engine, "optimizer", SimpleNamespace(
        execute=lambda action: {"success": True, "message": action}
    ))
    setattr(engine, "history", SimpleNamespace(add=lambda **record: None, get_all=lambda: []))
    setattr(engine, "memory", SimpleNamespace(
        record=lambda **record: None,
        get_stats=lambda code: {"count": 1},
    ))
    engine.auto_fix_enabled = False
    engine.ai_recommendations_enabled = True
    engine.refresh_interval = 2000
    return engine


def test_ai_engine_forwards_read_requests_but_blocks_unapproved_process_kill():
    engine = make_engine()

    assert engine.get_snapshot() == "snapshot"
    assert engine.get_processes() == [{"pid": 1}]
    assert engine.kill_process(1) is False
    assert getattr(engine, "killed_processes") == []
    assert [issue.code for issue in engine.get_issues()] == ["HIGH_CPU", "LOW_RAM"]
    assert engine.get_recommendations() == [
        {"code": "HIGH_CPU"},
        {"code": "LOW_RAM"},
    ]


def test_ai_engine_exposes_performance_history():
    engine = make_engine()
    engine.monitor.get_history = lambda limit=None: [{"cpu": 42}]
    engine.monitor.flush_history = lambda: engine.__dict__.__setitem__("flushed", True)

    assert engine.get_performance_history(limit=10) == [{"cpu": 42}]
    engine.flush_performance_history()
    assert engine.__dict__["flushed"] is True


def test_ai_engine_exposes_investigation_results_without_windows_actions():
    engine = make_engine()
    investigation = SimpleNamespace(
        investigate_all=lambda issues, snapshot=None: [],
        get_investigations=lambda issue_code=None: [],
        investigate=lambda issue, snapshot=None: None,
        stop=lambda: None,
    )
    engine.investigation = investigation

    assert engine.get_investigations() == []
    assert engine.investigate_issue(Issue("HIGH_CPU", "CPU", "high")) is None


def test_ai_engine_scores_health_and_maps_score_to_status():
    engine = make_engine()

    assert engine.get_health_score() == 80
    assert engine.get_system_status() == "Good"


def test_ai_engine_fixes_known_issue_and_skips_unknown_issue():
    engine = make_engine()
    recorded = []
    setattr(engine.history, "add", lambda **record: recorded.append(record))
    memory = cast(Any, engine.memory)
    memory.record = lambda **record: recorded.append(record)

    assert engine.fix_issue("HIGH_CPU") == {
        "success": True,
        "message": "OPTIMIZE_MEMORY",
    }
    assert engine.fix_issue("UNKNOWN") == {
        "success": False,
        "message": "No action available.",
    }
    assert recorded == [
        {"action": "FIX_ISSUE", "details": "HIGH_CPU"},
        {
            "issue": "HIGH_CPU",
            "action": "OPTIMIZE_MEMORY",
            "success": True,
        },
    ]


def test_ai_engine_legacy_executor_cannot_run_mutating_actions():
    engine = make_engine()
    executed = []
    engine.optimizer.execute = lambda action: (
        executed.append(action) or {"success": True, "message": action}
    )

    result = engine.execute_action("CLEAR_TEMP")

    assert result["success"] is False
    assert "explicit approval" in result["message"]
    assert executed == []


def test_ai_engine_settings_are_readable_after_updates():
    engine = make_engine()
    engine.set_auto_fix(True)
    engine.set_refresh_interval(5000)
    engine.enable_recommendations(False)

    assert engine.get_auto_fix() is True
    assert engine.get_refresh_interval() == 5000
    assert engine.recommendations_enabled() is False
    assert engine.get_recommendations() == []


def test_ai_engine_persists_settings_between_instances(tmp_path):
    settings_file = tmp_path / "settings.json"
    engine = make_engine()
    engine.settings_file = settings_file

    engine.set_auto_fix(True)
    engine.set_refresh_interval(5000)
    engine.enable_recommendations(False)

    restored_engine = make_engine()
    restored_engine.settings_file = settings_file
    restored_engine._load_settings()

    assert restored_engine.get_auto_fix() is True
    assert restored_engine.get_refresh_interval() == 5000
    assert restored_engine.recommendations_enabled() is False


def test_ai_engine_rejects_nonpositive_refresh_interval():
    engine = make_engine()

    with pytest.raises(ValueError, match="positive integer"):
        engine.set_refresh_interval(0)

    assert engine.get_refresh_interval() == 2000


def test_ai_engine_restores_previous_setting_when_save_fails():
    engine = make_engine()

    def fail_save():
        raise OSError("disk unavailable")

    engine._save_settings = fail_save

    with pytest.raises(OSError, match="disk unavailable"):
        engine.set_refresh_interval(5000)

    assert engine.get_refresh_interval() == 2000


def test_ai_engine_clears_saved_auto_fix_when_no_safe_actions_exist(tmp_path):
    settings_file = tmp_path / "settings.json"
    settings_file.write_text(
        json.dumps({
            "auto_fix": True,
            "recommendations_enabled": True,
            "refresh_interval": 2000,
        }),
        encoding="utf-8",
    )
    engine = make_engine()
    engine.settings_file = settings_file
    engine.knowledge.has_automatic_actions = lambda: False
    engine.logger = cast(
        Any,
        SimpleNamespace(warning=lambda message: None),
    )

    engine._load_settings()

    assert engine.get_auto_fix() is False
    assert json.loads(settings_file.read_text(encoding="utf-8"))["auto_fix"] is False


def test_ai_engine_auto_fix_only_runs_for_critical_issues_when_enabled():
    engine = make_engine()
    engine.diagnostics.analyze = lambda snapshot: [
        Issue("HIGH_CPU", "CPU high", "Usage is high.", "high"),
        Issue("CRITICAL_RAM", "RAM critical", "Memory is full.", "critical"),
    ]
    fixed = []
    engine.knowledge.get_action = lambda issue_code: "TEST_ACTION"
    engine.fix_issue = lambda issue_code: (fixed.append(issue_code) or {})

    engine.auto_fix()
    assert fixed == []

    engine.set_auto_fix(True)
    engine.auto_fix()
    assert fixed == ["CRITICAL_RAM"]
