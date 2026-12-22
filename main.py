import sys
import time
from core.logger import Logger
from console_output import print_performance

start = time.perf_counter()

from PySide6.QtWidgets import QApplication

print_performance("Import PySide6", time.perf_counter() - start)

from app_ui import LaptopAI

print_performance("Import app_ui", time.perf_counter() - start)


def main():
    logger = Logger()
    t = time.perf_counter()

    try:
        app = QApplication(sys.argv)
        print_performance("QApplication", time.perf_counter() - t)

        t = time.perf_counter()
        window = LaptopAI()
        print_performance("LaptopAI init", time.perf_counter() - t)

        t = time.perf_counter()
        window.show()
        print_performance("Window show", time.perf_counter() - t)
        print_performance("Total startup", time.perf_counter() - start)

        sys.exit(app.exec())
    except Exception:
        logger.exception("Fatal application error")
        raise

if __name__ == "__main__":
    main()