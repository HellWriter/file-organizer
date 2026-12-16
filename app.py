"""Auto File Organizer - zero-dependency Windows 7 Aero ttk desktop application."""

import errno
import os
import shutil
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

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
PROTECTED_FILENAMES = {"desktop.ini", "thumbs.db"}

_ATTR_HIDDEN = 0x2
_ATTR_SYSTEM = 0x4
_ATTR_REPARSE_POINT = 0x400


class UnsafeTargetError(ValueError):
    """Raised when a target directory is a drive root or protected OS folder."""


def _norm(path):
    return os.path.normcase(os.path.realpath(path))


def protected_dirs():
    """Return normalized paths of protected OS directories."""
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
    for name in (
        "Windows",
        os.path.join("Windows", "System32"),
        "Program Files",
        "Program Files (x86)",
        "ProgramData",
    ):
        candidates.append(os.path.join(drive, name))
    return {_norm(p) for p in candidates if p}


def check_target_safe(folder, label="folder"):
    """Raise UnsafeTargetError for drive roots and protected OS folders."""
    resolved = _norm(folder)
    if os.path.dirname(resolved) == resolved or Path(resolved).parent == Path(resolved):
        raise UnsafeTargetError(f"Refusing to use a drive root as {label}: {folder}")

    lower_parts = {part.lower() for part in Path(resolved).parts}
    if "appdata" in lower_parts or "system32" in lower_parts:
        raise UnsafeTargetError(f"Refusing to use a protected system folder as {label}: {folder}")

    for protected in protected_dirs():
        prefix = protected.rstrip(os.sep) + os.sep
        if resolved == protected or resolved.startswith(prefix):
            raise UnsafeTargetError(f"Refusing to use a protected system folder as {label}: {folder}")


def is_link_or_junction(path):
    """Return True for symbolic links, NTFS junctions, and other reparse points."""
    p = Path(path)
    if p.is_symlink() or os.path.islink(path):
        return True
    is_junction = getattr(os.path, "isjunction", None)
    if is_junction and is_junction(path):
        return True
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return False
    return bool(attrs & _ATTR_REPARSE_POINT)


def is_hidden_or_system(path):
    """Return True for hidden dotfiles, OS metadata files, and hidden/system items."""
    name = os.path.basename(path)
    if name.startswith(".") or name.lower() in PROTECTED_FILENAMES:
        return True
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True
    return bool(attrs & (_ATTR_HIDDEN | _ATTR_SYSTEM))


def self_paths():
    """Return normalized paths of the running executable and script."""
    paths = {_norm(sys.executable)}
    if not IS_FROZEN:
        paths.add(_norm(os.path.abspath(__file__)))
    return paths


def determine_folder_name(file_ext, sort_mode):
    """Determine destination subfolder name for a given lowercase file extension."""
    if sort_mode == "format":
        for category, extensions in FILE_CATEGORIES.items():
            if file_ext in extensions:
                return category
        return "Others"
    return file_ext.lstrip(".").upper() or "Others"


def _candidate_names(name):
    yield name
    stem, suffix = Path(name).stem, Path(name).suffix
    counter = 1
    while True:
        yield f"{stem} ({counter}){suffix}"
        counter += 1


def safe_transfer(src, dest_dir, action_mode):
    """Move or copy src into dest_dir without overwriting existing files."""
    src_path = Path(src)
    for candidate_name in _candidate_names(src_path.name):
        destination = dest_dir / candidate_name
        if os.path.lexists(destination):
            continue

        cross_device_move = False
        if action_mode == "move":
            try:
                if os.name == "nt":
                    os.rename(src_path, destination)
                else:
                    os.link(src_path, destination)
                    os.unlink(src_path)
                return destination
            except FileExistsError:
                continue
            except OSError as exc:
                if exc.errno == errno.EXDEV or getattr(exc, "winerror", None) == 17:
                    cross_device_move = True
                else:
                    raise

        # Copy mode or cross-device move: reserve destination atomically before copying.
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        try:
            fd = os.open(str(destination), flags)
            os.close(fd)
        except FileExistsError:
            continue

        try:
            shutil.copy2(str(src_path), str(destination))
            if cross_device_move:
                os.unlink(src_path)
        except Exception:
            try:
                if os.path.lexists(destination):
                    os.unlink(destination)
            except OSError:
                pass
            raise
        return destination


