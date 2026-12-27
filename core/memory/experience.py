import json
import threading
from pathlib import Path
from datetime import datetime
from utils.helpers import safe_load_json
from utils.paths import get_app_data_dir


class Experience:
    def __init__(self, logger=None, data_dir=None):
        self.logger = logger
        root = (
            Path(data_dir).resolve()
            if data_dir is not None
            else get_app_data_dir()
        )
        self.file = root / "memory" / "experiences.json"
        self._cache = None
        self._cache_signature = None
        self._lock = threading.RLock()

        self.file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if not self.file.exists():
            self.file.write_text(
                "[]",
                encoding="utf-8"
            )

    def _load(self):
        with self._lock:
            try:
                stat = self.file.stat()
                signature = (stat.st_mtime_ns, stat.st_size)
                if self._cache is not None and signature == self._cache_signature:
                    return list(self._cache)

                data = safe_load_json(self.file, default=[], strict=True)
                if not isinstance(data, list) or any(
                    not isinstance(item, dict)
                    or not {"timestamp", "issue", "action", "success"}.issubset(item)
                    for item in data
                ):
                    raise ValueError("Experience data has an invalid structure.")
                self._cache = data
                self._cache_signature = signature
                return list(data)
            except (OSError, ValueError, UnicodeError) as error:
                if self.logger is not None:
                    self.logger.exception("Could not read valid experience data")
                raise ValueError(f"Could not read experience data: {error}") from error

    def _save(self, data):
        with self._lock:
            temp_file = self.file.with_suffix(".tmp")
            try:
                with open(temp_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4, ensure_ascii=False)
                temp_file.replace(self.file)
                stat = self.file.stat()
                self._cache = list(data)
                self._cache_signature = (stat.st_mtime_ns, stat.st_size)
            except Exception:
                if self.logger is not None:
                    self.logger.exception("Could not save experience data")
                try:
                    temp_file.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    if self.logger is not None:
                        self.logger.warning(
                            f"Could not remove temporary experience file: {cleanup_error}"
                        )
                raise

    def record(
        self,
        issue,
        action,
        success,
        event_type="execution",
        metadata=None,
    ):
        with self._lock:
            experiences = self._load()

            record = {
                "timestamp": datetime.now().isoformat(),
                "issue": issue,
                "action": action,
                "success": success,
                "event_type": event_type,
            }
            if metadata is not None:
                record["metadata"] = metadata
            experiences.append(record)

            self._save(experiences)

    def get_all(self):
        with self._lock:
            return self._load()

    def get_stats(self, issue_code):
        with self._lock:
            experiences = self._load()

            matching = [
                e for e in experiences
                if e["issue"] == issue_code
                and e.get("event_type", "execution") == "execution"
            ]

            if not matching:
                return {
                    "count": 0,
                    "success_rate": 0
                }

            success_count = sum(
                1
                for e in matching
                if e["success"]
            )

            return {
                "count": len(matching),
                "success_rate": round(
                    (success_count / len(matching))
                    * 100,
                    1
                )
            }