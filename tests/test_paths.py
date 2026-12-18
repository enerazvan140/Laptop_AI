from pathlib import Path

from utils.paths import get_app_data_dir


def test_empty_local_app_data_uses_user_profile_fallback(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("LOCALAPPDATA", "")
    monkeypatch.setattr(Path, "home", lambda: home)

    app_data_dir = get_app_data_dir()

    assert app_data_dir == home / "AppData" / "Local" / "LaptopAI"
    assert app_data_dir.is_dir()
