import traceback


def print_performance(label, seconds):
    print(f"[PERF] {label}: {seconds:.2f}s")


def print_dashboard_updated():
    print("[Dashboard] Interfata actualizata cu succes")


def print_dashboard_error(error):
    print(f"[Dashboard ERROR] {error}")


def print_error(message, error=None):
    detail = f": {error}" if error is not None else ""
    print(f"[ERROR] {message}{detail}")


def print_module_error(module, error, message=None):
    detail = f"{message}: {error}" if message else str(error)
    print(f"[{module.upper()} ERROR] {detail}")
    traceback.print_exception(type(error), error, error.__traceback__)


def print_network_traffic(download, upload):
    print(f"Download: {download} | Upload: {upload}")


def print_backup_copied(path):
    print("Copiat:", path)


def print_backup_file_deleted(path):
    print("Sters din arhiva:", path)


def print_old_backup_deleted(path):
    print("Copie veche stearsa:", path)


def print_backup_monitoring_started():
    print("Monitorizare activa...")


def print_backup_source(path):
    print("Sursa:", path)


def print_backup_destination(path):
    print("Arhiva:", path)


def print_backup_monitoring_stopped():
    print("\nSe opreste monitorizarea...")
