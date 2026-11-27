"""
Сборка легковесного архива проекта (~35 МБ) для деплоя на Render / Amvera / GitHub / VPS:
- Включает код приложения, UI, конфиги Dockerfile/render.yaml/amvera.yml и все 33.7 МБ превью-картинок
- Исключает тяжелые .psd (1.76 ГБ теперь раздаются с Google Диска), локальную БД и секреты
"""
import os
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_ZIP = BASE_DIR / "backups" / "mockuphub_cloud_deploy.zip"

INCLUDE_ROOT_FILES = {
    "requirements.txt",
    "Dockerfile",
    ".dockerignore",
    ".gitignore",
    "render.yaml",
    "amvera.yml",
    ".env.example",
    "README.md",
    "run.py",
}

INCLUDE_DIRS = {"app", "storage_mockups", "tests"}
EXCLUDE_EXTS = {".psd", ".pyc", ".db", ".zip", ".ini"}
EXCLUDE_FILES = {"desktop.ini", "Thumbs.db", ".DS_Store"}
EXCLUDE_DIRS = {"__pycache__", ".git", ".pytest_cache"}


def build_zip():
    OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    added = 0
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(INCLUDE_ROOT_FILES):
            fpath = BASE_DIR / fname
            if fpath.exists():
                zf.write(fpath, fname)
                added += 1

        for dname in sorted(INCLUDE_DIRS):
            dpath = BASE_DIR / dname
            if not dpath.exists():
                continue
            for root, dirs, files in os.walk(dpath):
                dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
                for f in files:
                    ext = Path(f).suffix.lower()
                    if ext in EXCLUDE_EXTS or f in EXCLUDE_FILES:
                        continue
                    # Do not pack user uploaded test files inside uploads/, only .gitkeep
                    full_path = Path(root) / f
                    if "uploads" in full_path.parts and f != ".gitkeep":
                        continue
                    rel_path = full_path.relative_to(BASE_DIR)
                    zf.write(full_path, str(rel_path))
                    added += 1

    size_mb = OUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"Created {OUT_ZIP.name}: {added} files, {size_mb:.2f} MB (0 PSD, 0 DB/secrets)")


if __name__ == "__main__":
    build_zip()
