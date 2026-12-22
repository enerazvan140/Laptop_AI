import os
import shutil
import time

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


SOURCE_DIR = os.path.abspath(os.path.expanduser("~/Desktop/Laptop_Ai"))
BACKUP_DIR = os.path.abspath(os.path.expanduser("~/Desktop/Laptop_Ai_Arhiva"))

EXCLUDED_DIRS = {
    "venv",
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "cache",
    "temp",
    "tmp",
    "logs",
    "build",
    "dist",
}

EXCLUDED_FILE_EXTENSIONS = {
    ".pyc",
    ".pyo",
    ".tmp",
    ".bak",
    ".log",
}


def is_excluded(path):
    """Check each path component so excluded directories never leak into backup."""
    absolute_path = os.path.abspath(path)
    try:
        relative_path = os.path.relpath(absolute_path, SOURCE_DIR)
    except ValueError:
        return True

    if relative_path == os.pardir or relative_path.startswith(os.pardir + os.sep):
        return True

    parts = os.path.normpath(relative_path).split(os.sep)
    if any(part.lower() in EXCLUDED_DIRS for part in parts):
        return True

    if os.path.isfile(absolute_path):
        return os.path.splitext(relative_path)[1].lower() in EXCLUDED_FILE_EXTENSIONS

    return False


def should_copy(path):
    return os.path.isfile(path) and not is_excluded(path)


def get_backup_path(src):
    relative_path = os.path.relpath(os.path.abspath(src), SOURCE_DIR)
    return os.path.abspath(os.path.join(BACKUP_DIR, relative_path))


def is_inside_backup(path):
    absolute_path = os.path.abspath(path)
    try:
        return os.path.commonpath((absolute_path, BACKUP_DIR)) == BACKUP_DIR
    except ValueError:
        return False


def copy_file(src):
    if not should_copy(src):
        return False

    dst = get_backup_path(src)
    if not is_inside_backup(dst):
        return False

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    print("Copiat:", src)
    return True


def remove_backup_file(path):
    dst = get_backup_path(path)
    if is_inside_backup(dst) and os.path.isfile(dst):
        os.remove(dst)
        print("Sters din arhiva:", dst)


def remove_backup_directory(path):
    dst = get_backup_path(path)
    if is_inside_backup(dst) and os.path.isdir(dst):
        shutil.rmtree(dst)
        print("Folder sters din arhiva:", dst)


class SyncHandler(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory:
            copy_file(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            copy_file(event.src_path)

    def on_deleted(self, event):
        if event.is_directory:
            remove_backup_directory(event.src_path)
        else:
            remove_backup_file(event.src_path)

    def on_moved(self, event):
        if event.is_directory:
            remove_backup_directory(event.src_path)
            if is_excluded(event.dest_path):
                return

            for root, dirs, files in os.walk(os.fsdecode(event.dest_path)):
                dirs[:] = [name for name in dirs if name not in EXCLUDED_DIRS]
                for name in files:
                    copy_file(os.path.join(root, name))
        else:
            remove_backup_file(event.src_path)
            copy_file(event.dest_path)


def sync_project():
    if not os.path.isdir(SOURCE_DIR):
        raise FileNotFoundError("Directorul sursa nu exista: " + SOURCE_DIR)

    os.makedirs(BACKUP_DIR, exist_ok=True)
    copied_destinations = set()

    for root, dirs, files in os.walk(SOURCE_DIR):
        dirs[:] = [
            name
            for name in dirs
            if name not in EXCLUDED_DIRS
        ]

        for name in files:
            src = os.path.join(root, name)
            if copy_file(src):
                copied_destinations.add(os.path.normcase(get_backup_path(src)))

    for root, dirs, files in os.walk(BACKUP_DIR, topdown=False):
        for name in files:
            dst = os.path.normcase(os.path.abspath(os.path.join(root, name)))
            if dst not in copied_destinations:
                os.remove(dst)
                print("Copie veche stearsa:", dst)

        for name in dirs:
            directory = os.path.join(root, name)
            if not os.listdir(directory):
                os.rmdir(directory)


def main():
    sync_project()

    observer = Observer()
    observer.schedule(SyncHandler(), SOURCE_DIR, recursive=True)
    observer.start()

    print("Monitorizare activa...")
    print("Sursa:", SOURCE_DIR)
    print("Arhiva:", BACKUP_DIR)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nSe opreste monitorizarea...")
        observer.stop()

    observer.join()


if __name__ == "__main__":
    main()
