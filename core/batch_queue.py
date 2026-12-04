"""Part 12: Qt bağımsız, atomik kayıtlı ve tek işçili MP4 kuyruğu."""
from __future__ import annotations

import json
import os
import tempfile
from copy import deepcopy
from core.safety_tools import atomic_json_with_backup
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable

from core.edit_model import Segment
from engine.export_options import ExportOptions

STATES = {"waiting", "running", "done", "failed", "stopped"}


def default_queue_file() -> Path:
    home = os.environ.get("LOCALAPPDATA")
    return (Path(home) if home else Path.home() / ".local" / "share") / "PUBGEditorStudio" / "batch_queue.json"


def _canonical(path: str) -> str:
    return os.path.normcase(str(Path(path).resolve()))


@dataclass
class BatchJob:
    id: str
    source: str
    destination: str
    clips: list[Segment]
    options: ExportOptions
    state: str = "waiting"
    progress: int = 0
    message: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "source": self.source, "destination": self.destination,
                "clips": [asdict(c) for c in self.clips], "options": asdict(self.options),
                "state": self.state, "progress": self.progress, "message": self.message}

    @classmethod
    def from_dict(cls, raw: dict) -> "BatchJob":
        job = cls(id=str(raw["id"]), source=str(raw["source"]),
                  destination=str(raw["destination"]),
                  clips=[Segment(**c) for c in raw["clips"]],
                  options=ExportOptions(**raw["options"]),
                  state=raw.get("state", "waiting"),
                  progress=int(raw.get("progress", 0)),
                  message=str(raw.get("message", ""))[:500])
        if job.state not in STATES or not job.clips:
            raise ValueError("Kuyruk durumu veya klip listesi geçersiz.")
        if not job.destination.lower().endswith(".mp4"):
            raise ValueError("Kuyruk çıktısı MP4 olmalı.")
        if _canonical(job.source) == _canonical(job.destination):
            raise ValueError("Kaynak videonun üzerine yazılamaz.")
        if any(type(c.start) is not int or type(c.end) is not int or
               c.start < 0 or c.end - c.start < 100 for c in job.clips):
            raise ValueError("Geçersiz klip aralığı.")
        if job.state == "running":
            job.state = "stopped"  # Açılışta otomatik devam etmiyoruz.
            job.message = "Önceki oturum kesildi. Yeniden denemeyi seç."
        job.progress = min(100, max(0, job.progress))
        return job


class BatchQueue:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else default_queue_file()
        self.jobs: list[BatchJob] = []
        self._load()

    def _save(self) -> None:
        data = {"version": 1, "jobs": [j.to_dict() for j in self.jobs]}
        atomic_json_with_backup(self.path, data)

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or not isinstance(data.get("jobs"), list):
            raise ValueError("Kuyruk dosyası sürümü geçersiz.")
        self.jobs = [BatchJob.from_dict(j) for j in data["jobs"]]
        self._save()  # Önceki yarım kalan 'running' durumu kalmasın.

    def add(self, source: str, clips: Iterable[Segment], destination: str,
            options: ExportOptions) -> BatchJob:
        source = str(Path(source).resolve())
        destination = str(Path(destination).resolve())
        if not Path(source).is_file() or not Path(source).stat().st_size:
            raise ValueError("Kaynak video bulunamadı veya boş.")
        if not destination.lower().endswith(".mp4"):
            raise ValueError("Çıktı uzantısı .mp4 olmalı.")
        if _canonical(source) == _canonical(destination):
            raise ValueError("Orijinal videonun üzerine yazılamaz.")
        if Path(destination).exists():
            raise ValueError("Çıktı dosyası zaten var. Yeni ad seç.")
        if any(_canonical(destination) == _canonical(j.destination) for j in self.jobs):
            raise ValueError("Bu MP4 hedefi kuyrukta zaten kayıtlı.")
        if any(_canonical(destination) == _canonical(j.source) or
               _canonical(source) == _canonical(j.destination) for j in self.jobs):
            raise ValueError("Çıktı başka bir işin kaynağına eşit olamaz.")
        if not isinstance(options, ExportOptions):
            raise ValueError("MP4 ayarları geçersiz.")
        snapshot = [Segment(**asdict(c)) for c in clips]
        if not snapshot or any(type(c.start) is not int or type(c.end) is not int or
                               c.start < 0 or c.end - c.start < 100 for c in snapshot):
            raise ValueError("Önce geçerli bir klip montajı oluştur.")
        options.validate()
        if not Path(destination).parent.is_dir():
            raise ValueError("MP4 hedef klasörü bulunamadı.")
        if any(c.end > 0 and c.transition not in {"cut", "fade", "wipeleft", "wiperight", "slideleft", "slideright", "dissolve", "circleopen", "pixelize"} for c in snapshot):
            raise ValueError("Klip geçişi geçersiz.")
        job = BatchJob(uuid.uuid4().hex, source, destination, snapshot, deepcopy(options))
        self.jobs.append(job)
        try:
            self._save()
        except Exception:
            self.jobs.pop()
            raise
        return job

    def find(self, job_id: str) -> BatchJob:
        return next(j for j in self.jobs if j.id == job_id)

    def update(self, job_id: str, state: str, progress: int | None = None,
               message: str = "") -> None:
        if state not in STATES:
            raise ValueError("Kuyruk durumu bilinmiyor.")
        j = self.find(job_id)
        before = (j.state,j.progress,j.message)
        j.state = state
        if progress is not None:
            j.progress = max(0, min(100, int(progress)))
        j.message = message[:500]
        try:self._save()
        except Exception:
            j.state,j.progress,j.message=before
            raise

    def remove(self, job_id: str) -> bool:
        if self.find(job_id).state == "running":
            return False
        before=self.jobs
        self.jobs = [j for j in self.jobs if j.id != job_id]
        try:self._save()
        except Exception:
            self.jobs=before
            raise
        return True

    def move(self, job_id: str, step: int) -> bool:
        index = next(i for i, j in enumerate(self.jobs) if j.id == job_id)
        target = index + step
        if not 0 <= target < len(self.jobs):
            return False
        if self.jobs[index].state == "running" or self.jobs[target].state == "running":
            return False
        self.jobs[index], self.jobs[target] = self.jobs[target], self.jobs[index]
        try:self._save()
        except Exception:
            self.jobs[index],self.jobs[target]=self.jobs[target],self.jobs[index]
            raise
        return True

    def retry(self) -> int:
        count = 0
        for j in self.jobs:
            if j.state in ("failed", "stopped"):
                j.state, j.progress, j.message = "waiting", 0, ""
                count += 1
        if count:
            self._save()
        return count

    def clear_done(self) -> int:
        before = len(self.jobs)
        self.jobs = [j for j in self.jobs if j.state != "done"]
        if before != len(self.jobs):
            self._save()
        return before - len(self.jobs)

