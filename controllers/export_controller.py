"""ExportController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
import tempfile
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QFileDialog, QMessageBox
from core.safety_tools import safe_output, atomic_json_with_backup
from ui.export_options_dialog import ExportOptionsDialog
from workers.export_task import ExportThread
from controllers.paths import session_file

class ExportController:
    def _active_render(self):
        return (getattr(self,'_append_job',None) is not None and self._append_job.isRunning()) or (self.export_job is not None and self.export_job.isRunning()) or (
          self._preview_job is not None and self._preview_job.isRunning())
    def publish_pack(self):
        if not self.current_path or not self.model.clips:return
        folder=QFileDialog.getExistingDirectory(self,'Thumbnail ve yayın taslağı klasörü')
        if not folder:return
        from core.publish_pack import create_pack
        events,signals,settings=self._director_data if self._director_data else ([],None,self.auto_settings)
        chosen=max(self.model.clips,key=lambda c: ((signals.peak('motion',c.start,c.end)+signals.peak('audio',c.start,c.end)) if signals else c.duration))
        moment=chosen.event_ms if chosen.start<=chosen.event_ms<chosen.end else (chosen.start+chosen.end)//2
        try:
            thumb,meta=create_pack(self.current_path,folder,moment,settings.get('game','Genel'),self._format=='vertical',sum(c.start<=t<c.end for c in self.model.clips for t,_,_ in events));self._set_status('Yayın paketi hazır · '+thumb.name)
        except Exception as exc:QMessageBox.warning(self,'Yayın paketi',str(exc))
    def _render_dialog(self):
        window=ExportOptionsDialog(self,self._last_options)
        if window.exec()!=ExportOptionsDialog.DialogCode.Accepted:return None
        opts=window.options()
        try:opts.validate()
        except ValueError as exc:
            QMessageBox.warning(self,'MP4 ayarları',str(exc));return None
        self._last_options=opts;self._load_music()
        return opts
    def save_mp4(self):
        if self._marker_stage():self._set_status("Önce kill işaretlemeyi bitir veya iptal et");return
        if not self.current_path or not self.model.clips:
            QMessageBox.information(self,'MP4','Önce videoyu aç ve en az bir klip bırak.');return
        if self._active_render() or (self.batch_worker and self.batch_worker.isRunning()):
            QMessageBox.information(self,'MP4','Başka bir MP4 işlemi sürüyor.');return
        if self._format=='vertical' and self._last_options.profile not in ('vertical','tiktok','reels'):self._last_options.profile='vertical'
        elif self._format=='horizontal' and self._last_options.profile in ('vertical','tiktok','reels','proxy','proxy_vertical','proxy720','proxy720_vertical'):self._last_options.profile='1080p60'
        original=Path(self._source_files[0] if self._source_files else self.current_path)
        suggested=str(original.with_name(original.stem+('_shorts.mp4' if self._format=='vertical' else '_youtube.mp4')))
        path,_=QFileDialog.getSaveFileName(self,'Yeni MP4 kaydet',suggested,'MP4 (*.mp4)')
        if not path:return
        if not path.lower().endswith('.mp4'):path+='.mp4'
        try:
            for source in dict.fromkeys([self.current_path,*self._source_files]):safe_output(source,path)
        except (OSError,ValueError) as exc:QMessageBox.warning(self,'Çıktı hedefi',str(exc));return
        options=self._render_dialog()
        if not options:return
        self.pause()
        self.export_job=ExportThread(self.current_path,deepcopy(self.model.clips),path,options,self)
        self.export_job.progress.connect(self._export_progress)
        self.export_job.finished_ok.connect(self._export_success)
        self.export_job.failed.connect(self._export_failure)
        self.export_job.finished.connect(self._export_finished)
        self.import_button.setEnabled(False);self.open_project_button.setEnabled(False)
        self.export_button.setEnabled(False);self.batch_button.setEnabled(False)
        self.cancel_export_button.show();self.export_progress.setValue(0);self.export_progress.show()
        self._set_status('MP4 oluşturuluyor · Kaynak korunuyor',True)
        self.export_job.start()
    def _export_progress(self,percentage,message):
        self.export_progress.setValue(percentage);self._set_status(message,True)
    def cancel_export(self):
        worker = self._append_job if getattr(self,"_append_job",None) and self._append_job.isRunning() else self.export_job if self.export_job and self.export_job.isRunning() else self._preview_job
        if worker and worker.isRunning():
            worker.stopped=True;self._play_when_ready=False
            self.play_button.setText('▶ Oynat')
            self._set_status('Kodlama durduruluyor · İşlem iptal ediliyor',True)
    def _export_success(self,path):
        self.export_progress.setValue(100)
        self._set_status('MP4 tamamlandı: '+Path(path).name)
        QMessageBox.information(self,'MP4 hazır','Yeni MP4 kaydedildi:\n'+path)
    def _export_failure(self,message):
        self._set_status('MP4 tamamlanamadı: '+message)
        QMessageBox.warning(self,'MP4 oluşturulamadı',message)
    def _export_finished(self):
        self.import_button.setEnabled(True);self.open_project_button.setEnabled(True)
        self.export_button.setEnabled(True);self.batch_button.setEnabled(True)
        self.cancel_export_button.hide();self.export_progress.hide()
        if not (self._preview_job and self._preview_job.isRunning()):self._pulse.stop()
    def _preview_signature(self):
        if not self.current_path:return None
        try:
            stat=Path(self.current_path).stat()
            return (self.current_path,stat.st_size,stat.st_mtime_ns,self._format,self.model.to_dict()['clips'],asdict(self._last_options),self.auto_settings.get('preview_quality','quality'))
        except OSError:return None
    def _proxy_valid(self):
        return bool(self._proxy_key and self._proxy_path and Path(self._proxy_path).is_file() and self._proxy_key==self._preview_signature())
    def prepare_auto_preview(self):
        # Immediate source access, while a contiguous, real-effect preview is encoded.
        self.start_preview(autoplay=False)
        if self.auto_settings.get('auto_proxy',True):self.render_proxy(background=True)
    def start_preview(self,autoplay=True):
        if self._marker_stage():return
        if self.timeline.scan_view:self.leave_marker_view()
        self._source_review=None
        self.video.set_portrait(self._format=='vertical')
        if not self.current_path or not self.model.clips:return
        self._review_end=None;self._review_sequence=False
        if self._proxy_valid():self._activate_proxy(0,autoplay);return
        self.restore_source();self.focus_active_monitor();self._live=True
        self.preview_label.setText('CANLI MONTAJ');self._live_seek(0,self.model.clips[0].start)
        if autoplay:
            self.play();return
        self._set_status('Canlı montaj · Hazır olduğunda akıcı efektli önizlemeyi kullan')
        if autoplay and self.auto_settings.get('auto_proxy',True) and len(self.model.clips)>1 and not self._auto_state and not self._auto_ready and not self._active_render():self.render_proxy(background=True)
    def set_preview_quality(self, quality: str) -> None:
        if quality not in ('fast','quality'):return
        if self._active_render():self._set_status('Önce mevcut önizlemeyi bitir veya iptal et');return
        self.auto_settings['preview_quality']=quality
        try:atomic_json_with_backup(session_file().with_name('director_settings.json'),self.auto_settings)
        except OSError:self._set_status('Önizleme tercihi kaydedilemedi')
        self.render_proxy()
    def render_proxy(self,background=False):
        if self._marker_stage():return
        if not self.current_path or not self.model.clips or self._active_render():return
        if self._proxy_valid():
            if not background:self._activate_proxy(self.timeline.playhead,True)
            return
        if not background:self.pause()
        self.restore_source();self._release_preview()
        self._preview_temp=tempfile.TemporaryDirectory(prefix='sb_proxy_');path=str(Path(self._preview_temp.name)/'preview.mp4')
        opts=deepcopy(self._last_options);opts.profile=('proxy720_vertical' if self._format=='vertical' else 'proxy720') if self.auto_settings.get('preview_quality','quality')=='quality' else ('proxy_vertical' if self._format=='vertical' else 'proxy');opts.encoder='cpu';opts.quality=21 if '720' in opts.profile else 24;opts.intro_title='';opts.outro_title=''
        self._proxy_background=background;self._proxy_job_key=self._preview_signature()
        self._preview_snapshot=self.model.snapshot();self._preview_job=ExportThread(self.current_path,deepcopy(self.model.clips),path,opts,self)
        self._preview_job.progress.connect(self._export_progress);self._preview_job.finished_ok.connect(self._preview_ready);self._preview_job.failed.connect(self._preview_failure);self._preview_job.finished.connect(self._preview_finished)
        self.export_progress.setValue(0);self.export_progress.show();self.cancel_export_button.show();self._set_status('Akıcı efektli önizleme hazırlanıyor · Canlı kurgu kullanılabilir',True);self._preview_job.start()
    def _preview_ready(self,path):
        if not self._proxy_job_key or self._proxy_job_key!=self._preview_signature():
            self._play_when_ready=False;self.play_button.setText('▶ Oynat')
            self._set_status('Kurgu değişti · Eski önizleme kullanılmadı');return
        self._proxy_key=self._proxy_job_key;self._proxy_path=path
        from core.precision_edit import PreviewMap
        self._proxy_map=PreviewMap(self.model.clips,self.current_meta['fps'])
        if getattr(self,'_play_when_ready',False) and self._source_review is None and self._review_end is None:
            self._play_when_ready=False;self._activate_proxy(self.timeline.playhead,True)
        elif not self._proxy_background:self._activate_proxy(self.timeline.playhead,True)
        else:
            self._set_status('Akıcı efektli montaj hazır · Oynat veya Montaj Önizlemesi ile izle')
            self.preview_button.setToolTip('Hazır tek parça önizleme: gerçek efektler, kesimler ve ses')
            if self._source_review is None and self._review_end is None and self.player.playbackState()!=QMediaPlayer.PlaybackState.PlayingState:self._activate_proxy(self.timeline.playhead,False)
    def _activate_proxy(self,edit_ms=0,autoplay=True):
        self._source_review=None
        if not self._proxy_valid():return False
        self._live=False;self._live_pending=None;self._review_end=None;self._preview_mode=True;self.music_player.pause();self.program_video.set_portrait(False);self.program_video.set_look('none')
        self.preview_label.setText('AKICI MONTAJ · EFEKTLİ');self.restore_button.show()
        url=QUrl.fromLocalFile(self._proxy_path);target=self._proxy_map.to_render(edit_ms)
        if self.player.source()!=url:
            self.player.stop();self.player.setVideoSink(self.program_video.videoSink());self.program_stack.setCurrentIndex(1);self.program_video.attach_controls(self.monitor_overlay)
            self.focus_active_monitor();self.player.setPlaybackRate(self.playback_speed.currentData() or 1.);self.audio.setVolume(self.volume.value()/100)
            # Qt may ignore a seek before metadata arrives. Apply once after load.
            if getattr(self,'_proxy_load_slot',None):
                try:self.player.mediaStatusChanged.disconnect(self._proxy_load_slot)
                except (RuntimeError,TypeError):pass
            def loaded(status):
                if status not in (QMediaPlayer.MediaStatus.LoadedMedia,QMediaPlayer.MediaStatus.BufferedMedia,QMediaPlayer.MediaStatus.InvalidMedia):return
                try:self.player.mediaStatusChanged.disconnect(loaded)
                except (RuntimeError,TypeError):pass
                self._proxy_load_slot=None
                if self._preview_mode and self.player.source()==url and status!=QMediaPlayer.MediaStatus.InvalidMedia:
                    self.player.setPosition(target)
                    if autoplay:self.player.play()
            self._proxy_load_slot=loaded;self.player.mediaStatusChanged.connect(loaded);self.player.setSource(url)
        else:
            self.player.setPosition(target)
            if autoplay:self.player.play()
        self._set_status('Akıcı efektli önizleme · Tek video, gerçek geçişler ve ses');return True
    def _preview_failure(self,message):
        self._play_when_ready=False;self.play_button.setText("▶ Oynat")
        self._set_status('Önizleme tamamlanamadı: '+message+' · Canlı kurgu korunuyor')
        if not self._proxy_background:QMessageBox.warning(self,'Önizleme',message)
        self._release_preview()
    def _preview_finished(self):
        self.preview_button.setEnabled(True);self.export_progress.hide();self.cancel_export_button.hide()
        self._pulse.stop()
    def restore_source(self):
        if not self._preview_mode or not self.current_path:return
        if getattr(self,'_proxy_load_slot',None):
            try:self.player.mediaStatusChanged.disconnect(self._proxy_load_slot)
            except (RuntimeError,TypeError):pass
            self._proxy_load_slot=None
        self.player.stop();self.player.setVideoSink(self.video.videoSink());self.program_stack.setCurrentIndex(0);self.video.attach_controls(self.monitor_overlay)
        self.player.setSource(QUrl.fromLocalFile(self.current_path))
        self.preview_label.setText('KAYNAK');self.restore_button.hide()
        self._preview_mode=False
        self.focus_active_monitor()
        self.seek.setRange(0,self.model.total)
    def _release_preview(self):
        self._proxy_key=None;self._proxy_path=None;self._proxy_map=None
        if self._preview_temp:
            try:self._preview_temp.cleanup()
            except OSError:pass
            self._preview_temp=None
