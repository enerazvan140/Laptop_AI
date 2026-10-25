import json
from pathlib import Path
from datetime import datetime


class Experience:
    def __init__(self):
        self.file = Path(
            "data/memory/experiences.json"
        )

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

    def record(
        self,
        issue,
        action,
        success
    ):
        experiences = self._load()

        experiences.append({
            "timestamp": datetime.now().isoformat(),
            "issue": issue,
            "action": action,
            "success": success
        })

        self._save(experiences)

    def get_all(self):
        return self._load()

    def get_stats(self, issue_code):
        experiences = self._load()

        matching = [
            e for e in experiences
            if e["issue"] == issue_code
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