import json
from pathlib import Path
from datetime import datetime


class History:
    def __init__(self):
        self.file = Path("data/history/history.json")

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
        try:
            with open(
                self.file,
                "r",
                encoding="utf-8"
            ) as f:
                return json.load(f)
        except Exception:
            return []

    def _save(self, data):
        with open(
            self.file,
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(
                data,
                f,
                indent=4,
                ensure_ascii=False
            )

    def add(self, action, details=""):
        history = self._load()

        history.append({
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "details": details
        })

        self._save(history)

    def get_all(self):
        return self._load()

    def get_last_action(self):
        history = self.get_all()

        if not history:
            return None

        return history[-1]
    