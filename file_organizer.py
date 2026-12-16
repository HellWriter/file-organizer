"""Auto File Organizer - standalone, standard-library-only sorter.

Usage:
    python file_organizer.py            # organize ~/Downloads (original behavior)
    python file_organizer.py <folder>   # organize a specific folder
    python file_organizer.py --gui      # pick the folder with a dialog

When frozen with PyInstaller (--onefile --noconsole), double-clicking the
.exe opens a folder picker and reports results through message boxes.
"""

import os
import shutil
import sys
from pathlib import Path

TARGET_DIR = Path.home() / "Downloads"

FILE_CATEGORIES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp"],
    "Documents": [".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".csv"],
    "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg"],
    "Videos": [".mp4", ".mkv", ".mov", ".avi", ".webm"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Code": [".py", ".html", ".css", ".js", ".json", ".cpp", ".java"],
    "Executables": [".exe", ".msi", ".dmg", ".pkg"],
}

IS_FROZEN = getattr(sys, "frozen", False)


def app_dir():
    """Folder containing the running program (never relies on __file__ when frozen)."""
    if IS_FROZEN:
        return Path(os.path.dirname(sys.executable))
    return Path(os.path.dirname(os.path.abspath(__file__)))


def self_paths():
    """Absolute paths of the running program, so it never moves itself."""
    paths = {os.path.normcase(os.path.abspath(sys.executable))} if IS_FROZEN else set()
    if not IS_FROZEN:
        paths.add(os.path.normcase(os.path.abspath(__file__)))
    return paths


def log(message):
    # With --noconsole, sys.stdout is None; printing would raise.
    if sys.stdout is not None:
        print(message)


def unique_destination(dest_dir, name):
    """Return a non-existing path in dest_dir, adding ' (n)' if the name is taken."""
    candidate = dest_dir / name
    if not candidate.exists():
        return candidate
    stem, suffix = Path(name).stem, Path(name).suffix
    counter = 1
    while True:
        candidate = dest_dir / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def organize_folder(target_path):
    """Sort files in target_path into category subfolders.

    Returns (moved_count, errors) where errors is a list of (filename, message).
    Raises NotADirectoryError if target_path is not an existing folder.
    """
    folder = Path(target_path)

    if not folder.is_dir():
        raise NotADirectoryError(f"Directory not found: {folder}")

    excluded = self_paths()
    moved_count = 0
    errors = []

    for item in folder.iterdir():
        if item.is_dir():
            continue

        if os.path.normcase(os.path.abspath(item)) in excluded:
            log(f"Skipped '{item.name}' (running program)")
            continue

        file_ext = item.suffix.lower()
        if file_ext == "":
            continue

        category = "Others"
        for name, extensions in FILE_CATEGORIES.items():
            if file_ext in extensions:
                category = name
                break

        try:
            dest_dir = folder / category
            dest_dir.mkdir(exist_ok=True)
            destination = unique_destination(dest_dir, item.name)
            shutil.move(str(item), str(destination))
            log(f"Moved '{item.name}' -> '{category}/{destination.name}'")
            moved_count += 1
        except OSError as exc:
            errors.append((item.name, str(exc)))
            log(f"Failed '{item.name}': {exc}")

    return moved_count, errors


def run_gui():
    """Folder picker + message boxes; no console interaction."""
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        selected = filedialog.askdirectory(
            parent=root,
            title="Select the folder to organize",
            initialdir=str(app_dir()),
        )
        if not selected:
            return 0

        if not messagebox.askyesno(
            "Auto File Organizer",
            f"Move files in this folder into category subfolders?\n\n{selected}",
            parent=root,
        ):
            return 0

        try:
            moved, errors = organize_folder(selected)
        except Exception as exc:  # noqa: BLE001 - surface anything to the user
            messagebox.showerror("Auto File Organizer", f"Could not organize folder:\n{exc}", parent=root)
            return 1

        summary = f"Done! {moved} file(s) moved."
        if errors:
            details = "\n".join(f"- {name}: {msg}" for name, msg in errors[:10])
            more = f"\n...and {len(errors) - 10} more" if len(errors) > 10 else ""
            messagebox.showwarning(
                "Auto File Organizer",
                f"{summary}\n\n{len(errors)} file(s) could not be moved:\n{details}{more}",
                parent=root,
            )
        else:
            messagebox.showinfo("Auto File Organizer", summary, parent=root)
        return 0
    finally:
        root.destroy()


def run_cli(target):
    try:
        moved, errors = organize_folder(target)
    except NotADirectoryError as exc:
        log(str(exc))
        return 1
    log(f"Done. {moved} file(s) moved, {len(errors)} error(s).")
    return 1 if errors else 0


def main(argv):
    args = argv[1:]
    if IS_FROZEN or "--gui" in args:
        return run_gui()
    target = args[0] if args else TARGET_DIR
    return run_cli(target)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
