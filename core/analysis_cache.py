"""Bounded local cache for fully completed analysis; never caches partial failures."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
from core.auto_director import serialize_analysis, restore_analysis
from core.safety_tools import atomic_json_with_backup


def fingerprint(path: str | Path | None):
    if not path:
        return None
    p = Path(path).resolve()
    st = p.stat()
    return str(p), st.st_size, st.st_mtime_ns


def cache_key(source, region, settings, templates, music_path='', ocr_path=None):
    # Non-strict audio templates and directory auto-selection may change independently.
    if settings.get('use_candidates') is True or not settings.get('strict_kills', True) or settings.get('music_folder'):
        return None
    try:
        raw = [2, fingerprint(source), region, settings, templates,
               fingerprint(music_path), fingerprint(ocr_path)]
        return hashlib.sha256(json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    except (OSError, ValueError, TypeError):
        return None


def directory():
    return Path(os.environ.get('SB_ANALYSIS_CACHE') or Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'share')/'PUBGEditorStudio'/'analysis_cache')


def load(key, source):
    if not key:
        return None
    try:
        p = directory()/(key+'.json')
        if p.stat().st_size > 24_000_000:
            return None
        data = json.loads(p.read_text(encoding='utf-8'))
        director, report = restore_analysis(data['analysis'], source)
        return director, report, data.get('beats', [])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def save(key, source, events, signals, settings, report, beats):
    if not key:
        return False
    try:
        data = serialize_analysis(events, signals, settings, source=source, report=report)
        if data is None:
            return False
        d = directory()
        atomic_json_with_backup(d/(key+'.json'), {'analysis': data, 'beats': beats})
        # Only remove our own cache files, never project/source files.
        files = sorted((p for p in d.glob('*.json') if len(p.stem)==64 and all(c in '0123456789abcdef' for c in p.stem)), key=lambda p:p.stat().st_mtime_ns, reverse=True)
        for p in files[8:]:
            p.unlink(missing_ok=True)
            p.with_suffix('.json.bak').unlink(missing_ok=True)
        return True
    except (OSError, ValueError, TypeError):
        return False
