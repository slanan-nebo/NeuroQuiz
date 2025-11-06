#!/usr/bin/env python
# export_project.py
import os
from pathlib import Path

ROOT_DIR   = Path(__file__).resolve().parent
EXPORT_FILE = ROOT_DIR / "../full_project_export.txt"
SKIP_DIRS   = {'.git', '__pycache__', '.venv', 'venv', '.idea', 'node_modules'}
SKIP_EXTS   = {'.pyc', '.pyo', '.sqlite3', '.db', '.jpg', '.png', '.gif', '.ico'}

def good_file(path: Path) -> bool:
    if path.is_dir() or not path.is_file():
        return False
    parts = set(path.parts)
    if parts & SKIP_DIRS:
        return False
    return path.suffix not in SKIP_EXTS

def build_tree(path: Path, prefix: str = "") -> str:
    items = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    lines = []
    for idx, item in enumerate(items):
        if item.name in SKIP_DIRS:
            continue
        connector = "└── " if idx == len(items) - 1 else "├── "
        lines.append(f"{prefix}{connector}{item.name}")
        if item.is_dir():
            extension = "    " if idx == len(items) - 1 else "│   "
            lines.append(build_tree(item, prefix + extension))
    return "\n".join(lines)

def main():
    with EXPORT_FILE.open("w", encoding="utf-8") as out:
        out.write("========== PROJECT TREE ==========\n")
        out.write(build_tree(ROOT_DIR))
        out.write("\n\n========== FILE CONTENTS ==========\n\n")

        for file_path in sorted(ROOT_DIR.rglob("*")):
            if not good_file(file_path):
                continue
            relative = file_path.relative_to(ROOT_DIR).as_posix()
            out.write(f"----- {relative} -----\n")
            try:
                text = file_path.read_text(encoding="utf-8")
                out.write(text)
            except Exception as e:
                out.write(f"<unable to read: {e}>\n")
            out.write("\n\n")

    print(f"✅  Exported -> {EXPORT_FILE.resolve()}")

if __name__ == "__main__":
    main()