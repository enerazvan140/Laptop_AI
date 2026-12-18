from data.updater import Updater
import json
from io import BytesIO

import pytest


def test_updater_checks_and_records_version_updates(tmp_path, monkeypatch):
    updater = Updater(data_dir=tmp_path)

    updater.save_version("1.0.0")
    updater.record_update("1.0.0", "1.1.0")
    updater.save_version("1.1.0")

    assert updater.get_version() == "1.1.0"
    assert updater.check_update("1.2.0")["update_available"] is True
    assert updater.check_update("1.0.0")["update_available"] is False

    history = updater.get_update_history()
    assert len(history) == 1
    assert history[0]["old_version"] == "1.0.0"
    assert history[0]["new_version"] == "1.1.0"


def test_updater_rejects_invalid_version_format(tmp_path):
    updater = Updater(data_dir=tmp_path)

    with pytest.raises(ValueError, match="Format versiune invalid"):
        updater.check_update("latest")


def test_updater_uses_user_data_directory_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr("data.updater.get_app_data_dir", lambda: tmp_path)

    updater = Updater()

    assert updater.data_dir == tmp_path / "updater"
    assert updater.version_file.exists()
    assert updater.history_file.exists()


def test_corrupt_updater_version_is_reported_without_replacement(tmp_path):
    updater = Updater(data_dir=tmp_path)
    updater.version_file.write_text("{bad json", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not read updater version"):
        updater.get_version()

    assert updater.version_file.read_text(encoding="utf-8") == "{bad json"


def test_corrupt_update_history_is_not_treated_as_empty_or_overwritten(tmp_path):
    updater = Updater(data_dir=tmp_path)
    updater.history_file.write_text("{bad json", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not read update history"):
        updater.record_update("1.0.0", "1.1.0")

    assert updater.history_file.read_text(encoding="utf-8") == "{bad json"


def test_updater_checks_latest_github_release_without_marking_it_installed(
    tmp_path, monkeypatch
):
    updater = Updater(data_dir=tmp_path)
    updater.save_version("1.0.0")
    release_data = {
        "tag_name": "v1.1.0",
        "html_url": (
            "https://github.com/enerazvan140/Laptop_Ai/releases/tag/v1.1.0"
        ),
    }

    class Response(BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    monkeypatch.setattr(
        "data.updater.urlopen",
        lambda request, timeout: Response(json.dumps(release_data).encode()),
    )

    status = updater.check_latest_release()

    assert status["update_available"] is True
    assert status["latest_version"] == "1.1.0"
    assert status["release_url"] == release_data["html_url"]
    assert updater.get_version() == "1.0.0"