def organize_files(source_dir, dest_dir, sort_mode="format", action_mode="move", log_cb=None):
    """Organize files from source_dir into dest_dir safely.

    Returns (processed_count, skipped_count, errors).
    """
    src = Path(source_dir)
    dst = Path(dest_dir)

    if not src.is_dir():
        raise NotADirectoryError(f"Please select a valid Source Folder:\n{src}")
    if dst.exists() and not dst.is_dir():
        raise NotADirectoryError(f"Destination path is not a folder:\n{dst}")
    if dst.exists() and is_link_or_junction(dst):
        raise UnsafeTargetError(f"Refusing to use a symlink/junction as Destination folder:\n{dst}")

    check_target_safe(src, "Source folder")
    check_target_safe(dst, "Destination folder")

    def emit(message):
        if log_cb is not None:
            log_cb(message)

    excluded = self_paths()
    processed_count = 0
    skipped_count = 0
    errors = []

    verb = "Moved" if action_mode == "move" else "Copied"

    for item in src.iterdir():
        if is_link_or_junction(item):
            emit(f"[Skipped] {item.name} (symlink/junction)")
            skipped_count += 1
            continue

        if not item.is_file():
            continue

        if _norm(item) in excluded:
            emit(f"[Skipped] {item.name} (running program)")
            skipped_count += 1
            continue

        if is_hidden_or_system(item):
            emit(f"[Skipped] {item.name} (hidden/system file)")
            skipped_count += 1
            continue

        file_ext = item.suffix.lower()
        if not file_ext:
            skipped_count += 1
            continue

        folder_name = determine_folder_name(file_ext, sort_mode)
        target_folder = dst / folder_name

        try:
            if is_link_or_junction(target_folder):
                raise OSError(f"'{folder_name}' is a symlink/junction; refusing to write through it")
            target_folder.mkdir(parents=True, exist_ok=True)
            destination = safe_transfer(item, target_folder, action_mode)
            emit(f"[{verb}] {item.name} -> {folder_name}/{destination.name}")
            processed_count += 1
        except OSError as exc:
            errors.append((item.name, str(exc)))
            emit(f"[Error] {item.name}: {exc}")

    return processed_count, skipped_count, errors


