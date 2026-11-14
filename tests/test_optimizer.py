from core.optimization.optimizer import OptimizationEngine


def test_optimizer_executes_known_actions():
    optimizer = OptimizationEngine()

    for action in (
        "OPTIMIZE_MEMORY",
        "FLUSH_DNS",
        "OPTIMIZE_STARTUP",
        "OPTIMIZE_DISK",
    ):
        assert optimizer.execute(action)["success"] is True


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
