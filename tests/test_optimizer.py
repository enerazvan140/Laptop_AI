from core.optimization.optimizer import OptimizationEngine
from types import SimpleNamespace


def test_optimizer_executes_known_actions():
    optimizer = OptimizationEngine()

    for action in (
        "OPTIMIZE_MEMORY",
        "OPTIMIZE_STARTUP",
        "OPTIMIZE_DISK",
    ):
        assert optimizer.execute(action)["success"] is True


def test_optimizer_skips_processes_without_memory_info(monkeypatch):
    import psutil

    processes = [
        SimpleNamespace(info={
            "pid": 1,
            "name": "unknown",
            "memory_info": None,
        }),
        SimpleNamespace(info={
            "pid": 2,
            "name": "large",
            "memory_info": SimpleNamespace(rss=600 * 1024 * 1024),
        }),
    ]
    monkeypatch.setattr(psutil, "process_iter", lambda attrs: processes)

    result = OptimizationEngine().optimize_memory()

    assert result["success"] is True
    assert "large (600.0 MB)" in result["message"]


def test_flush_dns_is_blocked_until_explicit_approval_flow():
    result = OptimizationEngine().execute("FLUSH_DNS")

    assert result["success"] is False
    assert "explicit approval flow" in result["message"]


def test_optimizer_returns_failure_for_unknown_action():
    result = OptimizationEngine().execute("NOT_AN_ACTION")

    assert result == {
        "success": False,
        "message": "Unknown action: NOT_AN_ACTION",
    }


def test_clear_temp_is_blocked_without_removing_files(
    tmp_path, monkeypatch
):
    import tempfile

    temp_file = tmp_path / "temp.txt"
    temp_file.write_text("temporary", encoding="utf-8")
    nested_dir = tmp_path / "folder"
    nested_dir.mkdir()
    nested_file = nested_dir / "keep.txt"
    nested_file.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))

    result = OptimizationEngine().execute("CLEAR_TEMP")

    assert result["success"] is False
    assert "explicit approval flow" in result["message"]
    assert temp_file.exists()
    assert nested_file.read_text(encoding="utf-8") == "keep"


def test_clear_temp_direct_method_is_also_blocked(tmp_path, monkeypatch):
    import tempfile

    temp_file = tmp_path / "keep.txt"
    temp_file.write_text("temporary", encoding="utf-8")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))

    result = OptimizationEngine().clear_temp()

    assert result["success"] is False
    assert "file-specific proposal" in result["message"]
    assert temp_file.read_text(encoding="utf-8") == "temporary"


def test_flush_dns_direct_method_is_also_blocked():
    result = OptimizationEngine().flush_dns()

    assert result == {
        "success": False,
        "message": (
            "DNS changes are disabled until they have a detailed "
            "proposal and explicit approval flow."
        ),
    }
