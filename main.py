"""S.b Editör V5.42 — recovered standalone GUI (Windows / PySide6)."""
from __future__ import annotations
import sys
from pathlib import Path

from PySide6.QtCore import QUrl, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QIcon
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QGraphicsOpacityEffect

from core.edit_model import EditModel
from core.safety_tools import load_json_with_backup
from engine.export_options import ExportOptions
from ui.batch_actions import BatchActions

VERSION='5.44'


from controllers.paths import session_file
from controllers.auto_controller import AutoController
from controllers.marker_controller import MarkerController
from controllers.kill_controller import KillController
from controllers.project_controller import ProjectController
from controllers.export_controller import ExportController
from controllers.playback_controller import PlaybackController
from controllers.edit_controller import EditController
from controllers.media_controller import MediaController

class MainWindow(MarkerController,AutoController,KillController,ProjectController,ExportController,PlaybackController,EditController,MediaController,BatchActions,QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('S.b Editör V5.42 · Pro Studio')
        icon=Path(__file__).resolve().parent/'assets'/'editor_icon.png'
        if getattr(sys,'frozen',False):
            icon=Path(getattr(sys,'_MEIPASS',Path(sys.executable).parent))/'assets'/'editor_icon.png'
        if icon.is_file():self.setWindowIcon(QIcon(str(icon)))
        self.resize(1530,970);self.setMinimumSize(720,480)
        self.setAcceptDrops(True)
        self.model=EditModel();self.selection_target="video";self.audio_source=0;self._selecting=False;self.current_path=None
        self.manual_events=[];self._marked_kills=[];self._append_job=None;self._source_files=[];self._source_boundaries=[];self._append_from=0
        self.current_meta=None;self.project_path=None;self.dirty=False
        self.export_job=None;self._preview_job=None;self._preview_temp=None;self._proxy_key=None;self._proxy_path=None;self._proxy_map=None;self._proxy_background=False
        self._media_scan=None;self._silence_scan=None;self._auto_timer=QTimer(self);self._auto_timer.timeout.connect(self._auto_step);self._auto_state=None;self._auto_ready=None
        self._task_runner=None;self._team_paused=False;self._pending_review=False;self._team_checkpoint_error=False
        self._review_items=[];self._review_index=-1;self._review_sequence=False;self._review_end=None;self._review_pending=False;self._source_review=None
        self._live=False;self._live_index=0;self._live_pending=None;self._thumbnails={};self._preview_mode=False;self._restoring=False
        self._last_options=ExportOptions()
        from core.auto_director import validate_settings
        self.auto_settings=validate_settings({})
        self._format='horizontal';self._drafts={};self._director_data=None;self._director_report=[];self._scan_audit=[];self._auto_events=[];self._context=None
        try:
            from core.auto_director import validate_settings
            self.auto_settings=validate_settings(load_json_with_backup(session_file().with_name('director_settings.json')))
        except (OSError,ValueError,TypeError):pass
        self.init_batch()
        from studio_ui import build_studio_ui
        build_studio_ui(self)
        self.music_duration=0;self.music_player=QMediaPlayer(self);self.music_audio=QAudioOutput(self);self.music_player.setAudioOutput(self.music_audio)
        self.music_player.errorOccurred.connect(lambda error,description:self._set_status('A2 oynatma sorunu: '+description[:100]))
        self.music_player.mediaStatusChanged.connect(lambda status:self._sync_music(self.timeline.playhead,True) if status==QMediaPlayer.MediaStatus.LoadedMedia else None)
        self.player.positionChanged.connect(self._on_position)
        self.player.playbackStateChanged.connect(self._on_playback)
        self.player.errorOccurred.connect(self._media_error)
        led_opacity=QGraphicsOpacityEffect(self.status_led)
        self.status_led.setGraphicsEffect(led_opacity)
        self._pulse=QPropertyAnimation(led_opacity,b'opacity',self)
        self._pulse.setDuration(900);self._pulse.setStartValue(0.28);self._pulse.setEndValue(1.0)
        self._pulse.setLoopCount(-1);self._pulse.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._auto_save=QTimer(self);self._auto_save.timeout.connect(self.autosave)
        self._auto_save.start(45000)
        self._set_status('Hazır · Videonu seç veya sürükle')
        QTimer.singleShot(650,self.offer_recovery)

    def _set_status(self,message,busy=False):
        self.status_message.setText(message)
        if busy:
            if self._pulse.state()!=QPropertyAnimation.State.Running:self._pulse.start()
        else:self._pulse.stop();self.status_led.graphicsEffect().setOpacity(1.0)

    def _media_error(self,error,description):
        if error!=QMediaPlayer.Error.NoError:
            self._set_status('Oynatma sorunu: '+(description or 'Medya desteklenmiyor')[:110])


    def closeEvent(self,event):
        if self._auto_state or self._auto_ready:self.cancel_auto()
        if self.dirty and self.current_path:
            prompt=QMessageBox(self)
            prompt.setWindowTitle('Kaydedilmemiş düzenlemeler')
            prompt.setText('Projede kaydedilmemiş düzenlemeler var.')
            save=prompt.addButton('Projeyi Kaydet',QMessageBox.ButtonRole.AcceptRole)
            discard=prompt.addButton('Kaydetmeden çık',QMessageBox.ButtonRole.DestructiveRole)
            discard.setObjectName('danger')
            backup=prompt.addButton('Otomatik yedekle çık',QMessageBox.ButtonRole.ActionRole)
            cancel=prompt.addButton('İptal',QMessageBox.ButtonRole.RejectRole)
            prompt.exec()
            if prompt.clickedButton() in (cancel,None):
                event.ignore();return
            if prompt.clickedButton()==save and not self.save_project():event.ignore();return
            if prompt.clickedButton()==backup:self.autosave()
        if not self.batch_allow_close():event.ignore();return
        for worker in (self.export_job,self._preview_job,self._append_job):
            if worker and worker.isRunning():
                answer=QMessageBox.question(self,'Dışa aktarma sürüyor',
                    'Video işlemini iptal edip çıkmak istiyor musun?',
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                if answer!=QMessageBox.StandardButton.Yes:event.ignore();return
                worker.stopped=True
                if not worker.wait(12000):
                    QMessageBox.warning(self,'Kodlama','Kodlama hâlâ durmadı. Pencere kapatılmadı.')
                    event.ignore();return
        if self._silence_scan and self._silence_scan.isRunning():
            self._silence_scan.cancel()
            if not self._silence_scan.wait(6000):event.ignore();return
        self._cancel_media_scan()
        self.player.stop();self.player.setSource(QUrl());self.music_player.stop();self.music_player.setSource(QUrl())
        self._release_preview()
        self.kill_review.shutdown()
        event.accept()


def main():
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    from ui.theme import STUDIO_STYLE
    app.setStyleSheet(STUDIO_STYLE)
    window=MainWindow();window.showMaximized()
    return app.exec()

if __name__=='__main__':sys.exit(main())
