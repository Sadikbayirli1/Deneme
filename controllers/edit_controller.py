"""EditController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
import subprocess
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox, QMenu, QInputDialog
from core.playback_flow import smooth_existing
from core.smart_transition import mute_interval
from engine.export_video import probe_audio_duration
from main_utils import format_time

class EditController:
    def update_zoom(self,*args):
        if hasattr(self,'timeline_scroll'):
            self.timeline.set_zoom(self.zoom.value(),max(300,self.timeline_scroll.viewport().width()-2))
    def _refresh_edit(self):
        self.timeline.update()
        self.timeline_info.setText(f'{len(self.model.clips)} klip  •  {format_time(self.model.timeline_total)}  •  Kaynak korunur')
        self.choose_clip(self.model.selected)
        if hasattr(self,'kill_review'):self.kill_review.refresh()
    def select_target(self,target,index,source=0):
        self.selection_target=target;self.audio_source=source;self.timeline.target=target;self.timeline.audio_source=source
        self.choose_clip(index)
        if hasattr(self,'effect_tabs'):
            for i in range(3):self.effect_tabs.setTabEnabled(i,target not in ('audio','music') and (target!='transition' or i==2))
            if target=='transition':self.effect_tabs.setCurrentIndex(2);self.effect_panel.show()
            elif target=='video':self.effect_tabs.setCurrentIndex(0)
        self.timeline.update()
    def preview_look(self,*args):
        if not hasattr(self,'motion') or self._selecting or self.selection_target!='video':return
        self.video.set_look(self.effect.currentData() or 'none',self.motion.currentData() or 'none',.5)
    def clear_look(self):
        if self.selection_target!='video':return
        if self.model.modify(self.model.selected,effect='none',color_effect='none',motion='none'):self._changed('Efektler kaldırıldı')
        self.video.set_look('none')
    def repair_flow(self):
        if not self.model.clips or self._active_render() or self._auto_state or self._auto_ready or (self._silence_scan and self._silence_scan.isRunning()):return
        data=self._director_data
        if self.model._change(smooth_existing(self.model.clips, signals=data[1] if data else None, events=[t for t,_,_ in data[0]] if data else (), settings=self.auto_settings),self.model.selected):
            self._changed('Akış düzeltildi · Normal hız, güvenli kesimler')
            self.prepare_auto_preview()
        else:
            self._set_status('Montaj zaten akıcı ayarlarda');self.render_proxy(background=True)
    def clear_transition(self):
        if self.selection_target in ('audio','music'):return
        self.set_transition(self.model.selected,'cut')
    def preview_transition(self):
        i=self.model.selected
        if self.selection_target in ('audio','music') or not 0<=i<len(self.model.clips)-1:return
        c=self.model.clips[i];self.restore_source();self._live=True;self._live_seek(i,max(c.start,c.end-round((max(500,c.transition_ms+200))*c.speed)));self.player.play();self._set_status('Canlı kesim · Geçişin tam görünümü efektli önizlemede')
    def choose_clip(self,index):
        self.model.selected=index
        if not 0<=index<len(self.model.clips):
            self.clip_label.setText('Seçili klip yok')
            for b in (self.trim_apply,):b.setEnabled(False)
            self.timeline.update();return
        self.trim_apply.setEnabled(True)
        clip=self.model.clips[index]
        self._selecting=True
        self.clip_label.setText(f'{self.selection_target.upper()} · KLİP {index+1:02d} / {len(self.model.clips)} · {format_time(clip.timeline_duration)}')
        self.trim_start.setValue(clip.start/1000)
        self.trim_end.setValue(clip.end/1000)
        for widget,value in ((self.clip_speed,clip.speed),(self.effect,clip.effect if clip.effect!='none' else clip.color_effect),
                             (self.motion,clip.motion),(self.transition,clip.transition)):
            i=widget.findData(value)
            if i>=0:widget.setCurrentIndex(i)
        self.transition_duration.setValue(clip.transition_ms/1000)
        self._selecting=False
        self.timeline.update()
    def _refresh_events(self):
        self.events_label.setText(f'İşaret sayısı: {len(set(self.manual_events)|{t for t,_,_ in self._marked_kills})}')
        self.timeline.markers=sorted(set(self.manual_events)|{t for t,_,_ in self._marked_kills}|({t for t,_,_ in self._director_data[0]} if self._director_data else set()))
        self.timeline.update()
    def _changed(self,message):
        if self._marker_stage():self.cancel_marker_scan("Kurgu elle değişti · Kill işaretleme iptal edildi")
        if not self._marker_stage() and self.timeline.scan_view:self.leave_marker_view()
        self.pause();self._live=False;self._live_pending=None
        if self._preview_job and self._preview_job.isRunning():self._preview_job.stopped=True
        self._proxy_key=None
        self.timeline.playhead=min(self.timeline.playhead,self.model.timeline_total)
        self.clear_review()
        if self._preview_mode:self.restore_source()
        self.program_stack.setCurrentIndex(0)
        self.dirty=True
        self._refresh_edit()
        self._set_status(message+' · Geri Al kullanılabilir')
    def apply_trim(self):
        if self.selection_target!="video":return
        try:
            if self.model.trim(self.model.selected,round(self.trim_start.value()*1000),round(self.trim_end.value()*1000)):
                self._changed('Klip kırpıldı')
        except ValueError as exc:QMessageBox.warning(self,'Kırpma reddedildi',str(exc))
    def apply_speed(self):
        if self.selection_target!="video":return
        try:
            if self.model.modify(self.model.selected,speed=self.clip_speed.currentData()):self._changed('Klip hızı değiştirildi')
        except ValueError as exc:QMessageBox.warning(self,'Hız hatası',str(exc))
    def apply_look(self):
        if self.selection_target!="video":return
        try:
            if self.model.modify(self.model.selected,effect=self.effect.currentData(),color_effect='none',motion=self.motion.currentData()):
                self._changed('Efekt ve kamera hareketi uygulandı')
        except ValueError as exc:QMessageBox.warning(self,'Efekt hatası',str(exc))
    def apply_transition(self):
        if self.selection_target in ("audio","music"):return
        index=self.model.selected
        if not 0<=index<len(self.model.clips)-1:
            QMessageBox.information(self,'Geçiş','Son klipten sonra geçiş eklenemez.');return
        if self.transition.currentData()!='cut' and min(self.model.clips[index].timeline_duration,self.model.clips[index+1].timeline_duration)<250:
            self._set_status("Geçiş için klipler çok kısa");return
        try:
            if self.model.modify(index,transition=self.transition.currentData(),
                                 transition_ms=max(150,min(round(self.transition_duration.value()*1000),min(self.model.clips[index].timeline_duration,self.model.clips[index+1].timeline_duration)-100))):
                self._changed('Geçiş kaydedildi')
        except ValueError as exc:QMessageBox.warning(self,'Geçiş hatası',str(exc))
    def razor_split(self,index,source_ms):
        if self._preview_mode:self.restore_source()
        self.select_target("video",index,source_ms)
        if self.model.split(index,source_ms):self._changed('Jilet ile klip bölündü')
        else:self._set_status('Klip sınırına çok yakın: en az 0,1 sn bırak')
    def reorder_clip(self,orig,target):
        if self.model.reorder(orig,target):
            self._changed('Klipler sürüklenerek sıralandı');self.select_target('video',target,self.model.clips[target].start);self.seek_clip(target,self.model.clips[target].start)
    def trim_edge(self,index,start,end):
        if self.model.trim(index,start,end):self._changed("Klip kenarı düzenlendi")
    def split_at_playhead(self):
        if self.selection_target in ("transition","music"):return
        if self.selection_target=="audio":
            i,src=self.model.at_timeline(self.current_timeline_position())
            if i==self.model.selected:self.cut_audio_at(i,src)
            return
        if self._preview_mode:
            index,pos=self.model.at_timeline(self.current_timeline_position())
            self.restore_source()
        else:index=self.model.selected;pos=self.player.position()
        if not 0<=index<len(self.model.clips) or not self.model.clips[index].start<pos<self.model.clips[index].end:
            index=next((i for i,c in enumerate(self.model.clips) if c.start<pos<c.end),-1)
        if index<0 or not self.model.split(index,int(pos)):
            QMessageBox.information(self,'Böl','Klip içindeyken, başlangıç ve bitişten en az 0,1 sn uzakta böl.');return
        self._changed('Oynatıcı konumunda klip bölündü')
    def delete_selected(self):
        if self.selection_target=="music":self.remove_music();return
        if self.selection_target=="transition":self.clear_transition();return
        if self.selection_target=="audio":
            from core.track_selection import delete_audio
            if delete_audio(self.model,self.model.selected,self.audio_source):self._changed("A1 · Seçili ses bölümü kaldırıldı")
            return
        if self.model.delete(self.model.selected):self._changed('Seçili klip silindi')
    def undo_edit(self):
        if self.model.undo():self._changed('Geri alındı')
    def redo_edit(self):
        if self.model.redo():self._changed('Yinelendi')
    def set_transition(self,index,key):
        if not 0<=index<len(self.model.clips)-1:return
        limit=min(self.model.clips[index].timeline_duration,self.model.clips[index+1].timeline_duration)-100
        if key!='cut' and limit<150:self._set_status('Klipler geçiş için çok kısa');return
        if self.model.modify(index,transition=key,transition_ms=max(150,min(600,limit))):self._changed('Geçiş güncellendi')
    def default_transition(self):
        if self.selection_target not in ("audio","music"):self.set_transition(self.model.selected,'fade')
    def default_audio_transition(self):
        if self.selection_target!="audio":return
        if self.model.modify(self.model.selected,audio_fade=True):self._changed('Ses yumuşatma eklendi')
    def transition_menu(self,index,pos):
        from effects import TRANSITIONS
        self.select_target("transition",index);menu=QMenu(self)
        for key,(name,_) in TRANSITIONS.items():
            menu.addAction(name,lambda checked=False,k=key:self.set_transition(index,k))
        menu.exec(pos)
    def cut_audio_at(self,index,src):
        if not 0<=index<len(self.model.clips):return
        from core.track_selection import split_audio
        self.select_target("audio",index,src)
        if split_audio(self.model,index,src):self._changed("A1 · Ses bölündü, görüntü değişmedi")
    def audio_context_menu(self,index,src,pos):
        self.select_target("audio",index,src);c=self.model.clips[index];menu=QMenu(self)
        menu.addAction('Bu noktadan sesi böl',lambda:self.cut_audio_at(index,src))
        menu.addAction('Seçili ses bölümünü kaldır',self.delete_selected)
        menu.addAction('Bu noktadan sonraki sesi kaldır',lambda:self._mute_audio_range(index,src,c.end))
        menu.addAction('Bu noktadan önceki sesi kaldır',lambda:self._mute_audio_range(index,c.start,src))
        menu.addAction('Klibin sesini kaldır',lambda:self._mute_audio_range(index,c.start,c.end))
        menu.addAction('Ses kesimlerini geri getir',lambda:self._restore_clip_audio(index))
        menu.addAction('Ses giriş/çıkışını yumuşat',self.default_audio_transition)
        menu.addAction('Müzik / ses dosyası ekle',self.add_audio);menu.exec(pos)
    def _mute_audio_range(self,index,a,b):
        if self.model.modify(index,muted_ranges=mute_interval(self.model.clips[index],a,b)):self._changed('A1 · Ses aralığı kaldırıldı')
    def _restore_clip_audio(self,index):
        if self.model.modify(index,muted_ranges=[],audio_cuts=[]):self._changed('A1 · Ses geri getirildi')
    def edit_music_clip(self,start,source,length):
        if not self._last_options.music_path:return
        self.pause();self.restore_source();opts=self._last_options;opts.music_offset_ms=start;opts.music_source_ms=source;opts.music_length_ms=length;self.dirty=True;self.timeline.update()
        self._set_status('A2 · Başlangıç '+format_time(start)+' · Süre '+format_time(length))
    def remove_music(self):
        self.pause();self.restore_source()
        self._last_options.music_path='';self._last_options.music_offset_ms=0;self._last_options.music_source_ms=0;self._last_options.music_length_ms=0;self.dirty=True;self._load_music();self._set_status('A2 müzik kaldırıldı')
    def music_menu(self,pos):
        from PySide6.QtWidgets import QInputDialog
        self.select_target('music',self.model.selected);menu=QMenu(self)
        menu.addAction('Müzik ekle / değiştir',self.add_audio)
        if self._last_options.music_path:
            def change_start():
                v,ok=QInputDialog.getDouble(self,'A2','Başlangıç (sn)',self._last_options.music_offset_ms/1000,0,max(0,self.model.timeline_total/1000-.1),3)
                if ok:self.edit_music_clip(round(v*1000),self._last_options.music_source_ms,self._last_options.music_length_ms)
            def change_volume():
                v,ok=QInputDialog.getDouble(self,'A2','Ses düzeyi (%)',self._last_options.music_volume*100,0,100,0)
                if ok:self.pause();self.restore_source();self._last_options.music_volume=v/100;self.music_audio.setVolume(v/100);self.dirty=True;self.timeline.update()
            menu.addAction('Başlangıç konumu',change_start);menu.addAction('Ses düzeyi',change_volume);menu.addAction('Müziği kaldır',self.remove_music)
        menu.exec(pos)
    def add_audio(self):
        if not self.current_path or not self.model.clips:self._set_status('Önce video aç.');return
        path,_=QFileDialog.getOpenFileName(self,'Ses dosyası ekle','','Ses (*.mp3 *.wav *.m4a *.aac *.flac *.ogg)')
        if not path:return
        try:duration=probe_audio_duration(path)
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:QMessageBox.warning(self,'Ses açılamadı',str(exc));return
        self.pause();self._last_options.music_path=path;self._last_options.music_offset_ms=0;self._last_options.music_source_ms=0;self._last_options.music_length_ms=duration
        self.dirty=True;self._load_music();self.select_target('music',self.model.selected);self.timeline_scroll.ensureVisible(65,225,0,10)
        self._set_status('A2 · '+Path(path).name+' · Sürükle veya kenarından kırp')
    def timeline_context_menu(self,index,source_ms,global_pos):
        menu=QMenu(self)
        view=menu.addAction('Klibi Seç')
        split=menu.addAction('✂ Bu Konumda Böl')
        delete=menu.addAction('Seçili Klibi Sil')
        trans=menu.addAction('Geçiş efekti ekle / değiştir') if index<len(self.model.clips)-1 else None
        chosen=menu.exec(global_pos)
        self.select_target("video",index,source_ms)
        if trans is not None and chosen==trans:self.transition_menu(index,global_pos);return
        if chosen==split:
            if self.model.split(index,source_ms):self._changed('Sağ tık ile klip bölündü')
        elif chosen==delete:self.delete_selected()
        elif chosen==view:self.trim_start.setFocus()
