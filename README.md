# Auto File Organizer

A lightweight, zero-dependency Python desktop application built with standard-library `tkinter` and `ttk` featuring a classic Windows 7 Aero-inspired interface. It automatically sorts cluttered folders into subfolders by category format or exact file extension, with built-in file safety and system-directory protections.

## Features

- **Classic Windows 7 Aero-Inspired UI**: Built purely with Python's standard `tkinter` and `ttk` (`vista` / `xpnative` / `winnative` / `clam` theme, `Segoe UI` typography, `#DCEBFC` Aero banner, and `Consolas` activity log).
- **Zero Runtime Dependencies**: Uses only the Python standard library — no third-party UI packages required.
- **Sort by Format or Exact Extension**:
  - **Format**: Groups files into `Images`, `Documents`, `Audio`, `Videos`, `Archives`, `Code`, `Executables`, and `Others`.
  - **Exact Extension**: Creates uppercase extension folders (e.g., `JPG`, `PDF`).
- **Move vs. Copy**: Move (cut) files into target folders or copy them to keep originals intact.
- **Custom Destinations**: Organize files inside the Source Folder (when Destination is left blank) or output to another directory or drive.
- **Built-in Safety Guards**:
  - Blocks drive roots (e.g., `C:\`) and protected Windows system directories (`Windows`, `System32`, `Program Files`, `Program Files (x86)`, `ProgramData`, `AppData`).
  - Skips symbolic links/junctions, hidden dotfiles, `desktop.ini`, `Thumbs.db`, Windows hidden/system files, and the running script/executable itself.
  - Prevents silent overwrites by automatically renaming collisions (e.g., `filename (1).ext`).
- **Live Activity Log & Status Bar**: Displays real-time file transfer progress and total processed count.

## Requirements

- Python 3.8 or higher (standard library only; no `pip` runtime packages needed)

## Running from Source (`app.py`)

1. Clone or download this repository to your local machine.
2. Open a terminal in the project folder and run:
   ```bash
   python app.py
   ```

## Portable Windows Executable (`app.exe`)

1. Download `app.exe` from the [GitHub Releases](https://github.com/HellWriter/file-organizer/releases) page.
2. *(Optional)* Verify the download integrity against the SHA-256 checksum listed in the release notes:
   ```powershell
   Get-FileHash .\app.exe -Algorithm SHA256
   ```
3. Double-click `app.exe` to launch the GUI — no Python installation or terminal required.

### Building `app.exe` Yourself

```bash
pip install --upgrade pyinstaller
python -m PyInstaller --onefile --noconsole --clean app.py
```

The standalone executable is generated at `dist/app.exe`.

## Lightweight CLI Organizer (`file_organizer.py`)

A minimal CLI/dialog alternative (also standard-library-only) that organizes files into category folders (`Images`, `Documents`, `Audio`, `Videos`, `Archives`, `Code`, `Executables`, `Others`):

```bash
python file_organizer.py              # organize your Downloads folder
python file_organizer.py "D:\Messy"   # organize a specific folder
python file_organizer.py --gui        # choose the folder with a dialog
```
