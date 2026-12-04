"""PlaybackController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
import time
import subprocess
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QMediaPlayer
from core.playback_flow import can_continue
from engine.export_video import probe_audio_duration
from main_utils import format_time

class PlaybackController:
    def seek_clip(self,index,source_ms):
        self._play_when_ready=False;self._source_review=None
        if self._preview_mode and self._proxy_map:
            self.player.pause();self.player.setPosition(self._proxy_map.to_render(self.model.to_timeline(index,source_ms)));return
        self._live=True;self._live_index=index;self._live_pending=source_ms
        self._review_end=None;self._review_sequence=False
        if self._preview_mode:self.restore_source()
        self.player.pause();self._live_seek(index,source_ms)
    def current_timeline_position(self):
        if self._preview_mode:return self._proxy_map.to_edit(self.player.position()) if self._proxy_map else self.player.position()
        if self._live:return self.timeline.playhead
        index=self.model.selected
        if index < 0:return 0
        c=self.model.clips[index]
        position=self.model.to_timeline(index,max(c.start,min(c.end,self.player.position())))
        return max(0,min(self.model.timeline_total,position))
    def _on_position(self,pos):
        if self._source_review is not None:
            a,b=self._source_review
            if self._review_pending:
                if abs(pos-a)<=180 or a<=pos<min(b,a+500):self._review_pending=False
                elif time.monotonic()>self._review_deadline:
                    self.player.pause();self._review_pending=False;self._set_status('Kaynak bölümü konumlanamadı · Tekrar izle');return
                else:return
            if pos>=b and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause()
            self.time_label.setText(f'{format_time(pos)} / {format_time(self.model.total)}')
            if not self.seek.isSliderDown():self.seek.setRange(0,self.model.total);self.seek.setValue(pos)
            return
        if self._live and self.model.clips:
            i=min(self._live_index,len(self.model.clips)-1);c=self.model.clips[i]
            if self._live_pending is not None:
                if not c.start-100<=pos<=c.end or abs(pos-self._live_pending)>180:
                    if time.monotonic()<self._live_deadline:return
                    if not c.start-100<=pos<c.end:
                        self.player.pause();self._live_pending=None;self._set_status('Kaynak konumlanamadı · Akıcı önizlemeyi kullan');return
                self._live_pending=None
            if pos>=c.end and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
                if i+1>=len(self.model.clips):
                    self.player.pause();self.timeline.playhead=self.model.timeline_total;self.timeline.update();return
                # Do not seek on a continuous source, or overlay a frozen outgoing frame.
                while i+1<len(self.model.clips) and pos>=c.end:
                    following=self.model.clips[i+1]
                    if c.end==following.start and pos>=following.end:
                        i+=1;c=following;continue
                    if can_continue(c,following,pos):
                        i+=1;c=following;self._live_index=i
                        rate=c.speed*(self.playback_speed.currentData() or 1.)
                        if abs(self.player.playbackRate()-rate)>.001:self.player.setPlaybackRate(rate)
                        break
                    self._live_seek(i+1,following.start);return
                else:
                    if pos>=c.end:
                        self._live_index=i;self.player.pause();self.timeline.playhead=self.model.timeline_total;self.timeline.update();return
            self.video.set_look(c.effect if c.effect!='none' else c.color_effect,c.motion,(pos-c.start)/max(1,c.duration),(pos-c.start)/c.speed)
            self.audio.setVolume(0 if any(a<=pos<b for a,b in c.muted_ranges) else self.volume.value()/100)
            t=self.model.to_timeline(i,max(c.start,min(c.end,pos)))
            self.timeline.playhead=t;self.timeline.update();self._sync_music(t)
            self.time_label.setText(f'{format_time(t)} / {format_time(self.model.timeline_total)}')
            if not self.seek.isSliderDown():self.seek.setRange(0,self.model.timeline_total);self.seek.setValue(t)
            return
        if self._review_end is not None:
            if self._review_pending:
                a,b,_=self._review_items[self._review_index]
                if a-100<=pos<b:self._review_pending=False
                elif time.monotonic()>getattr(self,'_review_deadline',float('inf')):
                    self._review_pending=False;self._review_end=None;self.player.pause();self._set_status('Önizleme konumlanamadı · Tekrar bölüm seç');return
            elif pos>=self._review_end and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
                nxt=self._review_index+1
                if self._review_sequence and nxt<self._review_kept:self.play_review(nxt,True);return
                self._review_end=None;self.player.pause();return
        end=self.player.duration() if self._preview_mode else (self.model.total or self.player.duration())
        self.time_label.setText(f'{format_time(pos)} / {format_time(end)}')
        if not self.seek.isSliderDown():
            self.seek.setRange(0,end);self.seek.setValue(pos)
        if self._preview_mode:
            self.timeline.playhead=self._proxy_map.to_edit(pos) if self._proxy_map else min(self.model.timeline_total,pos);self.timeline.update()
        else:
            selected=self.model.selected
            if 0<=selected<len(self.model.clips):
                c=self.model.clips[selected]
                self.timeline.playhead=max(0,min(self.model.timeline_total,self.model.to_timeline(selected,
                    max(c.start,min(c.end,pos)))))
                self.timeline.update()
    def _on_playback(self,state):
        self.play_button.setText('Ⅱ Duraklat' if state==QMediaPlayer.PlaybackState.PlayingState else '▶ Oynat')
        if state==QMediaPlayer.PlaybackState.PlayingState:self._sync_music(self.timeline.playhead,True)
        else:self.music_player.pause()
    def seek_slider(self,value):
        if self._marker_stage():return
        if self._source_review is not None:
            a,b=self._source_review;self.player.setPosition(max(a,min(b-1,int(value))));return
        if self._live:
            i,src=self.model.at_timeline(value)
            if i>=0:self._live_seek(i,src)
            return
        self._review_end=None;self._review_sequence=False;self.player.setPosition(int(value))
    def toggle_video_fullscreen(self):
        if self.current_path:
            video=self.program_video if self._preview_mode else self.video
            video.setFullScreen(not video.isFullScreen())
    def _load_music(self):
        if self._preview_mode:self.restore_source()
        opts=self._last_options;self.music_player.stop();self.music_duration=0
        if not opts.music_path:self.music_player.setSource(QUrl());self.timeline.update();return
        try:self.music_duration=probe_audio_duration(opts.music_path)
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
            self.music_player.setSource(QUrl());self._set_status('A2 okunamadı: '+str(exc));self.timeline.update();return
        self.music_player.setSource(QUrl.fromLocalFile(str(Path(opts.music_path).resolve())))
        self.music_audio.setVolume(opts.music_volume);self.timeline.update()
    def _sync_music(self,t,force=False):
        if not hasattr(self,'music_player'):return
        from core.timeline_edit import music_bounds
        opts=self._last_options;a,b=music_bounds(opts,self.music_duration,self.model.timeline_total)
        playing=self._live and self._review_end is None and not self._preview_mode and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState
        if not opts.music_path or not playing or not a<=t<b:
            self.music_player.pause();return
        desired=opts.music_source_ms+t-a
        self.music_audio.setVolume(opts.music_volume);self.music_audio.setMuted(self.audio.isMuted())
        rate=self.playback_speed.currentData() or 1.
        if self.music_player.playbackRate()!=rate:self.music_player.setPlaybackRate(rate)
        if force or abs(self.music_player.position()-desired)>220:self.music_player.setPosition(desired)
        if self.music_player.playbackState()!=QMediaPlayer.PlaybackState.PlayingState:self.music_player.play()
    def play(self):
        if self._marker_stage():return
        if self._source_review is not None:
            a,b=self._source_review
            if not a<=self.player.position()<b:self.play_source_range(a,b)
            else:self.player.play()
            return
        if self._preview_mode and not self._proxy_valid():self.restore_source()
        if not self._preview_mode and self._review_end is None and not self._auto_state and not self._auto_ready and self._proxy_valid():
            self._activate_proxy(self.timeline.playhead,True);return
        if self._preview_mode:
            self.player.play();return
        # A discontinuous timeline cannot play seamlessly by seeking the source.
        # Queue playback until the real rendered sequence is ready; scrubbing remains available.
        if (self.current_path and self.model.clips and self.auto_settings.get('no_stutter',True)
                and self._review_end is None and not self._auto_state and not self._auto_ready
                and any(a.end!=b.start or a.transition!='cut' for a,b in zip(self.model.clips,self.model.clips[1:]))):
            if self._preview_job and self._preview_job.isRunning():
                self._play_when_ready=True;self.play_button.setText('■ Bekliyor');self._set_status('Akıcı montaj hazırlanıyor · Hazır olunca oynatılacak',True);return
            if self._active_render():self._set_status('Önce mevcut işlemi tamamla');return
            self._play_when_ready=True;self.render_proxy(background=True)
            self.play_button.setText('■ Bekliyor');return
        if self.current_path and self.model.clips:
            if not self._live:
                i,src=self.model.at_timeline(min(self.timeline.playhead,max(0,self.model.timeline_total-1)))
                self._live=True;self._live_seek(max(0,i),src)
            elif self.timeline.playhead>=self.model.timeline_total:self._live_seek(0,self.model.clips[0].start)
            self.player.play()
    def pause(self):
        self._play_when_ready=False;self.player.pause()
        if hasattr(self,"play_button"):self.play_button.setText("▶ Oynat")
    def toggle_play(self):
        if not self.current_path:return
        if self._marker_stage():self.toggle_marker_pause();return
        if (self._auto_state or {}).get("team") and self._source_review is None and not self._pending_review:
            self.toggle_team_pause();return
        if getattr(self,"_play_when_ready",False):self.pause();self._set_status("Otomatik oynatma iptal edildi; önizleme hazırlanıyor");return
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.pause()
        else:self.play()
    def jump_seconds(self,seconds):
        if self._live:self.seek_slider(max(0,min(self.model.timeline_total,self.timeline.playhead+seconds*1000)));return
        self.player.setPosition(max(0,min(self.player.duration(),self.player.position()+seconds*1000)))
    def step_frame(self,step):
        fps=self.current_meta['fps'] if self.current_meta else 30
        self.player.pause()
        if self._live:self.seek_slider(max(0,min(self.model.timeline_total,self.timeline.playhead+round(step*1000/fps))))
        else:self.player.setPosition(max(0,min(self.player.duration(),self.player.position()+round(step*1000/fps))))
    def toggle_mute(self):
        self.audio.setMuted(not self.audio.isMuted());self.music_audio.setMuted(self.audio.isMuted())
        self.mute_button.setText('🔇' if self.audio.isMuted() else '🔊')
    def change_playback_speed(self,*args):
        rate=self.playback_speed.currentData() or 1.
        if self._live and self.model.clips:rate*=self.model.clips[self._live_index].speed
        self.player.setPlaybackRate(rate);self.music_player.setPlaybackRate(self.playback_speed.currentData() or 1.)
    def focus_active_monitor(self):
        # Only auto-switch when the active monitor would otherwise be hidden.
        active=self.program_panel if self._preview_mode else self.source_panel
        if active.isHidden():active.show()
        if not self.dual_monitors.isChecked():
            (self.source_panel if self._preview_mode else self.program_panel).hide()
        self.upper_split.show();self.monitor_center.show()
    def _live_seek(self,index,src):
        self.audio.setVolume(0 if any(a<=src<b for a,b in self.model.clips[index].muted_ranges) else self.volume.value()/100)
        c=self.model.clips[index];self.video.set_look(c.effect if c.effect!='none' else c.color_effect,c.motion,(src-c.start)/max(1,c.duration),(src-c.start)/c.speed)
        self._live_index=index;self._live_pending=src;self._live_deadline=time.monotonic()+1.0
        rate=c.speed*(self.playback_speed.currentData() or 1.0)
        if abs(self.player.playbackRate()-rate)>.001:self.player.setPlaybackRate(rate)
        self.timeline.playhead=self.model.to_timeline(index,src);self.timeline.update()
        self.video.cancel_transition()
        self.player.setPosition(src);self._sync_music(self.timeline.playhead,True)
