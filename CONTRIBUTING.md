# Contributing to File Organizer Pro

Welcome! We are thrilled that you want to help make **File Organizer Pro** even better. 

As an open-source project, we welcome improvements, bug fixes, and suggestions! To maintain code stability and quality, all contributors follow the standard Git open-source workflow.

---

## 🔒 Direct Push Protection
Direct pushes to the `main` branch are **restricted and disabled** for external accounts. All contributions must go through a code review process.

To propose a change, you must:
1. **Fork** the repository to your own GitHub account.
2. Develop and test your changes inside a **feature branch** in your fork.
3. Submit a **Pull Request (PR)** to our repository for review.

---

## 🚀 Step-by-Step Contribution Workflow

### 1. Fork the Project
Click the **"Fork"** button at the top-right of the main GitHub repository to duplicate this project into your personal account.

### 2. Clone Your Fork
Clone the forked repository to your local computer:
```bash
git clone https://github.com/YOUR_USERNAME/FileOrganizerPro.git
cd FileOrganizerPro
```

### 3. Create a Feature Branch
Create a descriptive branch for your changes:
```bash
git checkout -b feature/cool-new-setting
```

### 4. Implement and Validate
Make your code additions or bug fixes. Before committing, run our automated backend test suite to make sure nothing is broken:
```bash
python verify_backend.py
```

### 5. Commit and Push
Commit your modifications with clear, descriptive commit messages:
```bash
git add .
git commit -m "feat: add EXIF file tag validation support"
git push origin feature/cool-new-setting
```

### 6. Create a Pull Request (PR)
1. Go to the original **File Organizer Pro** repository on GitHub.
2. You will see a banner suggesting **"Compare & pull request"** from your branch. Click it!
3. Describe what your changes do and submit the Pull Request.
4. Maintainers will review your code, suggest edits if needed, and merge it into `main` once it is approved!

---

## 🎨 Coding Guidelines
* **Readability**: Maintain the clean, well-commented Tkinter and backend structure.
* **Safety First**: Always wrap file-moving operations with size checks and verification layers (as implemented in `organize_files_backend`).
* **Cross-Platform**: Ensure paths are handled natively using `pathlib.Path` rather than hardcoded string paths.
