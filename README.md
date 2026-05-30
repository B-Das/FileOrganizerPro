# ⚡ File Organizer Pro

[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)
[![Python: 3.13+](https://img.shields.io/badge/Python-3.13%2B-blue.svg)](https://python.org)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-lightgrey.svg)](#)

A professional, ultra-premium, and highly resilient Windows desktop application designed to organize massive directories of files instantly. It supports **chronological Year/Month packing** and **Strict Cap Sequential Volume Partitioning** (e.g., dividing 100GB of archives into clean, size-constrained 5GB volume folders).

Designed with a sleek, minimalistic obsidian-dark interface featuring active micro-animations and a sticky, scrollable canvas viewport.

---

## ✨ Features

*   **🔍 Multi-Stage Date Engine**:
    *   **EXIF Camera Parser**: Inspects metadata headers of images (JPG, PNG, WebP) to retrieve original capture timestamps, making photo sorting effortless.
    *   **Expanded Filename Regex**: Matches multiple common date patterns (e.g., `YYYY-MM-DD`, `DD-MM-YYYY`, `YYYY-MM`).
    *   **OS Timestamp Fallback**: Defaults to the last modified file timestamp if no date is found, ensuring 100% of files are organized.
*   **📦 Strict Cap Sequential Volume Partitioning**:
    *   Chronologically sorts all files (oldest-first) and chunks them sequentially into volume folders (`Volume_1`, `Volume_2`, etc.) based on a user-defined size limit (e.g., 5GB per folder).
    *   **Oversize Protection**: If a single file exceeds the size cap by itself, it is automatically packed into its own standalone volume safely without failing.
*   **🛡️ Double-Locked Safety Layer**:
    *   **Atomic Copy/Move**: Files are written to a hidden temporary extension (`.filename.tmp`) and renamed only upon 100% successful completion to prevent partial writes or corruption.
    *   **Verification Check**: In "Move" mode, the program verifies target file existence and size match *before* unlinking the original source.
*   **↩️ Single-Click Transaction Undo**:
    *   Maintains an active ledger of all actions in the session, allowing a one-click rollback to restore moved files or clean copied items instantly.
*   **🎨 Obsidian Ultraviolet UI & Scrolling Viewport**:
    *   Breathtaking dark-mode UI with smooth micro-animation hover highlights.
    *   Sticky header & status bar with a mousewheel-scrollable canvas viewport.
*   **⚡ High-Performance Throttled Logs**:
    *   All process transactions are queued in memory and flushed in batches every **100ms** to eliminate graphical rendering bottlenecks and keep CPU usage at ~0%.

---

## 🚀 Getting Started

### 1. Running the Source Code
Ensure you have Python 3.13+ installed:
```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/FileOrganizerPro.git
cd FileOrganizerPro

# Install optional EXIF dependency (Pillow)
pip install Pillow

# Launch the app
python organize.py
```

### 2. Standalone Executable (Windows)
No Python installed? No problem! You can compile or find the pre-built standalone `.exe` at `dist/FileOrganizerPro.exe`. Double-click to run instantly with **zero installation or admin privileges required**.

---

## 🛠️ Compilation & Packaging (PyInstaller + Inno Setup)

To compile the standalone app and package it into a professional, non-admin Windows Installer:

### Step A: Compile to Standalone EXE
```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name "FileOrganizerPro" --clean organize.py
```
This produces `dist/FileOrganizerPro.exe`.

### Step B: Compile Installer Spec (Inno Setup)
1. Install the free **[Inno Setup Compiler](https://jrsoftware.org/isdl.php)**.
2. Open `organizer_installer.iss` in Inno Setup.
3. Click **Compile (F9)** to generate `installer_output/FileOrganizerPro_Setup.exe` (this runs UAC-free and installs without admin rights!).

---

## 🤝 Contributing
Contributions are what make the open-source community an amazing place!
All pushes to the `main` branch are protected. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on our Fork-and-Pull-Request workflow.

---

## 📜 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
