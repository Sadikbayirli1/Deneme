"""Part 12: işleri sırayla dışa aktaran iptal edilebilir QThread."""
from __future__ import annotations
import logging
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from core.batch_queue import BatchJob
from engine.export_video import export_segments


class BatchExportThread(QThread):
    started_job = Signal(str)
    item_progress = Signal(str, int, str)
    item_done = Signal(str, str)
    item_failed = Signal(str, str)
    item_stopped = Signal(str)
    queue_finished = Signal()

    def __init__(self, jobs: list[BatchJob], parent=None):
        super().__init__(parent)
        self.jobs = list(jobs)
        self.stopped = False

    def run(self):
        try:
            for job in self.jobs:
                if self.stopped:
                    break
                self.started_job.emit(job.id)
                try:
                    # Kaynak dosya ve hedef son anda da kontrol edilir.
                    if not Path(job.source).is_file():
                        raise FileNotFoundError('Kaynak video artık bulunamıyor.')
                    if Path(job.destination).exists():
                        raise FileExistsError('Çıktı dosyası zaten mevcut; üzerine yazılmadı.')
                    output = export_segments(job.source, job.clips, job.destination,
                        options=job.options, cancel=lambda: self.stopped,
                        progress=lambda p, s, uid=job.id:
                            self.item_progress.emit(uid, int(p), str(s)))
                    if not Path(output).is_file():
                        raise RuntimeError('MP4 dosyası oluşmadı.')
                    self.item_done.emit(job.id, str(output))
                except InterruptedError:
                    self.item_stopped.emit(job.id)
                    break
                except Exception as exc:
                    logging.getLogger(__name__).exception('Kuyruk işi başarısız: %s', job.id)
                    self.item_failed.emit(job.id, str(exc)[:500])
                    if self.stopped:
                        break
        finally:
            self.queue_finished.emit()

