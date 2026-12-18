from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot


class MonitoringWorker(QObject):
    report_ready = Signal(dict)
    processes_ready = Signal(list)
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, ai):
        super().__init__()
        self.ai = ai

    @Slot()
    def run(self):
        try:
            if hasattr(self.ai, "get_system_report"):
                report = self.ai.get_system_report()
            else:
                snapshot = self.ai.get_snapshot()
                issues = self.ai.get_issues()
                recommendations = self.ai.get_recommendations()
                report = {
                    "snapshot": snapshot,
                    "issues": issues,
                    "recommendations": recommendations,
                    "health": self.ai.get_health_score(),
                    "status": self.ai.get_system_status(),
                }

            self.report_ready.emit(report)

            if (
                hasattr(self.ai, "get_auto_fix")
                and self.ai.get_auto_fix()
                and hasattr(self.ai, "auto_fix")
            ):
                if hasattr(self.ai, "reset_fixed_issues"):
                    self.ai.reset_fixed_issues(report["issues"])
                fixes = self.ai.auto_fix(report["issues"])
                if any(
                    fix["result"].get("success")
                    for fix in fixes
                    if isinstance(fix.get("result"), dict)
                ):
                    report = self.ai.get_system_report()
                    self.report_ready.emit(report)

            processes = (
                self.ai.get_processes()[:5]
                if hasattr(self.ai, "get_processes")
                else []
            )
            self.processes_ready.emit(processes)
            report["processes"] = processes
            self.finished.emit(report)
        except Exception as error:
            logger = getattr(self.ai, "logger", None)
            if logger is not None:
                logger.exception("System monitoring failed")
            self.error.emit(str(error))


class MonitoringService(QObject):
    report_updated = Signal(dict)
    processes_updated = Signal(list)
    error = Signal(str)
    shutdown_complete = Signal()

    def __init__(self, ai, parent=None):
        super().__init__(parent)
        self.ai = ai
        self.latest_report = None
        self._thread = None
        self._worker = None
        self._stopping = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        interval = (
            ai.get_refresh_interval()
            if hasattr(ai, "get_refresh_interval")
            else 2000
        )
        self.set_refresh_interval(interval)
        QTimer.singleShot(0, self.refresh)

    @property
    def is_running(self):
        return self._thread is not None and self._thread.isRunning()

    def set_refresh_interval(self, interval):
        if interval > 0 and not self._stopping:
            self.timer.start(interval)

    def refresh(self):
        if self._stopping or self._thread is not None:
            return

        self._thread = QThread(self)
        self._worker = MonitoringWorker(self.ai)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.report_ready.connect(self.on_report_ready)
        self._worker.processes_ready.connect(self.processes_updated)
        self._worker.finished.connect(self.on_report_complete)
        self._worker.error.connect(self.error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self.on_thread_finished)
        self._thread.start()

    @Slot(dict)
    def on_report_ready(self, report):
        self.latest_report = report
        self.report_updated.emit(report)

    @Slot(dict)
    def on_report_complete(self, report):
        self.latest_report = report

    @Slot()
    def on_thread_finished(self):
        self._thread = None
        self._worker = None
        if self._stopping:
            self.shutdown_complete.emit()

    def stop(self):
        self._stopping = True
        self.timer.stop()
        if self.is_running:
            thread = self._thread
            if thread is not None:
                thread.quit()
                if not thread.wait(5000):
                    return False
        return True
