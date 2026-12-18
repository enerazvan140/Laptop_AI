import sys
import time
from core.logger import Logger

start = time.perf_counter()

from PySide6.QtWidgets import QApplication

print(f"[PERF] Import PySide6: {time.perf_counter() - start:.2f}s")

from app_ui import LaptopAI

print(f"[PERF] Import app_ui: {time.perf_counter() - start:.2f}s")


def main():
    logger = Logger()
    t = time.perf_counter()

    try:
        app = QApplication(sys.argv)
        print(f"[PERF] QApplication: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        window = LaptopAI()
        print(f"[PERF] LaptopAI init: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        window.show()
        print(f"[PERF] Window show: {time.perf_counter() - t:.2f}s")
        print(f"[PERF] Total startup: {time.perf_counter() - start:.2f}s")

        sys.exit(app.exec())
    except Exception:
        logger.exception("Fatal application error")
        raise


if __name__ == "__main__":
    main()