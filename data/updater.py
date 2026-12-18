import json
from pathlib import Path
from datetime import datetime
from urllib.request import Request, urlopen

from utils.helpers import safe_load_json
from utils.paths import get_app_data_dir


class Updater:
    RELEASE_API_URL = (
        "https://api.github.com/repos/enerazvan140/Laptop_Ai/releases/latest"
    )
    RELEASE_PAGE_PREFIX = (
        "https://github.com/enerazvan140/Laptop_Ai/releases/"
    )

    def __init__(self, logger=None, data_dir=None):
        self.data_dir = (
            Path(data_dir).resolve()
            if data_dir is not None
            else get_app_data_dir() / "updater"
        )
        self.logger = logger

        self.version_file = self.data_dir / "version.json"
        self.history_file = self.data_dir / "update_history.json"

        self.current_version = "0.1.0"

        self.initialize_files()

    def initialize_files(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.version_file.exists():
            self.save_version(self.current_version)

        if not self.history_file.exists():
            self.history_file.write_text(
                "[]",
                encoding="utf-8"
            )

        self.current_version = self.get_version()

    def save_version(self, version):
        self.parse_version(version)

        data = {
            "version": version,
            "updated_at": datetime.now().isoformat()
        }

        self._save_json(self.version_file, data)
        self.current_version = version

        if self.logger is not None:
            self.logger.info(f"Application version saved: {version}")

    def get_version(self):
        try:
            data = safe_load_json(self.version_file, strict=True)
            if not isinstance(data, dict):
                raise ValueError("Updater version data has an invalid structure.")

            version = data.get("version")
            self.parse_version(version)
            return version
        except (OSError, ValueError, TypeError, UnicodeError) as error:
            if self.logger is not None:
                self.logger.exception("Could not read updater version")
            raise ValueError(f"Could not read updater version: {error}") from error

    @staticmethod
    def parse_version(version):
        if not isinstance(version, str):
            raise ValueError("Format versiune invalid.")
        parts = version.split(".")

        if len(parts) != 3:
            raise ValueError("Format versiune invalid.")

        if not all(part.isascii() and part.isdigit() for part in parts):
            raise ValueError("Versiunea trebuie sa fie numerica.")

        return tuple(int(part) for part in parts)

    def check_update(self, latest_version):
        current_version = self.get_version()
        current = self.parse_version(current_version)
        latest = self.parse_version(latest_version)

        return {
            "current_version": current_version,
            "latest_version": latest_version,
            "update_available": latest > current
        }

    def check_latest_release(self, timeout=5):
        request = Request(
            self.RELEASE_API_URL,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "Laptop-AI",
            },
        )
        with urlopen(request, timeout=timeout) as response:
            release = json.loads(response.read().decode("utf-8"))

        if not isinstance(release, dict):
            raise ValueError("GitHub release response is invalid.")

        tag = release.get("tag_name")
        release_url = release.get("html_url")
        if not isinstance(tag, str) or not isinstance(release_url, str):
            raise ValueError("GitHub release response is missing version data.")
        if not release_url.startswith(self.RELEASE_PAGE_PREFIX):
            raise ValueError("GitHub release URL is not valid for this project.")

        version = tag[1:] if tag.startswith("v") else tag
        result = self.check_update(version)
        result["release_url"] = release_url
        return result

    def _load_update_history(self):
        try:
            history = safe_load_json(self.history_file, strict=True)
            if not isinstance(history, list):
                raise ValueError("Update history has an invalid structure.")

            for entry in history:
                if not isinstance(entry, dict) or not {
                    "timestamp",
                    "old_version",
                    "new_version",
                }.issubset(entry):
                    raise ValueError("Update history has an invalid entry.")
                if not isinstance(entry["timestamp"], str):
                    raise ValueError("Update history has an invalid timestamp.")
                self.parse_version(entry["old_version"])
                self.parse_version(entry["new_version"])

            return history
        except (OSError, ValueError, TypeError, UnicodeError) as error:
            if self.logger is not None:
                self.logger.exception("Could not read valid update history")
            raise ValueError(f"Could not read update history: {error}") from error

    def record_update(self, old_version, new_version):
        self.parse_version(old_version)
        self.parse_version(new_version)
        history = self._load_update_history()

        history.append({
            "timestamp": datetime.now().isoformat(),
            "old_version": old_version,
            "new_version": new_version
        })

        self._save_json(self.history_file, history, ensure_ascii=False)

        if self.logger is not None:
            self.logger.info(
                f"Application update recorded: {old_version} -> {new_version}"
            )

    def _save_json(self, file_path, data, ensure_ascii=True):
        temp_file = file_path.with_suffix(".tmp")
        try:
            temp_file.write_text(
                json.dumps(data, indent=4, ensure_ascii=ensure_ascii),
                encoding="utf-8",
            )
            temp_file.replace(file_path)
        except Exception:
            if self.logger is not None:
                self.logger.exception(f"Could not save updater data to {file_path}")
            try:
                temp_file.unlink(missing_ok=True)
            except OSError as cleanup_error:
                if self.logger is not None:
                    self.logger.warning(
                        f"Could not remove temporary updater file: {cleanup_error}"
                    )
            raise

    def get_update_history(self):
        return self._load_update_history()