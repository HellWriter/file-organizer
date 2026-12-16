"""Auto File Organizer - standalone, standard-library-only sorter.

Usage:
    python file_organizer.py            # organize ~/Downloads (original behavior)
    python file_organizer.py <folder>   # organize a specific folder
    python file_organizer.py --gui      # pick the folder with a dialog

When frozen with PyInstaller (--onefile --noconsole), double-clicking the
.exe opens a folder picker and reports results through message boxes.
"""

import os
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

# Files that must never be moved (compared case-insensitively).
PROTECTED_FILENAMES = {"desktop.ini", "thumbs.db"}

# Windows file attribute flags (stat.FILE_ATTRIBUTE_*), kept local for clarity.
_ATTR_HIDDEN = 0x2
_ATTR_SYSTEM = 0x4
_ATTR_REPARSE_POINT = 0x400


class UnsafeTargetError(ValueError):
    """Raised when the selected folder is a drive root or protected OS folder."""


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def protected_dirs():
    """OS folders that must never be organized (nor anything inside them)."""
    candidates = [
        os.environ.get("SystemRoot"),
        os.environ.get("windir"),
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("ProgramW6432"),
        os.environ.get("ProgramData"),
        os.environ.get("APPDATA"),
        os.environ.get("LOCALAPPDATA"),
        str(Path.home() / "AppData"),
    ]
    drive = os.environ.get("SystemDrive", "C:") + os.sep
    for name in ("Windows", "Program Files", "Program Files (x86)", "ProgramData"):
        candidates.append(os.path.join(drive, name))
    return {_norm(p) for p in candidates if p}


def check_target_safe(folder):
    """Raise UnsafeTargetError for drive roots and protected OS folders.

    The path is fully resolved first, so symlinks/junctions pointing into a
    protected location are caught as well.
    """
    resolved = _norm(folder)
    if os.path.dirname(resolved) == resolved or Path(resolved).parent == Path(resolved):
        raise UnsafeTargetError(f"Refusing to organize a drive root: {folder}")
    if "appdata" in (part.lower() for part in Path(resolved).parts):
        raise UnsafeTargetError(f"Refusing to organize an AppData folder: {folder}")
    for protected in protected_dirs():
        if resolved == protected or resolved.startswith(protected.rstrip(os.sep) + os.sep):
            raise UnsafeTargetError(f"Refusing to organize a protected system folder: {folder}")


def is_link_or_junction(path):
    """True for symlinks, junctions and other reparse points."""
    if os.path.islink(path):
        return True
    is_junction = getattr(os.path, "isjunction", None)  # Python 3.12+
    if is_junction and is_junction(path):
        return True
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return False
    return bool(attrs & _ATTR_REPARSE_POINT)


def is_hidden_or_system(path):
    name = os.path.basename(path)
    if name.startswith(".") or name.lower() in PROTECTED_FILENAMES:
        return True
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True  # can't inspect it -> don't touch it
    return bool(attrs & (_ATTR_HIDDEN | _ATTR_SYSTEM))


def app_dir():
    """Folder containing the running program (never relies on __file__ when frozen)."""
    if IS_FROZEN:
        return Path(os.path.dirname(sys.executable))
    return Path(os.path.dirname(os.path.abspath(__file__)))


def self_paths():
    """Resolved paths of the running program, so it never moves itself."""
    paths = {_norm(sys.executable)}
    if not IS_FROZEN:
        paths.add(_norm(os.path.abspath(__file__)))
    return paths


def log(message):
    # With --noconsole, sys.stdout is None; printing would raise.
    if sys.stdout is not None:
        print(message)


def _candidate_names(name):
    yield name
    stem, suffix = Path(name).stem, Path(name).suffix
    counter = 1
    while True:
        yield f"{stem} ({counter}){suffix}"
        counter += 1


def safe_move(src, dest_dir):
    """Move src into dest_dir without ever overwriting an existing file.

    Duplicates are renamed to 'name (1).ext', 'name (2).ext', ... The move is
    a no-overwrite rename (atomic on the same volume), so a file created by
    another process between the check and the move is never clobbered.
    """
    for candidate_name in _candidate_names(src.name):
        destination = dest_dir / candidate_name
        if os.path.lexists(destination):
            continue
        try:
            if os.name == "nt":
                os.rename(src, destination)  # fails if destination exists
            else:
                os.link(src, destination)  # fails if destination exists
                os.unlink(src)
            return destination
        except FileExistsError:
            continue


def organize_folder(target_path):
    """Sort files in target_path into category subfolders.

    Returns (moved_count, errors) where errors is a list of (filename, message).
    Raises NotADirectoryError if target_path is not an existing folder.
    """
    folder = Path(target_path)

    if not folder.is_dir():
        raise NotADirectoryError(f"Directory not found: {folder}")

    check_target_safe(folder)

    excluded = self_paths()
    moved_count = 0
    errors = []

    for item in folder.iterdir():
        # Check links first: is_dir()/is_file() would follow them.
        if is_link_or_junction(item):
            log(f"Skipped '{item.name}' (symlink/junction)")
            continue

        if not item.is_file():
            continue

        if _norm(item) in excluded:
            log(f"Skipped '{item.name}' (running program)")
            continue

        if is_hidden_or_system(item):
            log(f"Skipped '{item.name}' (hidden/system file)")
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
            if is_link_or_junction(dest_dir):
                raise OSError(f"'{category}' is a symlink/junction; refusing to write through it")
            dest_dir.mkdir(exist_ok=True)
            destination = safe_move(item, dest_dir)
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

        try:
            check_target_safe(selected)
        except UnsafeTargetError as exc:
            messagebox.showerror("Auto File Organizer", str(exc), parent=root)
            return 1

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
    except (NotADirectoryError, UnsafeTargetError) as exc:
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
