"""MediaController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import QUrl, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFileDialog, QMessageBox
from engine.export_video import probe_video
from workers.media_scan import MediaScan
from main_utils import is_video_path, format_time

class MediaController:
    def dragEnterEvent(self,event):
        urls=event.mimeData().urls()
        if urls and any(u.isLocalFile() and is_video_path(u.toLocalFile()) for u in urls):
            event.acceptProposedAction()
        else:event.ignore()
    def dropEvent(self,event):
        paths=[u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile() and is_video_path(u.toLocalFile())]
        if paths:
            if self.current_path:self.append_files(paths)
            elif self.load_file(paths[0]) and len(paths)>1:self.append_files(paths[1:])
            event.acceptProposedAction()
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'timeline_scroll'):QTimer.singleShot(0,self.update_zoom)
    def select_file(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Video ekle' if self.current_path else 'Video aç',str(Path.home()),
                 'Videolar (*.mp4 *.mkv *.mov *.avi *.webm *.m4v)')
        if not paths:return
        if self.current_path:self.append_files(paths)
        elif self.load_file(paths[0]) and len(paths)>1:self.append_files(paths[1:])
    def new_video_project(self):
        path,_=QFileDialog.getOpenFileName(self,'Yeni proje / mevcut kurguyu değiştir',str(Path.home()),'Videolar (*.mp4 *.mkv *.mov *.avi *.webm *.m4v)')
        if path:self.load_file(path)
    def append_files(self,paths):
        if not paths:return
        if self._active_render() or self._auto_state or self._auto_ready or (self._silence_scan and self._silence_scan.isRunning()):
            self._set_status('Önce devam eden işlemi bitir veya iptal et');return
        if self._format!='horizontal':
            self.switch_format('horizontal')
            if self._format!='horizontal':self._set_status('Önce yatay kurguya dön');return
        from workers.source_append import SourceAppend
        from controllers.paths import session_file
        self.leave_marker_view();self.pause();self.restore_source();self.clear_review();self._cancel_media_scan()
        self._append_snapshot=self.model.snapshot();self._append_source=self.current_path
        self._append_paths=list(paths);self._append_had_edit=bool(self._director_data or self.dirty or len(self.model.clips)!=1 or (self.model.clips and (self.model.clips[0].start!=0 or self.model.clips[0].end!=self.model.total)))
        self._append_job=SourceAppend(self.current_path,paths,session_file().parent/'joined_media',self)
        self._append_job.progress.connect(lambda n:self._export_progress(n,'Video ekleniyor · Mevcut kurgu korunuyor'))
        self._append_job.ready.connect(self._append_ready);self._append_job.failed.connect(lambda msg:self._set_status('Video eklenemedi · Eski kurgu korundu: '+msg))
        self._append_job.finished.connect(self._export_finished)
        self.export_progress.setValue(0);self.export_progress.show();self.cancel_export_button.show();self._set_status('Video ekleniyor · Kaynaklar korunuyor',True);self._append_job.start()
    def _append_ready(self,result):
        from core.source_join import extend_edit
        path,meta,ends=result
        if self.current_path!=self._append_source or self.model.snapshot()!=self._append_snapshot:
            Path(path).unlink(missing_ok=True);self._set_status('Kurgu değişti · Video eklenmedi');return
        old_total=self.model.total;old_source=self.current_path
        ends[0]=max(old_total,ends[0])
        try:extend_edit(self.model,ends[0],meta['duration_ms'],ends[1:-1])
        except ValueError as exc:Path(path).unlink(missing_ok=True);self._set_status(str(exc));return
        self._source_files=list(getattr(self,'_source_files',[]) or [old_source])+self._append_paths
        self._source_boundaries=list(getattr(self,'_source_boundaries',[]))+ends[:-1]
        if self._append_had_edit and not getattr(self,'_append_from',0):self._append_from=ends[0]
        self._director_data=None;self._context=None;self._task_runner=None;self._scan_audit=[];self._auto_events=[]
        for draft in self._drafts.values():
            draft['edit']['total']=self.model.total;draft['edit']['duration_ms']=self.model.total
        self.player.stop();self.player.setSource(QUrl());self._release_preview();self._live=False;self._live_pending=None
        self.current_path=path;self.current_meta=meta;self.dirty=True;self._thumbnails={};self.timeline.set_thumbnails({});self.timeline.set_waveform([])
        self.file_label.setText(f'{len(self._source_files)} kaynak video');self.path_label.setText('Birleştirilmiş çalışma kaynağı · özgün dosyalar korunuyor')
        self.source_info.setText(f"{meta['width']}×{meta['height']} · {meta['fps']:.2f} FPS · {format_time(self.model.total)}")
        self.player.setSource(QUrl.fromLocalFile(path));self.seek.setRange(0,self.model.total);self.timeline.playhead=0;self._refresh_edit();self._refresh_events();self._update_format_ui();self._store_draft();self._start_media_scan();self.autosave()
        self._set_status('Video sona eklendi · Önceki klipler korundu · OTO ile devam et')
    def load_file(self,path,*,ignore_busy=False):
        if not ignore_busy and self._active_render():
            QMessageBox.information(self,'İşlem sürüyor','Önce MP4 veya önizleme işlemini bitir.');return False
        if self._auto_ready or self._auto_state or (self._silence_scan and self._silence_scan.isRunning()):
            QMessageBox.information(self,'OTO sürüyor','Önce sessizlik taramasını durdur.');return False
        if not is_video_path(path):
            QMessageBox.warning(self,'Geçersiz video','Kaynak video mevcut değil veya biçimi desteklenmiyor.');return False
        try:
            meta=probe_video(path)
        except (OSError,ValueError,RuntimeError) as exc:
            QMessageBox.warning(self,'Video okunamadı',str(exc));return False
        if self.dirty and self.current_path:
            choice=QMessageBox.question(self,'Kaydedilmemiş montaj','Mevcut montajı kaydetmek ister misin?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
            if choice==QMessageBox.StandardButton.Cancel:return False
            if choice==QMessageBox.StandardButton.Save and not self.save_project():return False
        self.leave_marker_view();self._marked_kills=[]
        self._cancel_media_scan()
        self.clear_review()
        self._live=False;self._live_pending=None;self.player.stop();self._preview_mode=False
        self.player.setVideoSink(self.video.videoSink());self.program_stack.setCurrentIndex(0);self.video.attach_controls(self.monitor_overlay)
        self.focus_active_monitor()
        self._release_preview()
        self.video.clear();self.video.set_look("none");self.selection_target="video";self.timeline.target="video"
        self.current_path=str(Path(path).resolve());self.current_meta=meta
        self._source_files=[self.current_path];self._source_boundaries=[];self._append_from=0
        self.model.load(meta['duration_ms']);self.project_path=None;self.dirty=False
        self._format='horizontal';self._drafts={};self._director_data=None;self._director_report=[];self._scan_audit=[];self._auto_events=[];self._context=None
        self._task_runner=None;self._team_paused=False;self.agent_panel.status.setText('Otomatik montajı başlat.');self.agent_panel.refresh();self.timeline.agent_pointers=[]
        self._last_options.badges=False;self._last_options.profile='1080p60';self._last_options.intro_title='';self._last_options.outro_title='';self._last_options.overlay_text='';self._last_options.subtitles_path='';self._last_options.sfx=False
        self._update_format_ui()
        self.selection_target='video';self.timeline.target='video';self.select_target('video',self.model.selected)
        self._last_options.music_path="";self._last_options.music_offset_ms=0;self._last_options.music_source_ms=0;self._last_options.music_length_ms=0;self.music_duration=0;self.music_player.stop();self.music_player.setSource(QUrl())
        self.manual_events=[]
        self.file_label.setText(Path(path).name)
        self.path_label.setText(str(Path(path).parent))
        self.source_info.setText(f"{meta['width']}×{meta['height']}  •  {meta['fps']:.1f} FPS  •  "
                                 f"{format_time(meta['duration_ms'])}\n"+
                                 ('Oyun sesi var' if meta['has_audio'] else 'Ses akışı yok'))
        self.pages.setCurrentIndex(1)
        self.seek.setRange(0,meta['duration_ms'])
        self.player.setSource(QUrl.fromLocalFile(self.current_path))
        self._thumbnails={};self.timeline.set_thumbnails({});self.timeline.set_waveform([])
        self.preview_label.setText('KAYNAK')
        self.restore_button.hide()
        self._refresh_edit()
        self._refresh_events()
        self._start_media_scan()
        self._set_status('Yüklendi · Kaynak video değiştirilmeyecek: '+Path(path).name)
        return True
    def _cancel_media_scan(self):
        if self._media_scan and self._media_scan.isRunning():
            self._media_scan.cancel();self._media_scan.wait(6000)
        self._media_scan=None
    def _start_media_scan(self):
        if not self.current_path:return
        current=self.current_path
        worker=MediaScan(current,self.model.total,self.current_meta['has_audio'],self)
        self._media_scan=worker
        def add_thumb(i,data):
            if self.current_path!=current:return
            pix=QPixmap();pix.loadFromData(data)
            if pix.isNull():return
            self._thumbnails[i]=pix;self.timeline.set_thumbnails(self._thumbnails)
        worker.thumbnail.connect(add_thumb)
        worker.waveform.connect(lambda values:self.timeline.set_waveform(values) if self.current_path==current else None)
        worker.finished_notice.connect(lambda msg:self._set_status(msg))
        worker.start()
