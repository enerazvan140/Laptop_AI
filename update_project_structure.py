"""Generate and optionally watch the project structure documentation.

Run:
    python update_project_structure.py

Watch for changes:
    python update_project_structure.py --watch
"""

from __future__ import annotations

import argparse
import ast
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "project_structure.txt"

EXCLUDED_NAMES = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    ".venv",
    "venv",
}

FOLDER_ROLES = {
    "core": ("Nucleu al aplicatiei", "Contine motorul principal al aplicatiei, impreuna cu modulele de monitorizare, diagnosticare, baza de cunostinte, memorie, modele de date si optimizare."),
    "core/diagnostics": ("Diagnosticare automata", "Analizeaza valorile colectate de sistem pentru a identifica probleme de utilizare CPU, memorie RAM, baterie, spatiu pe disc si conectivitate la retea."),
    "core/knowledge": ("Baza de cunostinte", "Pastreaza definirile problemelor cunoscute, solutiile recomandate, codurile problemelor si regulile folosite pentru asocierea recomandarilor."),
    "core/memory": ("Memorie si istoric", "Gestioneaza memoria persistenta a aplicatiei: actiunile executate, rezultatele optizarii si experientele utile pentru deciziile viitoare."),
    "core/models": ("Modele de date", "Defineste clasele utilizate pentru reprezentarea problemelor detectate, recomandarilor, instantaneeelor sistemului si informatiilor asociate."),
    "core/monitor": ("Monitorizare sistem", "Colecteaza in timp real date despre procesor, memorie, procese, baterie, disc, retea si istoricul performantei sistemului."),
    "core/optimization": ("Motor de optimizare", "Executa actiuni administrative si de curatare, cum ar fi eliberarea memoriei, curatarea fisierelor temporare si resetarea configurarii retelei."),
    "data": ("Date persistente ale aplicatiei", "Contine toate informatiile salvate local de aplicatie pentru istoric, memorie, jurnale si actualizari."),
    "data/history": ("Istoric actiuni", "Pastreaza intrarile despre actiunile utilizatorului si actiunile automate intr-un fisier JSON reutilizat la repornirea aplicatiei."),
    "data/knowledge": ("Date locale de cunostinte", "Director rezervat pentru resursele locale necesare bazei de cunostinte si pentru extinderea informatiilor disponibile offline."),
    "data/logs": ("Jurnale de executie", "Contine logurile aplicatiei, inclusiv erorile, avertizarile si evenimentele utile pentru depanare."),
    "data/memory": ("Memorie persistenta AI", "Pastreaza rezultatele anterioare ale operatiilor de optimizare pentru statistici si imbunatatirea recomandarilor."),
    "performance": ("Istoric performanta", "Pastreaza valorile istorice ale utilizarii resurselor pentru reconstruierea graficelor afisate in interfata."),
    "tests": ("Teste automate pytest", "Verifica modulele principale, interfata, diagnosticele, memoria, monitorizarea, optimizarea, actualizarea si comportamentul aplicatiei."),
    "ui": ("Interfata utilizator desktop", "Contine paginile PySide6, componentele vizuale, serviciul de monitorizare si graficele utilizate pentru prezentarea datelor."),
    "ui/charts": ("Grafice de performanta", "Contine widget-urile grafice care afiseaza evolutia procesorului, memoriei RAM, discului, bateriei si traficului de retea."),
    "utils": ("Utilitare comune", "Contine functii reutilizabile pentru cale, validare, formatare, incarcare sigura JSON si conversii de valori."),
    ".vscode": ("Configurare dezvoltare VS Code", "Contine configurari pentru lansare, activitati automate si preferintele workspace folosite in timpul dezvoltarii."),
}

FILE_DESCRIPTIONS = {
    "main.py": ("Punct de intrare al aplicatiei", "Initializeaza loggingul, PySide6 si QApplication, creeaza fereastra principala LaptopAI si executa bucla de evenimente Qt."),
    "app_ui.py": ("Controlorul ferestrei principale", "Construeste interfata desktop, organizeaza taburile Dashboard, Assistant, History si Settings si coordoneaza motorul AI cu serviciul de monitorizare."),
    "console_output.py": ("Afisare in consola", "Formateaza si afiseaza timpii de pornire, actualizari, erori si alte informatii utile pentru executarea si depanarea aplicatiei."),
    "backup_laptop_ai.py": ("Utilitar pentru backup", "Creeaza o copie de siguranta a fisierelor sursa, datelor si configurarii proiectului, excluzand elementele temporare sau generate."),
    "save_project.bat": ("Script Windows pentru Git", "Deschide o linie de comanda in directorul proiectului si automatizeaza adaugarea modificarilor, commit-ul si confirmarea rezultatelor."),
    "pyproject.toml": ("Configurare build si proiect", "Defineste numele si versiunea pachetului, dependentele, modulele instalabile, scriptul laptop-ai, datele packageData si optiunile pytest."),
    "requirements.txt": ("Lista dependintelor runtime", "Listeaza bibliotecile externe necesare: PySide6 pentru interfata, psutil pentru sistem, pytest pentru teste si watchdog pentru monitorizare."),
    ".gitignore": ("Configurare Git ignore", "Specifică fisierele si directoarele care nu trebuie salvate in repository, precum cache-uri, medii locale si rezultate generate."),
    "project_structure.txt": ("Documentatie arbore proiect", "Contine structura ierarhica completa a proiectului, impreuna cu rolul si descrierea fiecarei componente."),
    "update_project_structure.py": ("Generator automat al structurii", "Scaneaza proiectul, determina rolurile si descrierile, genereaza arborele cu ramuri si actualizeaza documentatia la modificari."),
    "launch.json": ("Configurare lansare VS Code", "Defineste configuratiile folosite de VS Code pentru executarea si depanarea fisierelor Python ale aplicatiei."),
    "settings.json": ("Setari workspace VS Code", "Pastreaza preferintele editorului, interpretului Python si configurarii workspace pentru acest proiect."),
    "tasks.json": ("Automatizari VS Code", "Definește activitatile care pornesc monitorizarea, regenerarea structurii sau alte comenzi ale proiectului."),
}


