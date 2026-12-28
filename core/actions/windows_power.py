import os
import re
import subprocess
from dataclasses import dataclass


_GUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def is_valid_power_plan_guid(value):
    return isinstance(value, str) and _GUID_PATTERN.fullmatch(value) is not None


@dataclass(frozen=True)
class PowerPlan:
    guid: str
    name: str

    def to_dict(self):
        return {"guid": self.guid, "name": self.name}


class WindowsPowerPlanAdapter:
    """Reads and changes only the active power scheme using fixed powercfg calls."""

    def _run(self, arguments):
        if os.name != "nt":
            raise OSError("Power plan management is available only on Windows.")

        result = subprocess.run(
            ["powercfg", *arguments],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            shell=False,
        )
        if result.returncode != 0:
            message = (result.stderr or result.stdout).strip()
            raise OSError(
                message or f"powercfg exited with code {result.returncode}."
            )
        return result.stdout

    @staticmethod
    def _guid_from_text(text):
        match = _GUID_PATTERN.search(text)
        if match is None:
            raise ValueError("Windows returned no valid power plan identifier.")
        return match.group(0).lower()

    def get_power_plans(self):
        output = self._run(["/list"])
        plans = []
        for line in output.splitlines():
            match = _GUID_PATTERN.search(line)
            if match is None:
                continue

            remainder = line[match.end():].strip()
            if remainder.endswith("*"):
                remainder = remainder[:-1].strip()
            name = remainder.strip().strip("()").strip()
            plans.append(PowerPlan(match.group(0).lower(), name or match.group(0)))

        if not plans:
            raise ValueError("Windows returned no installed power plans.")
        return plans

    def get_active_power_plan(self):
        output = self._run(["/getactivescheme"])
        guid = self._guid_from_text(output)
        plan = next(
            (candidate for candidate in self.get_power_plans()
             if candidate.guid == guid),
            None,
        )
        return plan or PowerPlan(guid=guid, name=guid)

    def set_active_power_plan(self, guid):
        if not is_valid_power_plan_guid(guid):
            raise ValueError("A valid Windows power plan identifier is required.")
        self._run(["/setactive", guid.lower()])
