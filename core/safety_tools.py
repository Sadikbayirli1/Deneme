"""Optional, dependency-free safety helpers for Part 12.1 integration."""
from __future__ import annotations
import json
import os
import shutil
import tempfile
from pathlib import Path


def safe_output(source: str, target: str) -> Path:
    """Validate a new MP4 destination without touching the source or target."""
    if Path(target).is_symlink():
        raise FileExistsError("Çıktı bağlantısı zaten var; üzerine yazılmaz.")
    src, dst = Path(source).resolve(), Path(target).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Kaynak bulunamadı: {src}")
    if dst.suffix.lower() != '.mp4':
        raise ValueError('Çıktı MP4 olmalı')
    if os.path.normcase(str(src)) == os.path.normcase(str(dst)):
        raise ValueError('Kaynağın üzerine yazılamaz')
    if dst.exists() or dst.is_symlink():
        raise FileExistsError(f'Çıktı zaten var: {dst}')
    if not dst.parent.is_dir():
        raise FileNotFoundError(f'Hedef klasör bulunamadı: {dst.parent}')
    return dst


def atomic_json_with_backup(path: str | Path, data: object) -> None:
    """Atomically save JSON, preserving the previous valid version as .bak."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                         prefix='.save_', suffix='.tmp', delete=False) as f:
            tmp = Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            # Do not replace a known-good backup with a corrupt current file.
            try:
                json.loads(path.read_text(encoding='utf-8'))
            except (ValueError, UnicodeError):
                pass
            else:
                backup_tmp = path.with_suffix(path.suffix + '.bak.tmp')
                try:
                    shutil.copy2(path, backup_tmp)
                    os.replace(backup_tmp, path.with_suffix(path.suffix + '.bak'))
                finally:
                    backup_tmp.unlink(missing_ok=True)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def load_json_with_backup(path: str | Path) -> object:
    """Read primary JSON; fall back to backup without modifying either file."""
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeError):
        return json.loads(path.with_suffix(path.suffix + '.bak').read_text(encoding='utf-8'))