def is_excluded(path: Path) -> bool:
    return any(part in EXCLUDED_NAMES for part in path.relative_to(ROOT).parts)


def python_description(path: Path) -> str:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return "Fisier Python al proiectului."

    if ast.get_docstring(tree):
        return ast.get_docstring(tree).strip().splitlines()[0]

    classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
    functions = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    names = classes or functions
    if names:
        return "Defineste: " + ", ".join(names[:5]) + "."
    return "Fisier Python al proiectului."


def json_description(path: Path) -> str:
    names = {
        "problems.json": ("Baza problemelor", "Contine problemele cunoscute si codurile asociate."),
        "solutions.json": ("Baza solutiilor", "Contine solutiile si recomandarile pentru probleme."),
        "history.json": ("Istoric aplicatie", "Pastreaza actiunile si evenimentele inregistrate."),
        "experiences.json": ("Memorie AI", "Pastreaza experientele de optimizare si rezultatele lor."),
        "performance_history.json": ("Serii performanta", "Pastreaza valorile istorice ale CPU, RAM, disc, baterie si retea."),
    }
    return names.get(path.name, ("Date JSON", "Contine date persistente utilizate de aplicatie."))[1]


def describe_file(path: Path) -> tuple[str, str]:
    relative = path.relative_to(ROOT)
    if path.name in FILE_DESCRIPTIONS:
        return FILE_DESCRIPTIONS[path.name]
    if path.suffix == ".py":
        if "tests" in relative.parts:
            return ("Test automat", "Verifica un modul sau un comportament al aplicatiei.")
        return ("Modul Python", python_description(path))
    if path.suffix == ".json":
        return ("Date JSON", json_description(path))
    if path.suffix == ".pyc":
        return ("Fisier compilat", "Bytecode Python generat automat.")
    if path.suffix in {".log", ".txt"}:
        return ("Fisier de date", "Pastreaza informatii generate de aplicatie sau documentatia proiectului.")
    if path.suffix == ".bat":
        return ("Script Windows", "Automatizeaza o operatiune din proiect.")
    return ("Fisier proiect", "Face parte din structura proiectului.")


def describe_folder(path: Path) -> tuple[str, str]:
    relative = path.relative_to(ROOT).as_posix()
    if relative in FOLDER_ROLES:
        return FOLDER_ROLES[relative]
    return ("Director", "Gruparea fisierelor aferente unei parti a proiectului.")


def generate() -> None:
    lines = [
        "Laptop_Ai/",
        "# Rol: Radacina proiectului",
        "# Descriere: Aplicatie desktop Python pentru monitorizarea, diagnosticarea si optimizarea laptopurilor Windows.",
    ]

    def get_children(directory: Path) -> list[Path]:
        return sorted(
            (
                path
                for path in directory.iterdir()
                if path != OUTPUT
                and not is_excluded(path)
            ),
            key=lambda item: (
                not item.is_dir(),
                item.name.lower(),
            ),
        )

    def add_node(path: Path, prefix: str, is_last: bool) -> None:
        branch = "└── " if is_last else "├── "
        name = path.name + "/" if path.is_dir() else path.name
        lines.append(prefix + branch + name)

        if path.is_dir():
            role, description = describe_folder(path)
        else:
            role, description = describe_file(path)

        metadata_prefix = prefix + ("    " if is_last else "│   ")
        lines.append(metadata_prefix + "# Rol: " + role)
        lines.append(metadata_prefix + "# Descriere: " + description)

        if path.is_dir():
            children = get_children(path)
            child_prefix = prefix + ("    " if is_last else "│   ")
            for index, child in enumerate(children):
                add_node(
                    child,
                    child_prefix,
                    index == len(children) - 1,
                )

    children = get_children(ROOT)
    for index, child in enumerate(children):
        add_node(child, "", index == len(children) - 1)

    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Actualizat: {OUTPUT}")


def watch() -> None:
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError as error:
        raise SystemExit("Watch mode necesita pachetul watchdog.") from error

    class ProjectStructureHandler(FileSystemEventHandler):
        def __init__(self) -> None:
            self.last_generated = 0.0

        def on_any_event(self, event) -> None:
            if event.is_directory:
                path = Path(event.src_path)
                if path == OUTPUT or is_excluded(path):
                    return
            else:
                path = Path(event.src_path)
                if path == OUTPUT or is_excluded(path):
                    return

            now = time.monotonic()
            if now - self.last_generated < 0.25:
                return
            self.last_generated = now
            generate()

    observer = Observer()
    observer.schedule(ProjectStructureHandler(), str(ROOT), recursive=True)
    observer.start()
    print("Monitorizare activa. Apasa Ctrl+C pentru oprire.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def main() -> None:
    parser = argparse.ArgumentParser(description="Genereaza documentatia structurii proiectului.")
    parser.add_argument("--watch", action="store_true", help="Actualizeaza automat la schimbari.")
    args = parser.parse_args()

    generate()
    if args.watch:
        watch()


if __name__ == "__main__":
    main()
