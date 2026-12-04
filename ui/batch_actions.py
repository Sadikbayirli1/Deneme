"""Part 12: ana pencereyle toplu MP4 kuyruğu entegrasyonu."""
from __future__ import annotations
import logging
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox, QDialog
from core.batch_queue import BatchQueue, default_queue_file
from ui.export_options_dialog import ExportOptionsDialog
from ui.batch_dialog import BatchDialog
from workers.batch_export_task import BatchExportThread


class BatchActions:
    def init_batch(self):
        self.batch_worker = None
        self.batch_dialog = None
        self._batch_load_warning = None
        try:
            self.batch_queue = BatchQueue()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logging.getLogger(__name__).exception('Kuyruk dosyası açılamadı')
            self._batch_load_warning = str(exc)
            # Bozuk dosya korunur: kurtarma dosyası ayrı isimlidir.
            self.batch_queue = BatchQueue(default_queue_file().with_name('batch_queue_recovery.json'))

    def open_batch_queue(self):
        if self.batch_dialog is None:
            self.batch_dialog = BatchDialog(self)
        self.batch_dialog.refresh()
        self.batch_dialog.show()
        self.batch_dialog.raise_()
        self.batch_dialog.activateWindow()
        if self._batch_load_warning:
            QMessageBox.warning(self, 'Kuyruk dosyası okunamadı',
                'Önceki kuyruk dosyasına dokunulmadı. Ayrı kurtarma kuyruğu açıldı.\n' +
                self._batch_load_warning[:300])
            self._batch_load_warning = None

    def _batch_refresh(self):
        if self.batch_dialog is not None:
            self.batch_dialog.refresh()

    def batch_add(self):
        if not self.current_path or not self.model.clips:
            QMessageBox.information(self, 'Kuyruk', 'Önce bir video yükle ve montajı hazırla.')
            return
        suggested = Path(self.current_path).with_name(Path(self.current_path).stem+'_kuyruk.mp4')
        output, _ = QFileDialog.getSaveFileName(self, 'Kuyruk MP4 hedefi', str(suggested), 'MP4 (*.mp4)')
        if not output:
            return
        if not output.lower().endswith('.mp4'):
            output += '.mp4'
        settings = ExportOptionsDialog(self)
        if settings.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            job = self.batch_queue.add(self.current_path, self.model.clips,
                                       output, settings.options())
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Kuyruğa eklenemedi', str(exc))
            return
        self.statusBar().showMessage(f'Kuyruğa eklendi: {Path(job.destination).name}')
        self._batch_refresh()

    def batch_start(self):
        if self.batch_worker is not None and self.batch_worker.isRunning():
            return
        if (self.export_job is not None and self.export_job.isRunning()) or (
            getattr(self, '_preview_job', None) is not None and self._preview_job.isRunning()):
            QMessageBox.information(self, 'Kuyruk', 'Önce dışa aktarmayı veya montaj önizlemesini bitir.')
            return
        jobs = [j for j in self.batch_queue.jobs if j.state == 'waiting']
        if not jobs:
            QMessageBox.information(self, 'Kuyruk', 'Bekleyen iş yok. Duran işlerde Tekrar Dene kullan.')
            return
        self.batch_worker = BatchExportThread(jobs, self)
        self.batch_worker.started_job.connect(self._batch_started)
        self.batch_worker.item_progress.connect(self._batch_progress)
        self.batch_worker.item_done.connect(self._batch_done)
        self.batch_worker.item_failed.connect(self._batch_failed)
        self.batch_worker.item_stopped.connect(self._batch_stopped)
        self.batch_worker.finished.connect(self._batch_finished)
        self.batch_worker.start()
        self._batch_refresh()

    def batch_stop(self):
        if self.batch_worker is not None and self.batch_worker.isRunning():
            self.batch_worker.stopped = True
            self.statusBar().showMessage('Kuyruk durduruluyor; FFmpeg kapanması bekleniyor…')

    def _batch_started(self, uid):
        self.batch_queue.update(uid, 'running', 0, 'Kodlama başladı')
        self._batch_refresh()

    def _batch_progress(self, uid, pct, message):
        job = self.batch_queue.find(uid)
        if job.state != 'running':
            return
        job.progress = max(0, min(100, pct))
        job.message = message[:500]
        self.statusBar().showMessage(f'Kuyruk: {Path(job.destination).name} %{job.progress}')
        self._batch_refresh()

    def _batch_done(self, uid, output):
        self.batch_queue.update(uid, 'done', 100, f'MP4 hazır: {output}')
        self._batch_refresh()

    def _batch_failed(self, uid, message):
        self.batch_queue.update(uid, 'failed', message=message)
        self._batch_refresh()

    def _batch_stopped(self, uid):
        self.batch_queue.update(uid, 'stopped', message='Kullanıcı durdurdu; tekrar denenebilir.')
        self._batch_refresh()

    def _batch_finished(self):
        completed = sum(j.state == 'done' for j in self.batch_queue.jobs)
        failed = sum(j.state == 'failed' for j in self.batch_queue.jobs)
        self.statusBar().showMessage(f'Kuyruk bitti · {completed} tamamlanan, {failed} hata')
        self._batch_refresh()

    def batch_move(self, step):
        uid = self.batch_dialog.selected_id() if self.batch_dialog else None
        if uid and self.batch_queue.move(uid, step):
            self._batch_refresh()

    def batch_remove(self):
        uid = self.batch_dialog.selected_id() if self.batch_dialog else None
        if uid and (self.batch_worker is None or not self.batch_worker.isRunning()):
            self.batch_queue.remove(uid)
            self._batch_refresh()

    def batch_retry(self):
        if self.batch_worker is None or not self.batch_worker.isRunning():
            self.batch_queue.retry()
            self._batch_refresh()

    def batch_clear_done(self):
        if self.batch_worker is None or not self.batch_worker.isRunning():
            self.batch_queue.clear_done()
            self._batch_refresh()

    def batch_allow_close(self) -> bool:
        if self.batch_worker is None or not self.batch_worker.isRunning():
            return True
        reply = QMessageBox.question(self, 'Toplu işlem sürüyor',
            'Kuyruk çalışıyor. Devam eden işi iptal edip çıkmak istiyor musun?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return False
        self.batch_worker.stopped = True
        if not self.batch_worker.wait(10000):
            QMessageBox.warning(self, 'Kuyruk', 'FFmpeg henüz durmadı. Biraz sonra tekrar dene.')
            return False
        # Sinyaller uygulama kapanmadan yetişmeyebilir; yarım kalan durumu koru.
        for job in self.batch_queue.jobs:
            if job.state == 'running':
                self.batch_queue.update(job.id, 'stopped', message='Uygulama kapatıldı.')
        return True

