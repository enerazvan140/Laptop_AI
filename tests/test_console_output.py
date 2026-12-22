from types import SimpleNamespace

from core.logger import Logger


def test_logger_error_is_printed_to_console(capsys):
    logger = Logger.__new__(Logger)
    setattr(
        logger,
        "logger",
        SimpleNamespace(
            name="LaptopAI",
            exception=lambda message: None,
        ),
    )

    logger.error("Network unavailable")

    assert capsys.readouterr().out == "[ERROR] Network unavailable\n"


def test_logger_exception_includes_exception_detail(capsys):
    logger = Logger.__new__(Logger)
    setattr(
        logger,
        "logger",
        SimpleNamespace(
            name="LaptopAI",
            exception=lambda message: None,
        ),
    )

    try:
        raise RuntimeError("connection refused")
    except RuntimeError:
        logger.exception("Network check failed")

    captured = capsys.readouterr()
    assert (
        captured.out
        == "[LAPTOPAI ERROR] Network check failed: connection refused\n"
    )
    assert "Traceback (most recent call last):" in captured.err
    assert "RuntimeError: connection refused" in captured.err
