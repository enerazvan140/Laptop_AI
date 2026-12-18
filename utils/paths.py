import os
import sys
from pathlib import Path


def get_app_data_dir():
    if os.name == "nt":
        configured_base = os.environ.get("LOCALAPPDATA")
        base = (
            Path(configured_base)
            if configured_base
            else Path.home() / "AppData" / "Local"
        )
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        configured_base = os.environ.get("XDG_DATA_HOME")
        base = (
            Path(configured_base)
            if configured_base
            else Path.home() / ".local" / "share"
        )

    app_data_dir = base / "LaptopAI"
    app_data_dir.mkdir(parents=True, exist_ok=True)
    return app_data_dir
