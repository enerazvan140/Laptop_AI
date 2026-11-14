import os
import shutil
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

SOURCE_DIR = os.path.expanduser("~/Desktop/Laptop_Ai")
BACKUP_DIR = os.path.expanduser("~/Desktop/Laptop_Ai_Arhiva")

EXCLUDED_DIRS = {
    "venv",
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache",
    ".mypy_cache",
    "cache",
    "temp",
    "logs"
}


def is_excluded(path):
    parts = set(os.path.normpath(path).split(os.sep))
    return bool(parts.intersection(EXCLUDED_DIRS))

ALLOWED_EXTENSIONS = {
    ".py",
    ".json",
    ".md",
    ".txt",
    ".yaml",
    ".yml"
}

def should_copy(path):
    if is_excluded(path):
        return False

    _, ext = os.path.splitext(path)
    return ext.lower() in ALLOWED_EXTENSIONS


def get_backup_path(src):
    rel = os.path.relpath(src, SOURCE_DIR)
    return os.path.join(BACKUP_DIR, rel)


def copy_file(src):
    if not should_copy(src):
        return

    dst = get_backup_path(src)

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)

    print("Copiat:", src)


class SyncHandler(FileSystemEventHandler):

    def on_created(self, event):
        if not event.is_directory:
            copy_file(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            copy_file(event.src_path)


for root, dirs, files in os.walk(SOURCE_DIR):
    dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]

    for file in files:
        path = os.path.join(root, file)
        copy_file(path)

observer = Observer()
observer.schedule(SyncHandler(), SOURCE_DIR, recursive=True)
observer.start()

print("Monitorizare activa...")

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    observer.stop()

observer.join()