# Auto File Organizer

A sleek, Python-based desktop application built with `customtkinter` that automatically organizes cluttered folders. It scans a source folder and sorts files into specific subfolders based on their exact file extensions (e.g., moving all `.jpg` files into a `JPG` folder, `.pdf` files into a `PDF` folder).

## Features

- **Modern GUI**: Built with CustomTkinter for a clean, system-native dark/light mode appearance.
- **Sort by Format/Extension**: Dynamically creates folders named after the file extensions.
- **Specific Targeting**: Choose to clean the entire folder automatically, or input specific extensions to organize (e.g., `jpg, mp4, pdf`) while ignoring the rest.
- **Move vs. Copy**: Gives you the option to completely move (cut) files to the new location or just copy them to keep your originals intact.
- **Custom Destinations**: Organize files within the same folder, or select an entirely different drive/directory as the destination.
- **Live Activity Log**: Watch the transfer process in real-time directly within the app.

## Requirements

- Python 3.8 or higher
- `customtkinter`

## Installation

1. Clone or download this repository to your local machine.
2. Open a terminal or command prompt in the project folder.
3. Install the required dependency by running:
   ```bash
   pip install customtkinter
   ```
4. Launch the full GUI app:
   ```bash
   python app.py
   ```

## Lightweight Organizer (`file_organizer.py`)

A standard-library-only version that moves files into category folders (`Images`, `Documents`, `Audio`, `Videos`, `Archives`, `Code`, `Executables`, `Others`). Files whose names already exist in the target folder are renamed to `name (1).ext` instead of being overwritten, and the running script/executable never moves itself.

### Run the Python script

```bash
python file_organizer.py              # organize your Downloads folder
python file_organizer.py "D:\Messy"   # organize a specific folder
python file_organizer.py --gui        # choose the folder with a dialog
```

### Use the portable Windows `.exe`

1. Download `file_organizer.exe` from the [Releases](https://github.com/HellWriter/file-organizer/releases) page, or build it yourself (below).
2. Double-click it (no Python or terminal required).
3. Pick the folder to organize, confirm, and a pop-up shows how many files were moved.

### Build the `.exe` yourself

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --clean file_organizer.py
```

The executable is created at `dist/file_organizer.exe`.

