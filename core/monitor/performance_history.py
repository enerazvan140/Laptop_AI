import json
import math
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from utils.paths import get_app_data_dir


class PerformanceHistory:
    def __init__(
        self,
        history_path=None,
        collection_interval: float = 2,
        save_interval: float = 30,
        retention_days: float = 30,
        max_records: int = 10_000,
    ):
        if collection_interval <= 0:
            raise ValueError("collection_interval must be greater than zero")
        if save_interval <= 0:
            raise ValueError("save_interval must be greater than zero")
        if retention_days <= 0:
            raise ValueError("retention_days must be greater than zero")
        if max_records < 1:
            raise ValueError("max_records must be greater than zero")

        self.collection_interval = collection_interval
        self.save_interval = save_interval
        self.retention_days = retention_days
        self.max_records = max_records
        self.history_path = (
            Path(history_path)
            if history_path is not None
            else get_app_data_dir()
            / "performance"
            / "performance_history.json"
        )
        self.history_path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._records = self._load_records()
        self._pending_records = []
        self._last_sample_time = None
        self._last_save_time = time.monotonic()
        self._closed = False

        retained = self._prune_records(self._records)
        if retained != self._records or not self.history_path.exists():
            self._write_records(retained)
        self._records = retained

    @staticmethod
    def _value(source, name, default: Any = 0):
        if isinstance(source, dict):
            return source.get(name, default)
        return getattr(source, name, default)

    @staticmethod
    def _to_utc(value):
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if not isinstance(value, datetime):
            raise TypeError("Snapshot timestamp must be a datetime or ISO string")
        if value.tzinfo is None:
            value = value.astimezone()
        return value.astimezone(timezone.utc)

    @classmethod
    def _timestamp(cls, snapshot):
        value = cls._value(snapshot, "timestamp")
        return cls._to_utc(value).isoformat()

    def _make_record(self, snapshot):
        network = self._value(snapshot, "network", {}) or {}
        if not isinstance(network, dict):
            network = {}
        battery = self._value(snapshot, "battery", {}) or {}
        if not isinstance(battery, dict):
            battery = {}
        if not network.get("available", True):
            download = 0
            upload = 0
        else:
            download = network.get(
                "download_speed",
                network.get("download_bytes_per_sec", 0),
            )
            upload = network.get(
                "upload_speed",
                network.get("upload_bytes_per_sec", 0),
            )

        cpu = float(self._value(snapshot, "cpu"))
        ram = float(self._value(snapshot, "ram"))
        disk = float(self._value(snapshot, "disk"))
        download = float(download)
        upload = float(upload)
        values = (cpu, ram, disk, download, upload)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Performance values must be finite numbers")
        if any(value < 0 or value > 100 for value in (cpu, ram, disk)):
            raise ValueError("CPU, RAM, and disk percentages must be between 0 and 100")

        return {
            "timestamp": self._timestamp(snapshot),
            "cpu": cpu,
            "ram": ram,
            "disk": disk,
            "battery": dict(battery),
            "download_bytes_per_sec": download,
            "upload_bytes_per_sec": upload,
        }

    def record(self, snapshot):
        with self._lock:
            self._ensure_open()
            now = time.monotonic()
            if (
                self._last_sample_time is not None
                and now - self._last_sample_time < self.collection_interval
            ):
                return False

            self._pending_records.append(self._make_record(snapshot))
            self._last_sample_time = now

            if now - self._last_save_time >= self.save_interval:
                self._flush_locked()
                self._last_save_time = now
            return True

    def _load_records(self):
        if not self.history_path.exists():
            return []

        try:
            with self.history_path.open("r", encoding="utf-8") as history_file:
                data = json.load(history_file)
            if not isinstance(data, dict) or not isinstance(data.get("records"), list):
                raise ValueError(
                    f"Invalid performance history format: {self.history_path}"
                )
            records = data["records"]
            if not all(
                isinstance(record, dict)
                and isinstance(record.get("timestamp"), str)
                for record in records
            ):
                raise ValueError(
                    f"Invalid performance history record: {self.history_path}"
                )
            return records
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
            invalid_path = self.history_path.with_name(
                self.history_path.name + ".invalid"
            )
            try:
                os.replace(self.history_path, invalid_path)
            except OSError:
                pass
            return []

    def _prune_records(self, records):
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        recent = []
        for record in records:
            if not isinstance(record, dict):
                continue
            try:
                timestamp = record["timestamp"]
                if self._to_utc(timestamp) < cutoff:
                    continue
                for name in (
                    "cpu",
                    "ram",
                    "disk",
                    "download_bytes_per_sec",
                    "upload_bytes_per_sec",
                ):
                    value = float(record[name])
                    if not math.isfinite(value):
                        raise ValueError
                if any(
                    float(record[name]) < 0
                    or float(record[name]) > 100
                    for name in ("cpu", "ram", "disk")
                ):
                    raise ValueError
                battery = record.get("battery", {})
                if battery is not None and not isinstance(battery, dict):
                    raise ValueError
                recent.append(record)
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
        recent.sort(key=lambda record: self._to_utc(record["timestamp"]))
        return recent[-self.max_records:]

    def _write_records(self, records):
        temporary_path = self.history_path.with_name(
            self.history_path.name + ".tmp"
        )
        with temporary_path.open("w", encoding="utf-8") as history_file:
            json.dump(
                {"records": records},
                history_file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
            history_file.write("\n")
            history_file.flush()
            os.fsync(history_file.fileno())
        os.replace(temporary_path, self.history_path)

    def _flush_locked(self):
        if not self._pending_records:
            return

        updated_records = self._prune_records(
            self._records + self._pending_records
        )
        self._write_records(updated_records)
        self._records = updated_records
        self._pending_records.clear()

    def flush(self):
        with self._lock:
            self._ensure_open()
            self._flush_locked()
            self._last_save_time = time.monotonic()

    def get_history(self, limit=None):
        if limit is not None and limit < 1:
            raise ValueError("limit must be greater than zero")

        with self._lock:
            self._ensure_open()
            records = self._prune_records(
                self._records + self._pending_records
            )
            if limit is not None:
                records = records[-limit:]
            return [dict(record) for record in records]

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._flush_locked()
            self._closed = True

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("PerformanceHistory is closed")
