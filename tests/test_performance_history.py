import json
import time
from datetime import datetime, timedelta, timezone
import pytest

from core.models.snapshot import Snapshot
from core.monitor.performance_history import PerformanceHistory


def make_snapshot(timestamp, cpu):
    return Snapshot(
        cpu=cpu,
        ram=40,
        disk=60,
        timestamp=timestamp,
        network={
            "download_speed": 2048,
            "upload_speed": 512,
        },
        battery={
            "available": True,
            "percent": 80,
        },
    )


def test_history_batches_samples_and_recovers_after_restart(tmp_path):
    history_path = tmp_path / "performance_history.json"
    now = datetime.now(timezone.utc)
    history = PerformanceHistory(
        history_path=history_path,
        collection_interval=0.02,
        save_interval=0.05,
    )
    history._last_save_time = time.monotonic()

    assert history.record(make_snapshot(now, 10))
    assert not history.record(make_snapshot(now, 11))
    time.sleep(0.025)
    assert history.record(make_snapshot(now + timedelta(seconds=2), 20))

    with history_path.open("r", encoding="utf-8") as history_file:
        assert json.load(history_file)["records"] == []

    time.sleep(0.03)
    assert history.record(make_snapshot(now + timedelta(seconds=4), 30))

    with history_path.open("r", encoding="utf-8") as history_file:
        assert len(json.load(history_file)["records"]) == 3

    history.close()
    restored = PerformanceHistory(history_path=history_path)
    records = restored.get_history()
    assert [record["cpu"] for record in records] == [10, 20, 30]
    assert records[0]["download_bytes_per_sec"] == 2048
    assert records[0]["upload_bytes_per_sec"] == 512
    assert records[0]["battery"]["percent"] == 80
    restored.close()


def test_history_prunes_expired_records_and_enforces_maximum(tmp_path):
    history = PerformanceHistory(
        history_path=tmp_path / "performance_history.json",
        collection_interval=0.001,
        save_interval=0.001,
        max_records=2,
    )
    now = datetime.now(timezone.utc)
    timestamps = [
        now - timedelta(days=31),
        now - timedelta(seconds=2),
        now - timedelta(seconds=1),
        now,
    ]

    for cpu, timestamp in enumerate(timestamps):
        time.sleep(0.002)
        history.record(make_snapshot(timestamp, cpu))

    history.close()

    restored = PerformanceHistory(
        history_path=tmp_path / "performance_history.json",
        max_records=2,
    )
    records = restored.get_history()
    assert [record["cpu"] for record in records] == [2, 3]
    assert len(records) <= 2
    restored.close()


def test_history_rejects_nonfinite_values(tmp_path):
    history = PerformanceHistory(
        history_path=tmp_path / "performance_history.json"
    )
    invalid = make_snapshot(datetime.now(timezone.utc), float("nan"))

    with pytest.raises(ValueError, match="finite"):
        history.record(invalid)

    history.close()


def test_history_rejects_out_of_range_percentages(tmp_path):
    history = PerformanceHistory(
        history_path=tmp_path / "performance_history.json"
    )
    invalid = make_snapshot(datetime.now(timezone.utc), 101)

    with pytest.raises(ValueError, match="between 0 and 100"):
        history.record(invalid)

    history.close()


def test_history_ignores_malformed_records_during_pruning(tmp_path):
    history_path = tmp_path / "performance_history.json"
    history_path.write_text(
        json.dumps({
            "records": [
                {"timestamp": "not-a-timestamp", "cpu": 20},
                {"cpu": 30},
                "invalid",
            ]
        }),
        encoding="utf-8",
    )

    history = PerformanceHistory(
        history_path=history_path,
        collection_interval=0.001,
    )

    assert history.get_history() == []
    history.close()
