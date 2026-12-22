import logging
import sys
from logging.handlers import RotatingFileHandler
from console_output import print_error, print_module_error
from utils.paths import get_app_data_dir


class Logger:

    def __init__(self):
        log_dir = get_app_data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        log_file = log_dir / "laptop_ai.log"

        self.logger = logging.getLogger("LaptopAI")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False

        if not self.logger.handlers:
            handler = RotatingFileHandler(
                log_file,
                maxBytes=2 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8"
            )

            formatter = logging.Formatter(
                "%(asctime)s | %(levelname)s | %(message)s"
            )

            handler.setFormatter(formatter)
            self.logger.addHandler(handler)

    def info(self, message):
        self.logger.info(message)

    def warning(self, message):
        self.logger.warning(message)

    def error(self, message):
        underlying_error = getattr(self.logger, "error", None)
        if underlying_error is not None:
            underlying_error(message)
        print_error(message)

    def debug(self, message):
        self.logger.debug(message)

    def exception(self, message):
        self.logger.exception(message)
        error = sys.exc_info()[1]
        if error is None:
            print_error(message)
        else:
            print_module_error(self.logger.name, error, message)