import shutil

from watchdog.events import DirDeletedEvent

import backup_laptop_ai


def test_sync_project_flattens_files_and_keeps_duplicate_names(tmp_path, monkeypatch):
    source = tmp_path / "source"
    backup = tmp_path / "backup"
    (source / "first").mkdir(parents=True)
    (source / "second").mkdir()
    (source / "first" / "shared.txt").write_text("first")
    (source / "second" / "shared.txt").write_text("second")
    (source / "root.txt").write_text("root")
    (source / "tests").mkdir()
    (source / "tests" / "test_example.py").write_text("test")

    monkeypatch.setattr(backup_laptop_ai, "SOURCE_DIR", str(source))
    monkeypatch.setattr(backup_laptop_ai, "BACKUP_DIR", str(backup))

    backup_laptop_ai.sync_project()

    assert {path.name for path in backup.iterdir()} == {
        "first%2Fshared.txt",
        "second%2Fshared.txt",
        "root.txt",
    }
    assert (backup / "first%2Fshared.txt").read_text() == "first"
    assert (backup / "second%2Fshared.txt").read_text() == "second"


def test_deleting_source_directory_removes_its_flattened_files(tmp_path, monkeypatch):
    source = tmp_path / "source"
    backup = tmp_path / "backup"
    directory = source / "nested"
    directory.mkdir(parents=True)
    (directory / "file.txt").write_text("content")
    monkeypatch.setattr(backup_laptop_ai, "SOURCE_DIR", str(source))
    monkeypatch.setattr(backup_laptop_ai, "BACKUP_DIR", str(backup))

    backup_laptop_ai.sync_project()
    directory_path = str(directory)
    shutil.rmtree(directory)
    backup_laptop_ai.SyncHandler().on_deleted(
        DirDeletedEvent(directory_path)
    )

    assert list(backup.iterdir()) == []
