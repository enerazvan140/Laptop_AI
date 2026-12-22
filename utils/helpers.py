import json
import math
from pathlib import Path


# ------------------------------------------
# PERCENTAGE
# ------------------------------------------

def clamp_percentage(value):
    """
    Limiteaza o valoare intre 0 si 100.
    """

    try:
        value = float(value)

        if not math.isfinite(value):
            return 0.0

        return max(0.0, min(100.0, value))

    except (ValueError, TypeError, OverflowError):
        return 0.0


def format_percentage(value):
    """
    Formateaza procentele pentru interfata.
    """

    value = clamp_percentage(value)

    return f"{value:.1f}%"


# ------------------------------------------
# MEMORY AND DISK
# ------------------------------------------

def format_bytes(size):
    """
    Converteste bytes in KB, MB, GB sau TB.
    """

    try:
        size = float(size)

        if not math.isfinite(size) or size < 0:
            return "N/A"

    except (ValueError, TypeError, OverflowError):
        return "N/A"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]

    for unit in units[:-1]:

        if size < 1024:
            return f"{size:.2f} {unit}"

        size /= 1024

    return f"{size:.2f} PB"


# ------------------------------------------
# BATTERY
# ------------------------------------------

def format_battery_time(seconds):
    """
    Formateaza timpul ramas al bateriei.
    """

    try:
        if seconds is None:
            return "Necunoscut"

        seconds = float(seconds)

        if seconds >= 4294967294:
            return "Necunoscut"

        if not math.isfinite(seconds) or seconds < 0:
            return "Necunoscut"

        total_seconds = int(seconds)

        hours, remaining = divmod(total_seconds, 3600)
        minutes = remaining // 60

        return f"{hours}h {minutes}min"

    except (ValueError, TypeError, OverflowError):
        return "Necunoscut"


# ------------------------------------------
# JSON
# ------------------------------------------

def safe_load_json(file_path, default=None, strict=False):
    """
    Citeste un fisier JSON si gestioneaza erorile.
    """

    if default is None:
        default = {}

    path = Path(file_path)

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    except (OSError, json.JSONDecodeError, UnicodeError):
        if strict:
            raise
        return default


# ------------------------------------------
# TEXT
# ------------------------------------------

def safe_text(value, default="N/A"):
    """
    Converteste o valoare in text.
    """

    if value is None:
        return default

    text = str(value).strip()

    if not text:
        return default

    return text


# ------------------------------------------
# SYSTEM STATUS
# ------------------------------------------

def get_status_color(status):
    """
    Returneaza culoarea pentru starea sistemului.
    """

    colors = {
        "Excellent": "#00C853",
        "Good": "#64DD17",
        "Warning": "#FFAB00",
        "Critical": "#D50000"
    }

    return colors.get(status, "#808080")