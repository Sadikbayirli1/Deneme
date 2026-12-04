"""MP4 dışa aktarma arayüz eylemleri."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox, QProgressDialog
from workers.export_task import ExportThread
from ui.export_options_dialog import ExportOptionsDialog

class ExportActions:
    def save_mp4(self):
        if getattr(self, 'batch_worker', None) is not None and self.batch_worker.isRunning():
            QMessageBox.information(self, 'MP4', 'Toplu MP4 kuyruğu çalışırken tekil dışa aktarma başlatılamaz.')
            return
        if getattr(self,'_montage_job',None) and self._montage_job.isRunning():
            QMessageBox.information(self,'MP4','Önce montaj önizlemesinin hazırlanmasını bitir.')
            return
        if self._auto_busy:
            QMessageBox.information(self,'OTO çalışıyor','Önce OTO işlemini durdur veya bitmesini bekle.')
            return
        if self._auto_timer.isActive():
            QMessageBox.information(self,'OTO devam ediyor','Önce OTO işleminin bitmesini bekle veya durdur.')
            return
        if self._effect_preview_mode:self.restore_source()
        if not self.current_path or not self.model.clips:
            QMessageBox.information(self,'MP4 kaydet','Önce video yükle ve en az bir klip bırak.')
            return
        path,_=QFileDialog.getSaveFileName(self,'Montajı MP4 kaydet',str(Path(self.current_path).with_name(Path(self.current_path).stem+'_montaj.mp4')),'MP4 (*.mp4)')
        if not path: return
        if not path.lower().endswith('.mp4'): path+='.mp4'
        if self.export_job is not None and self.export_job.isRunning():
            QMessageBox.information(self,'MP4','Zaten bir dışa aktarma işlemi çalışıyor.')
            return
        settings=ExportOptionsDialog(self)
        if settings.exec()!=settings.Accepted: return
        self.player.pause();self.export_button.setEnabled(False)
        self.export_job=ExportThread(self.current_path,self.model.clips.copy(),path,settings.options())
        self.export_progress=QProgressDialog('MP4 hazırlanıyor…','İptal',0,100,self)
        self.export_progress.setWindowTitle('Video dışa aktar')
        self.export_progress.setMinimumDuration(0)
        self.export_progress.show()
        self.export_progress.canceled.connect(lambda:setattr(self.export_job,'stopped',True))
        self.export_job.progress.connect(lambda p,m:(self.export_progress.setValue(p),self.export_progress.setLabelText(m)))
        self.export_job.finished_ok.connect(self._export_success)
        self.export_job.failed.connect(self._export_failure)
        self.export_job.finished.connect(lambda:self.export_button.setEnabled(True))
        self.export_job.start()

    def _export_success(self,path):
        self.export_progress.setValue(100)
        QMessageBox.information(self,'MP4 hazır',f'Dosyan kaydedildi:\n{path}')

    def _export_failure(self,message):
        self.export_progress.close()
        QMessageBox.warning(self,'MP4 oluşturulamadı',message)