class FileOrganizerApp(tk.Tk):
    """Vintage Windows 7 Aero-inspired desktop GUI for Auto File Organizer."""

    SURFACE_BG = "#F0F0F0"
    BANNER_BG = "#DCEBFC"
    BANNER_BORDER = "#89B4DA"
    NAVY_TEXT = "#1E395B"
    SUBTITLE_TEXT = "#3B5A7A"

    def __init__(self):
        super().__init__()

        self.title("Auto File Organizer")
        self.geometry("660x560")
        self.minsize(620, 500)
        self.configure(bg=self.SURFACE_BG)

        self.source_path = tk.StringVar()
        self.dest_path = tk.StringVar()
        self.sort_var = tk.StringVar(value="format")
        self.action_var = tk.StringVar(value="move")
        self.status_var = tk.StringVar(value="Ready")
        self.count_var = tk.StringVar(value="Processed: 0 file(s)")

        self.active_theme = self._configure_theme()
        self._build_ui()

    def _configure_theme(self):
        style = ttk.Style(self)
        available = style.theme_names()
        chosen = available[0] if available else "default"
        for candidate in ("vista", "xpnative", "winnative", "clam"):
            if candidate in available:
                style.theme_use(candidate)
                chosen = candidate
                break

        base_font = ("Segoe UI", 9)
        self.option_add("*Font", base_font)

        style.configure("TFrame", background=self.SURFACE_BG)
        style.configure("TLabel", background=self.SURFACE_BG, font=base_font)
        style.configure("Muted.TLabel", background=self.SURFACE_BG, foreground="#555555", font=("Segoe UI", 8))
        style.configure("TLabelframe", background=self.SURFACE_BG)
        style.configure(
            "TLabelframe.Label",
            background=self.SURFACE_BG,
            foreground=self.NAVY_TEXT,
            font=("Segoe UI", 9, "bold"),
        )
        style.configure("TRadiobutton", background=self.SURFACE_BG, font=base_font)
        style.configure("TButton", font=base_font, padding=(10, 4))
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"), padding=(14, 5))
        return chosen

    def _build_ui(self):
        # Aero-inspired header banner
        banner = tk.Frame(self, bg=self.BANNER_BG)
        banner.pack(fill="x", side="top")

        banner_inner = tk.Frame(banner, bg=self.BANNER_BG, padx=16, pady=12)
        banner_inner.pack(fill="x")

        tk.Label(
            banner_inner,
            text="Auto File Organizer",
            font=("Segoe UI", 14, "bold"),
            fg=self.NAVY_TEXT,
            bg=self.BANNER_BG,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            banner_inner,
            text="Organize cluttered folders safely by format or file extension",
            font=("Segoe UI", 9),
            fg=self.SUBTITLE_TEXT,
            bg=self.BANNER_BG,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Frame(banner, height=1, bg=self.BANNER_BORDER).pack(fill="x", side="bottom")

        # Sunken bottom status bar (pack before expanding body)
        status_bar = tk.Frame(self, bg=self.SURFACE_BG, relief="sunken", bd=1)
        status_bar.pack(side="bottom", fill="x")

        tk.Label(
            status_bar,
            textvariable=self.status_var,
            bg=self.SURFACE_BG,
            fg="#222222",
            font=("Segoe UI", 9),
            anchor="w",
            padx=8,
            pady=2,
        ).pack(side="left", fill="x", expand=True)

        tk.Label(
            status_bar,
            textvariable=self.count_var,
            bg=self.SURFACE_BG,
            fg="#222222",
            font=("Segoe UI", 9),
            anchor="e",
            padx=8,
            pady=2,
        ).pack(side="right")

        # Main body container
        body = ttk.Frame(self, padding=(14, 12, 14, 10))
        body.pack(fill="both", expand=True)

        # Group 1: Target Directories
        dir_group = ttk.LabelFrame(body, text="Target Directories", padding=(10, 8))
        dir_group.pack(fill="x", pady=(0, 10))
        dir_group.columnconfigure(1, weight=1)

        ttk.Label(dir_group, text="Source Folder:").grid(row=0, column=0, padx=(0, 8), pady=4, sticky="w")
        self.source_entry = ttk.Entry(dir_group, textvariable=self.source_path)
        self.source_entry.grid(row=0, column=1, padx=(0, 8), pady=4, sticky="ew")
        ttk.Button(dir_group, text="Browse...", command=self.browse_source).grid(row=0, column=2, pady=4)

        ttk.Label(dir_group, text="Destination:").grid(row=1, column=0, padx=(0, 8), pady=4, sticky="w")
        self.dest_entry = ttk.Entry(dir_group, textvariable=self.dest_path)
        self.dest_entry.grid(row=1, column=1, padx=(0, 8), pady=4, sticky="ew")
        ttk.Button(dir_group, text="Browse...", command=self.browse_dest).grid(row=1, column=2, pady=4)

        ttk.Label(
            dir_group,
            text="Leave Destination blank to organize inside the Source Folder.",
            style="Muted.TLabel",
        ).grid(row=2, column=1, columnspan=2, sticky="w", pady=(2, 0))

        # Group 2: Organization Options
        opt_group = ttk.LabelFrame(body, text="Organization Options", padding=(10, 8))
        opt_group.pack(fill="x", pady=(0, 10))

        ttk.Label(opt_group, text="Organize By:").grid(row=0, column=0, padx=(0, 14), pady=4, sticky="w")
        ttk.Radiobutton(
            opt_group,
            text="Format (Images, Documents)",
            variable=self.sort_var,
            value="format",
        ).grid(row=0, column=1, padx=(0, 16), pady=4, sticky="w")
        ttk.Radiobutton(
            opt_group,
            text="Exact Extension (JPG, PDF)",
            variable=self.sort_var,
            value="extension",
        ).grid(row=0, column=2, pady=4, sticky="w")

        ttk.Label(opt_group, text="Transfer Method:").grid(row=1, column=0, padx=(0, 14), pady=4, sticky="w")
        ttk.Radiobutton(
            opt_group,
            text="Move (Cut)",
            variable=self.action_var,
            value="move",
        ).grid(row=1, column=1, padx=(0, 16), pady=4, sticky="w")
        ttk.Radiobutton(
            opt_group,
            text="Copy (Keep Original)",
            variable=self.action_var,
            value="copy",
        ).grid(row=1, column=2, pady=4, sticky="w")

        # Action buttons row
        btn_row = ttk.Frame(body)
        btn_row.pack(fill="x", pady=(0, 10))

        self.organize_btn = ttk.Button(
            btn_row,
            text="Organize Files",
            style="Accent.TButton",
            command=self.run_organization,
        )
        self.organize_btn.pack(side="left")

        self.clear_btn = ttk.Button(btn_row, text="Clear Log", command=self.clear_log)
        self.clear_btn.pack(side="right")

        # Group 3: Activity Log
        log_group = ttk.LabelFrame(body, text="Activity Log", padding=(8, 6))
        log_group.pack(fill="both", expand=True)

        log_inner = ttk.Frame(log_group)
        log_inner.pack(fill="both", expand=True)

        self.log_box = tk.Text(
            log_inner,
            font=("Consolas", 9),
            state="disabled",
            wrap="word",
            bg="#FFFFFF",
            fg="#1A1A1A",
            relief="sunken",
            bd=1,
            height=10,
        )
        scrollbar = ttk.Scrollbar(log_inner, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        self.log_box.pack(side="left", fill="both", expand=True)

    def browse_source(self):
        folder = filedialog.askdirectory(parent=self, title="Select Source Folder")
        if folder:
            self.source_path.set(folder)

    def browse_dest(self):
        folder = filedialog.askdirectory(parent=self, title="Select Destination Folder")
        if folder:
            self.dest_path.set(folder)

    def clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.status_var.set("Ready")
        self.count_var.set("Processed: 0 file(s)")

    def log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"{message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")
        self.update_idletasks()

    def run_organization(self):
        src = self.source_path.get().strip()
        dest = self.dest_path.get().strip() or src

        if not src or not Path(src).is_dir():
            self.status_var.set("Invalid source folder")
            messagebox.showerror("Error", "Please select a valid Source Folder.", parent=self)
            return

        source_dir = Path(src)
        dest_dir = Path(dest)
        action_mode = self.action_var.get()
        sort_mode = self.sort_var.get()

        self.clear_log()
        action_gerund = "Moving" if action_mode == "move" else "Copying"
        action_past = "moved" if action_mode == "move" else "copied"

        self.status_var.set("Organizing...")
        self.organize_btn.configure(state="disabled")
        self.update_idletasks()

        self.log(
            f"Starting file transfer ({action_gerund})...\n"
            f"From: {source_dir}\n"
            f"To:   {dest_dir}\n"
            + ("-" * 52)
        )

        try:
            processed, skipped, errors = organize_files(
                source_dir=source_dir,
                dest_dir=dest_dir,
                sort_mode=sort_mode,
                action_mode=action_mode,
                log_cb=self.log,
            )
        except UnsafeTargetError as exc:
            self.log(f"\n[BLOCKED] {exc}")
            self.status_var.set("Blocked")
            messagebox.showerror("Blocked Directory", str(exc), parent=self)
            return
        except NotADirectoryError as exc:
            self.log(f"\n[ERROR] {exc}")
            self.status_var.set("Error")
            messagebox.showerror("Error", str(exc), parent=self)
            return
        except Exception as exc:  # noqa: BLE001 - surface unexpected failures safely
            self.log(f"\n[ERROR] {exc}")
            self.status_var.set("Error")
            messagebox.showerror("Error", f"An unexpected error occurred:\n{exc}", parent=self)
            return
        finally:
            self.organize_btn.configure(state="normal")

        self.log("-" * 52)
        self.log(f"Process complete! Processed: {processed} | Skipped: {skipped} | Errors: {len(errors)}")
        self.count_var.set(f"Processed: {processed} file(s)")

        if errors:
            self.status_var.set("Done with errors")
            details = "\n".join(f"- {name}: {msg}" for name, msg in errors[:10])
            more = f"\n...and {len(errors) - 10} more" if len(errors) > 10 else ""
            messagebox.showwarning(
                "Completed with Errors",
                f"Successfully {action_past} {processed} file(s).\n\n"
                f"{len(errors)} file(s) failed:\n{details}{more}",
                parent=self,
            )
        else:
            self.status_var.set("Done")
            messagebox.showinfo(
                "Success",
                f"Successfully {action_past} {processed} file(s).",
                parent=self,
            )


if __name__ == "__main__":
    app = FileOrganizerApp()
    app.mainloop()
