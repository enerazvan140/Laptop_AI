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


def test_flush_dns_reports_failure_when_elevation_is_required(monkeypatch):
    import core.optimization.optimizer as optimizer_module

    monkeypatch.setattr(optimizer_module.os, "name", "nt")
    monkeypatch.setattr(
        optimizer_module.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1,
            stdout="",
            stderr="The requested operation requires elevation.",
        ),
    )

    result = OptimizationEngine().execute("FLUSH_DNS")

    assert result["success"] is False
    assert "administrator elevation is required" in result["message"]


def test_optimizer_returns_failure_for_unknown_action():
    result = OptimizationEngine().execute("NOT_AN_ACTION")

    assert result == {
        "success": False,
        "message": "Unknown action: NOT_AN_ACTION",
    }


def test_clear_temp_removes_files_without_touching_subdirectories(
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

    result = OptimizationEngine().clear_temp()

    assert result == {
        "success": True,
        "message": "Deleted 1 temporary files.",
    }
    assert not temp_file.exists()
    assert nested_file.read_text(encoding="utf-8") == "keep"


def test_clear_temp_reports_partial_deletion_failures(tmp_path, monkeypatch):
    import tempfile
    from pathlib import Path

    deleted_file = tmp_path / "deleted.txt"
    deleted_file.write_text("temporary", encoding="utf-8")
    locked_file = tmp_path / "locked.txt"
    locked_file.write_text("temporary", encoding="utf-8")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))

    original_unlink = Path.unlink

    def unlink_with_failure(path, *args, **kwargs):
        if path == locked_file:
            raise PermissionError("file is in use")
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", unlink_with_failure)

    result = OptimizationEngine().clear_temp()

    assert result == {
        "success": False,
        "message": "Deleted 1 temporary files. Could not delete 1 files.",
    }
    assert not deleted_file.exists()
    assert locked_file.exists()


def test_flush_dns_reports_timeout(monkeypatch):
    import core.optimization.optimizer as optimizer_module

    monkeypatch.setattr(optimizer_module.os, "name", "nt")

    def timeout(*args, **kwargs):
        raise optimizer_module.subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(optimizer_module.subprocess, "run", timeout)

    result = OptimizationEngine().flush_dns()

    assert result == {
        "success": False,
        "message": "DNS cache flush timed out.",
    }
