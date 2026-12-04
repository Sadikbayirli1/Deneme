"""KillController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
import time
import subprocess
from copy import deepcopy
from PySide6.QtCore import QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QMessageBox, QInputDialog
from core.safety_tools import atomic_json_with_backup, load_json_with_backup
from engine.export_video import resolve_tool
from core.kill_scan import valid_region
from main_utils import format_time
from controllers.paths import session_file

class KillController:
    def kill_region_file(self):
        game=self.auto_settings.get('game','Genel')
        return session_file().with_name('kill_region.json' if game=='Genel' else 'kill_region_'+game.replace(' ','_')+'.json')
    def load_kill_region(self):
        try:
            r=load_json_with_backup(self.kill_region_file())['region']
            return r if valid_region(r) else None
        except (OSError,ValueError,KeyError,TypeError):return None
    def choose_kill_region(self):
        if not self.current_path or self._auto_state or (self._silence_scan and self._silence_scan.isRunning()):return False
        from ui.kill_region import RegionDialog
        pos=self.player.position()
        if self._preview_mode and self._proxy_map:
            _,pos=self.model.at_timeline(self._proxy_map.to_edit(pos))
        self.pause();self.restore_source()
        ff=resolve_tool('ffmpeg')
        if not ff:return False
        try:
            pos=max(0,min(pos,max(0,self.model.total-150)))/1000
            result=subprocess.run([ff,'-hide_banner','-loglevel','error','-ss',str(pos),'-noautorotate','-i',self.current_path,'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            pix=QPixmap();pix.loadFromData(result.stdout)
            if pix.isNull():raise ValueError('Video karesi alınamadı.')
            dlg=RegionDialog(pix,self)
            if not dlg.exec():return False
            atomic_json_with_backup(self.kill_region_file(),{'region':dlg.result_region})
            self._set_status('Kill sayacı alanı kaydedildi · Yeni videolarda da kullanılacak');return True
        except (OSError,ValueError,subprocess.TimeoutExpired) as e:
            QMessageBox.warning(self,'Sayaç seçimi',str(e));return False
    def death_template_file(self):
        return self.kill_region_file().with_name(self.kill_region_file().stem+'_death.json')
    def load_death_template(self):
        from core.death_filter import templates_from
        try:
            data=load_json_with_backup(self.death_template_file());return data if templates_from(data) else None
        except (OSError,ValueError,KeyError,TypeError):return None
    def choose_death_template(self):
        if not self.current_path or self._auto_state or self._auto_ready or self._active_render() or (self._silence_scan and self._silence_scan.isRunning()):return
        from ui.kill_region import RegionDialog
        from core.death_filter import capture_template,add_template,TYPES,templates_from,MAX_TEMPLATES
        collection=self.load_death_template()
        if len(templates_from(collection or {}))>=MAX_TEMPLATES:
            self._set_status('En fazla 9 şablon · Önce bir şablonu kaldır');return
        kind,ok=QInputDialog.getItem(self,'Şablon ekle','Ekran türü:',list(TYPES),0,False)
        if not ok:return
        pos=self.player.position()
        if self._preview_mode and self._proxy_map:
            _,pos=self.model.at_timeline(self._proxy_map.to_edit(pos))
        self.pause();self.restore_source()
        ff=resolve_tool('ffmpeg')
        if not ff:return
        try:
            pos=max(0,min(pos,max(0,self.model.total-150)))
            result=subprocess.run([ff,'-v','error','-ss',str(pos/1000),'-noautorotate','-i',self.current_path,'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            pix=QPixmap();pix.loadFromData(result.stdout)
            if pix.isNull():raise ValueError('Video karesi alınamadı.')
            dlg=RegionDialog(pix,self,death=True)
            if not dlg.exec():return
            item=capture_template(self.current_path,ff,self.current_meta,dlg.result_region,pos,kind)
            data=add_template(collection,item)
            atomic_json_with_backup(self.death_template_file(),data)
            self._set_status(f'{kind} şablonu eklendi · {len(item["samples"])+1} uyumlu kare · Toplam {len(data["templates"])} şablon')
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:QMessageBox.warning(self,'Ölüm şablonu',str(exc))
    def manage_death_templates(self):
        if self._auto_state or self._auto_ready or (self._silence_scan and self._silence_scan.isRunning()):return
        from core.death_filter import templates_from
        entries=templates_from(self.load_death_template() or {})
        if not entries:self._set_status('Kayıtlı ölüm/izleme şablonu yok');return
        labels=[f'{i+1}. {t["kind"]} · {1+len(t.get("samples",[]))} kare' for i,t in enumerate(entries)]
        choice,ok=QInputDialog.getItem(self,'Şablonları yönet','Kaldırılacak şablonu seç (İptal: değişiklik yok):',labels,0,False)
        if not ok:return
        del entries[labels.index(choice)]
        try:
            atomic_json_with_backup(self.death_template_file(),{'schema':2,'templates':entries})
            self._set_status(f'Şablon kaldırıldı · {len(entries)} kayıt kaldı')
        except OSError as exc:self._set_status(str(exc))
    def clear_death_template(self):
        if self._auto_state or self._auto_ready or (self._silence_scan and self._silence_scan.isRunning()):return
        try:
            atomic_json_with_backup(self.death_template_file(),{'schema':2,'templates':[]})
            self._set_status('Ölüm şablonu devre dışı')
        except OSError as exc:self._set_status(str(exc))
    def show_kill_review(self):
        self.kill_review.refresh();self.effect_panel.show();self.effect_tabs.setCurrentWidget(self.kill_review)
    def remove_kill_badges(self):
        if self._auto_state or self._auto_ready or (self._silence_scan and self._silence_scan.isRunning()):return
        self.auto_settings['badges']=False;self._last_options.badges=False
        clips=deepcopy(self.model.clips)
        for c in clips:c.kill_badge=False
        self.model._change(clips,self.model.selected);self._changed('KILL yazıları kaldırıldı');self._store_draft()
        try:atomic_json_with_backup(session_file().with_name('director_settings.json'),self.auto_settings)
        except OSError:pass
    def director_report(self):
        from PySide6.QtWidgets import QDialog,QVBoxLayout,QPlainTextEdit,QDialogButtonBox
        dlg=QDialog(self);dlg.setWindowTitle('Otomatik montaj raporu');dlg.resize(570,460);layout=QVBoxLayout(dlg)
        pending=self._auto_ready or self._auto_state
        clips=pending['kept'] if pending else self.model.clips
        report=pending.get('report',[]) if pending else (self._scan_audit or self._director_report)
        if not pending and self._scan_audit and self._director_report and self._director_report!=self._scan_audit:
            report=self._director_report if all(line in self._director_report for line in self._scan_audit) else ['Son tarama:']+self._scan_audit+['','Son uygulanan kurgu:']+self._director_report
        text=QPlainTextEdit();text.setReadOnly(True)
        text.setPlainText('\n'.join(report+['','Klip planı:']+[f'{i+1:02d} | {c.start/1000:.2f}–{c.end/1000:.2f} sn | {c.effect} | {c.transition} | {c.speed:g}×' for i,c in enumerate(clips)]) if report else 'Henüz otomatik montaj taranmadı.')
        layout.addWidget(text)
        from PySide6.QtWidgets import QComboBox,QPushButton,QHBoxLayout
        events=pending.get('director',([],))[0] if pending else self._auto_events if hasattr(self,'_auto_events') and self._scan_audit else self._director_data[0] if self._director_data else []
        if events:
            row=QHBoxLayout();combo=QComboBox()
            for t,a,b in events:combo.addItem(f'{t/1000:.3f} sn | {a} → {b}',t)
            row.addWidget(combo,1);jump=QPushButton('Kaynakta göster');row.addWidget(jump);layout.addLayout(row)
            def show_event():
                t=combo.currentData();dlg.accept();self.pause();self._live=False;self._live_pending=None;self._review_end=None;self.restore_source();self.player.setPosition(t);self._set_status(f'Kaynak · {t/1000:.3f} sn')
            jump.clicked.connect(show_event)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.rejected.connect(dlg.reject);layout.addWidget(buttons);dlg.exec()
    def clear_review(self):
        self._source_review=None
        self._pending_review=False
        self._review_end=None;self._review_sequence=False;self._review_pending=False
        self._review_items=[];self._review_index=-1;self._review_kept=0
        self.review_bar.hide();self.review_combo.clear()
    def show_review(self,kept,removed):
        self._review_kept=len(kept)
        self._review_items=[(c.start,c.end,i) for i,c in enumerate(kept)]+[(a,b,-1) for a,b in removed]
        for i,(a,b,idx) in enumerate(self._review_items):
            self.review_combo.addItem(('Kalan' if idx>=0 else 'Silinen')+f' {format_time(a)} – {format_time(b)}')
        self.review_bar.show();self.review_combo.setCurrentIndex(0)
        self.focus_active_monitor()
        self.player.setPosition(kept[0].start)
        self._set_status(f'OTO tamamlandı · {len(kept)} klip, {len(removed)} silinen bölüm · Mevcut oynatıcıdan izle')
    def play_review(self,index,sequence=False):
        self._source_review=None
        self._live=False;self._live_pending=None
        if sequence and not self._pending_review:self.start_preview();return
        self.player.setPlaybackRate(self.playback_speed.currentData() or 1.)
        if not 0<=index<len(self._review_items):return
        self.restore_source();self.focus_active_monitor()
        self.player.pause()
        a,b,clip=self._review_items[index]
        if clip>=0 and not self._pending_review:self.choose_clip(clip)
        self._review_index=index;self._review_sequence=sequence;self._review_end=b;self._review_pending=True;self._review_deadline=time.monotonic()+2.5
        self.review_combo.setCurrentIndex(index);self.player.setPosition(a);self.player.play()
    def play_source_range(self, start: int, end: int) -> None:
        """Inspect original footage, including portions absent from the edit."""
        if not self.current_path or (self._auto_state and not self._team_paused):return
        a=max(0,int(start));b=min(self.model.total,int(end))
        if b<=a:return
        self.pause();self.restore_source();self._live=False;self._live_pending=None
        self._review_end=None;self._review_sequence=False;self._source_review=(a,b)
        self._review_pending=True;self._review_deadline=time.monotonic()+5
        self.music_player.pause();self.video.set_look('none');self.video.set_portrait(False)
        self.audio.setVolume(self.volume.value()/100);self.player.setPlaybackRate(self.playback_speed.currentData() or 1.)
        self.focus_active_monitor();self.preview_label.setText('KAYNAK · İNCELEME');self.seek.setRange(0,self.model.total)
        url=QUrl.fromLocalFile(self.current_path)
        previous=getattr(self,'_review_load_slot',None)
        if previous:
            try:self.player.mediaStatusChanged.disconnect(previous)
            except (TypeError,RuntimeError):pass
        self._review_load_slot=None
        def begin(status=None):
            if status is not None and status not in (QMediaPlayer.MediaStatus.LoadedMedia,QMediaPlayer.MediaStatus.BufferedMedia,QMediaPlayer.MediaStatus.InvalidMedia):return
            if status is not None:
                try:self.player.mediaStatusChanged.disconnect(begin)
                except (TypeError,RuntimeError):pass
                self._review_load_slot=None
            if self._source_review!=(a,b) or self.player.source()!=url:return
            if status==QMediaPlayer.MediaStatus.InvalidMedia:
                self._set_status('Kaynak video açılamadı');return
            self._review_deadline=time.monotonic()+5;self.player.setPosition(a);self.player.play()
        if self.player.source()==url and self.player.mediaStatus() in (QMediaPlayer.MediaStatus.LoadedMedia,QMediaPlayer.MediaStatus.BufferedMedia,QMediaPlayer.MediaStatus.BufferingMedia):begin()
        else:
            self._review_load_slot=begin;self.player.mediaStatusChanged.connect(begin)
            if self.player.source()!=url:self.player.setSource(url)
        self._set_status(f'Kaynak inceleme · {a/1000:.3f}–{b/1000:.3f} sn · Montaj değiştirilmedi')
    def return_to_montage(self) -> None:
        if self._marker_stage():return
        self.leave_marker_view()
        self._source_review=None;self._review_pending=False;self.video.set_portrait(self._format=='vertical')
        if self._auto_ready and self._auto_ready.get('team'):self.preview_team()
        else:self.start_preview(autoplay=True)
