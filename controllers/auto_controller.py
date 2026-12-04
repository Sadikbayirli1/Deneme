"""AutoController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
import time
from core.live_work import task_frames, WorkFrame
from PySide6.QtWidgets import QMessageBox
from core.edit_model import Segment
from core.auto_team import DirectorSession, TASKS, AGENTS, duration as planned_duration
from core.playback_flow import smooth_existing
from core.smart_transition import suggest_transitions
from core.safety_tools import atomic_json_with_backup
from engine.export_options import ExportOptions
from workers.media_scan import SilenceScan
from workers.kill_scan import KillScan
from core.kill_scan import tesseract_path
from controllers.paths import session_file

class AutoController:
    def start_auto(self):
        self.start_marker_scan(cut_after=True)
    def start_markers_only(self):
        self.start_marker_scan(cut_after=False)
    def start_full_auto(self):
        if not self.current_path:self._set_status("Önce video aç");return
        self._start_auto_mode(True)
    def start_auto_all(self):
        if self._auto_state or self._auto_ready or self._active_render() or (self._silence_scan and self._silence_scan.isRunning()):return
        self._append_from=0;self.start_full_auto()
    def configure_auto(self):
        from ui.auto_settings import configure
        if configure(self):
            try:atomic_json_with_backup(session_file().with_name('director_settings.json'),self.auto_settings)
            except OSError:pass
            self._set_status('OTO ayarları güncellendi · Otomatik Montaj ile başlat')
    def start_silence_auto(self):
        if not self.current_path:self._set_status("Önce video aç");return
        from ui.auto_settings import configure
        if configure(self):self._start_auto_mode(False)
    def _start_auto_mode(self,kill):
        if not self.current_path or self._auto_ready or self._auto_state:return
        if self._silence_scan and self._silence_scan.isRunning():return
        if self._active_render():
            QMessageBox.information(self,'İşlem sürüyor','Önce dışa aktarmayı bitir.');return
        self.leave_marker_view()
        if kill:
            region=self.load_kill_region() if tesseract_path() else None
            if not region and tesseract_path():
                answer=QMessageBox.question(self,'Kill sayacı','Kayıtlı sayaç alanı yok. Şimdi seçmek ister misin? Hayır: doğrulanmamış görüntüler korunur.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.Yes)
                if answer==QMessageBox.StandardButton.Yes:
                    self.choose_kill_region();region=self.load_kill_region()
            death_template=self.load_death_template()
            if not death_template:
                QMessageBox.warning(self,'Ölüm filtresi','Ölüm şablonu kalibre edilmedi, ölüm sahneleri kalabilir.')
            if not region:self._set_status('Sayaç kullanılamıyor · Doğrulanmamış görüntüler korunur.')
        elif not self.current_meta['has_audio']:
            QMessageBox.information(self,'Sessizlik OTO','Video ses içermiyor.');return
        self._context=None;self._scan_audit=[];self._auto_beats=[];self._auto_events=[];self._auto_music_path="";self._auto_music_offset=self._last_options.music_offset_ms
        self._auto_snapshot=self.model.snapshot();self._auto_source=self.current_path;self._auto_kill=kill;self._auto_cancelled=False
        self._auto_options_snapshot=asdict(self._last_options);self._task_runner=None;self._team_paused=False;self._team_checkpoint_error=False
        try:
            stat=Path(self.current_path).stat();self._auto_source_signature=(stat.st_size,stat.st_mtime_ns)
        except OSError:self._set_status('Kaynak video okunamadı');return
        self.timeline.agent_pointers=[]
        self.timeline.work_frame=None;self.video.set_work(None)
        if kill:self.show_team_panel();self.agent_panel.status.setText("Sayaç, ses ve görüntü taranıyor · Kurgu henüz değişmedi");self.agent_panel.refresh()
        self.pause();self._live=False;self.restore_source();self.clear_review();self._cancel_media_scan()
        self._silence_scan=KillScan(self.current_path,self.current_meta,region,self,music_path=self._last_options.music_path,settings=dict(deepcopy(self.auto_settings),source_boundaries=list(self._source_boundaries)),death_template=death_template) if kill else SilenceScan(self.current_path,self.model.total,self,threshold=self.auto_settings["threshold"],min_seconds=self.auto_settings["silence"])
        self._silence_scan.found.connect(self._kill_found if kill else self._auto_found)
        if kill:
            self._silence_scan.progress.connect(self._scan_progress)
            self._silence_scan.beats_ready.connect(self._receive_beats)
            self._silence_scan.music_ready.connect(self._receive_auto_music)
            self._silence_scan.context_ready.connect(self._receive_context)
            self._silence_scan.audit_ready.connect(self._receive_audit)
        self._silence_scan.failed.connect(lambda msg:(self._set_status('OTO başarısız · Montaj değişmedi'),QMessageBox.warning(self,'OTO taraması',msg)))
        self._silence_scan.finished.connect(self._auto_finished)
        self.auto_button.setEnabled(False);self.top_auto.setEnabled(False);self.auto_stop_button.show();self.top_stop.show()
        self._set_status('Kill sayacı taranıyor' if kill else 'Ses kaydı taranıyor',True)
        self.scan_label.setText("OTO · Taranıyor");self.scan_label.show();self.scan_progress.setRange(0,0);self.scan_progress.show()
        self._silence_scan.start()
    def _receive_auto_music(self,path):self._auto_music_path=path
    def _receive_beats(self,beats):self._auto_beats=beats
    def _receive_context(self,signals):self._context=signals
    def _receive_audit(self,lines):self._scan_audit=list(lines)
    def _scan_progress(self,msg):
        import re
        if self._auto_cancelled:return
        m=re.search(r'%(\d+)',msg)
        if m:
            self.scan_progress.setRange(0,100);self.scan_progress.setValue(int(m.group(1)))
        self.scan_label.setText('Analiz');self._set_status(msg,True)
        if self._auto_kill:
            self.agent_panel.status.setText(msg+" · Kaynak korunuyor");self.video.set_work(('Analiz',msg,'#42d8c2',None))
    def apply_auto(self):
        st=self._auto_ready
        if not st:return
        if self._active_render():
            self._set_status('Önce MP4 veya önizleme işlemini bitir');return
        if self.current_path!=self._auto_source or self.model.to_dict()['clips']!=self._auto_snapshot['clips'] or (st.get('team') and not self._team_source_valid()):
            self._auto_cleanup('Montaj değişti · Yeniden tarama gerekli');return
        self._auto_ready=None
        self.auto_apply.hide();self.pause();self.restore_source();self.clear_review()
        self._auto_cleanup('OTO uygulanıyor')
        if st.get('director'):
            self._director_data=st['director'];self.timeline.markers=sorted({t for t,_,_ in self._director_data[0]});self._director_report=st['report'];self._last_options.profile='vertical' if self._format=='vertical' else '1080p60'
            if st.get('team'):
                self._last_options=deepcopy(st['options']).validate()
                if self._format=='horizontal' and self.current_meta['width']>1920 and abs(self.current_meta['width']/self.current_meta['height']-16/9)<.02:self._last_options.profile='source'
                self._load_music()
                self.agent_panel.status.setText('Montaj uygulandı · Görev raporu kaydedildi' if not self._team_checkpoint_error else 'Montaj uygulandı · Görev kaydı yazılamadı');self.agent_panel.refresh()
            else:
                self._last_options.normalize_audio=True;self._last_options.sfx=self.auto_settings.get('sfx',True)
                if st.get('music') and not self._last_options.music_path:
                    self._last_options.music_path=st['music'];self._last_options.music_offset_ms=0;self._last_options.music_source_ms=0;self._last_options.music_length_ms=0;self._load_music()
                self._last_options.duck_music=bool(self._last_options.music_path)
            self._update_format_ui();self.dirty=True
        changed=self.model._change(st['kept'],0)
        if self._format=='horizontal' and st.get('team'):self._append_from=0
        if changed or st.get('team'):
            self._changed('OTO · Onaylanan montaj uygulandı')
            self.show_review(st['kept'],st['removed'])
            self.select_target("video",0);self.prepare_auto_preview()
        self._store_draft()
        if st.get('director'):
            self.kill_review.refresh();self.effect_panel.show();self.effect_tabs.setCurrentWidget(self.kill_review)
        if st.get('team'):
            self._team_checkpoint(applied=True);self.agent_panel.status.setText('Montaj uygulandı · Görev raporu kaydedildi' if not self._team_checkpoint_error else 'Montaj uygulandı · Görev kaydı yazılamadı')
    def show_team_panel(self):
        if self._marker_stage():return
        self.effect_panel.show()
        self.effect_tabs.setCurrentWidget(self.agent_panel)
        self.agent_panel.refresh()
    def toggle_team_panel(self):
        if not self.effect_panel.isHidden() and self.effect_tabs.currentWidget() is self.agent_panel:
            self.effect_tabs.setCurrentWidget(self.kill_review)
        else:self.show_team_panel()
    def change_team_tasks(self,disabled):
        self.auto_settings['disabled_tasks']=sorted(disabled)
        try:atomic_json_with_backup(session_file().with_name('director_settings.json'),self.auto_settings)
        except OSError:self._set_status('Görev tercihleri diske kaydedilemedi')
        if self._task_runner and ((self._auto_state or {}).get('team') or (self._auto_ready or {}).get('team')):
            was_paused=self._team_paused;self._task_runner.set_disabled(disabled);self.restart_team(reset=False)
            if was_paused:self.toggle_team_pause()
        else:self.agent_panel.refresh()
    def restart_team(self,reset=True):
        if self._marker_stage():return
        runner=self._task_runner
        if not runner or not (self._auto_state or self._auto_ready):return
        if not self._team_source_valid():self._auto_cleanup('Kaynak veya kurgu değişti · Tekrar tarama gerekli');return
        self.pause();self.clear_review();self._live=False;self.restore_source();self.video.set_look('none')
        self._auto_timer.stop();self._auto_ready=None;self.auto_apply.hide()
        if reset:runner.reset()
        self._auto_state={'team':True,'director':(runner.events,runner.signals,runner.settings),'kept':runner.clips,'removed':[],'steps':[],'report':[],'i':0,'phase':0,'stride':1,'cut_animation':False}
        self._team_paused=False;self.timeline.auto_marks=[];self.timeline.planned=[];self.timeline.agent_pointers=[];self.timeline.virtual_x=None;self.timeline.work_frame=WorkFrame('cut','Canlı kurgu','Analiz tamamlandı; gerçek görevler başlıyor',deepcopy(runner.clips));self.video.set_work(None);self.timeline.update()
        self.scan_label.show();self.scan_progress.show();self.scan_progress.setRange(0,len(TASKS));self.scan_progress.setValue(0)
        self.timeline.stop_work_motion();self.agent_panel.inspect.setEnabled(False);self.agent_panel.history.clear();self.show_team_panel();self._auto_timer.start(35)
    def _team_source_valid(self):
        try:
            stat=Path(self.current_path).stat()
            return self.current_path==self._auto_source and (stat.st_size,stat.st_mtime_ns)==self._auto_source_signature and self.model.to_dict()['clips']==self._auto_snapshot['clips'] and asdict(self._last_options)==self._auto_options_snapshot
        except (OSError,TypeError):return False
    def toggle_team_pause(self):
        if not self._auto_state or not self._auto_state.get('team'):return
        self._team_paused=not self._team_paused
        if self._team_paused:self._auto_timer.stop();self.timeline.stop_work_motion();self.agent_panel.status.setText('Duraklatıldı · Görevleri değiştirebilir veya taslağı inceleyebilirsin')
        else:
            self.pause();self.clear_review();self._live=False;self.video.set_look('none');self.video.set_portrait(self._format=='vertical');self.preview_label.setText('KAYNAK');self._auto_timer.start(35)
        self.agent_panel.refresh()
    def _team_checkpoint(self,applied=False):
        r=self._task_runner
        if not r:return
        try:
            stat=Path(self.current_path).stat()
            atomic_json_with_backup(session_file().with_name('oto_gorevleri_short.json' if r.vertical else 'oto_gorevleri.json'),{'source':self.current_path,'source_size':stat.st_size,'source_mtime':stat.st_mtime_ns,'format':'vertical' if r.vertical else 'horizontal','applied':applied,'finished':r.finished,'settings':r.settings,'tasks':r.log,'report':r.report()+self._scan_audit,'clips':[asdict(c) for c in r.clips],'removed':r.removed,'options':asdict(r.options)})
        except (OSError,ValueError,TypeError):self._team_checkpoint_error=True
    def preview_team(self):
        st=self._auto_ready or self._auto_state
        if not st or not st.get('team') or not st['kept']:return
        if self._auto_state and not self._team_paused:self.toggle_team_pause()
        self.pause();self.restore_source();self._live=False;self.clear_review();self.video.set_look('none')
        self.video.set_work(None);self.show_review(st['kept'],st['removed']);self._pending_review=True
        self.play_review(0,True);self.agent_panel.status.setText('Taslak kaynak aralıkları oynatılıyor · Tam efektler MP4 / efektli önizlemede')
    def inspect_work_range(self):
        f=self.timeline.work_frame
        if not f or not f.span:return
        if self._auto_state and not self._team_paused:self.toggle_team_pause()
        self.video.set_work(None);self.play_source_range(*f.span)
        self.agent_panel.status.setText('İşlem aralığı kaynakta oynatılıyor · Devam ile OTO kaldığı adımdan sürer')

    def _kill_found(self,events):
        if self._auto_cancelled or not self._team_source_valid():return
        from core.auto_director import Signals
        self._auto_events=events
        signals=self._context or Signals();signals.beats=[t-self._last_options.music_source_ms+self._last_options.music_offset_ms for t in self._auto_beats if t>=self._last_options.music_source_ms]
        settings=deepcopy(self.auto_settings)
        settings['source_boundaries']=list(self._source_boundaries)
        settings['death_calibrated']=bool(self.load_death_template())
        scope=self._append_from if self._format=='horizontal' else 0
        if scope and any(c.start<scope<c.end for c in self.model.clips):
            self._set_status('Önceki ve yeni kaynak sınırı elle birleştirilmiş · Tüm kaynakları yeniden montajla seçeneğini kullan');return
        self._task_runner=DirectorSession(self.model.total,events,signals,settings,self.model.clips,self._last_options,self._format=='vertical',self._auto_music_path,scope_start=scope)
        self.timeline.markers=sorted({t for t,_,_ in events});self.timeline.update()
        self._auto_state={'team':True,'kept':deepcopy(self.model.clips),'removed':[]}
        self.restart_team()
    def _team_step(self,st):
        r=self._task_runner
        if not r or self._team_paused:return
        if not self._team_source_valid():self._auto_cleanup('Kurgu veya ses seçenekleri değişti · OTO iptal edildi');return
        # Replay the actual changes of this task, not a fabricated cut plan.
        frames=st.get('work_frames')
        if frames is not None:
            pending=st.get('frame_wait')
            if pending is not None:
                target,deadline=pending
                if self.agent_panel.follow.isChecked() and not self.video.work_frame_matches(target) and time.monotonic()<deadline:return
                st.pop('frame_wait',None)
            try:frame=next(frames)
            except StopIteration:
                st.pop('work_frames',None)
            else:
                self._show_work_frame(st,frame);return
        if r.finished:
            try:r.validate_final()
            except ValueError as exc:self._auto_cleanup('OTO doğrulanamadı: '+str(exc));return
            if r.rejected:
                self._scan_audit=r.report()+self._scan_audit;self._auto_cleanup('Güvenilir olay yok · Mevcut kurgu korundu');self.show_kill_review();return
            self._auto_timer.stop();self._auto_state=None;self._auto_ready=st;st['kept']=deepcopy(r.clips);st['removed']=list(r.removed);st['options']=deepcopy(r.options);st['director']=(r.events,r.signals,r.settings);st['report']=r.report()+self._scan_audit
            self.timeline.stop_work_motion();self.agent_panel.inspect.setEnabled(False);self.timeline.work_frame=WorkFrame('platform','Taslak hazır','Montajı Uygula ile onayla',deepcopy(r.clips));self.video.set_work(None);self.timeline.update()
            self.scan_progress.setRange(0,100);self.scan_progress.setValue(100);self.scan_label.setText(f'Hazır · {len(r.clips)} klip');self.auto_apply.show();self.agent_panel.refresh();self._team_checkpoint()
            msg=('İzinli aday seçimi · ' if r.fallback else 'Kill doğrulanmadı · Kaynak koruması · ' if not r.times else '')+f'{len(TASKS)} görev değerlendirildi · {len(r.clips)} klip · {planned_duration(r.clips)/1000:.1f} sn · Uygula veya Taslak'
            if self._team_checkpoint_error:msg+=' · Görev kaydı yazılamadı'
            self.agent_panel.status.setText(msg);self._set_status(msg);self.kill_review.refresh();self.effect_panel.show();self.effect_tabs.setCurrentWidget(self.kill_review);return
        old_clips=deepcopy(r.clips)
        try:record=r.step()
        except (ValueError,TypeError,RuntimeError) as exc:self._auto_cleanup('OTO görevi başarısız: '+str(exc));return
        st['kept']=deepcopy(r.clips);st['removed']=list(r.removed);st['report']=r.report()+self._scan_audit
        self.timeline.agent_pointers=[(key,name,color,r.stage_status(key),key==record['agent']) for key,name,color in AGENTS]
        st['work_frames']=iter(task_frames(old_clips,r.clips,record,r.range_decisions,r.signals,r.settings))
        self.scan_progress.setRange(0,len(TASKS));self.scan_progress.setValue(r.index);self.scan_label.setText(f'Görev {r.index}/{len(TASKS)}')
        self.agent_panel.refresh()
        if r.index==len(TASKS) or TASKS[r.index][0]!=record['agent']:self._team_checkpoint()
        self._auto_timer.setInterval(35)

    def _show_work_frame(self,st,frame):
        self.timeline.set_work_frame(frame);self.agent_panel.inspect.setEnabled(bool(frame.span))
        self.agent_panel.status.setText(frame.title+' · '+frame.detail)
        self.agent_panel.history.addItem(frame.title+' · '+frame.detail)
        if self.agent_panel.history.count()>500:self.agent_panel.history.takeItem(0)
        self.agent_panel.history.scrollToBottom()
        self._set_status(frame.title+' · '+frame.detail,True)
        delay=self.agent_panel.work_speed.currentData() or 220
        self._auto_timer.setInterval(delay if frame.phase!='check' else min(delay,100))
        color=next((c for key,_,c in AGENTS if key==frame.agent),'#58a6ff')
        target=frame.target
        if target is not None:
            target=max(0,min(self.model.total-1,target))
            x=self.timeline.work_source_x(target)
            self.timeline_scroll.ensureVisible(int(x),75,60,0)
        follow=self.agent_panel.follow.isChecked()
        self.video.set_work((frame.title,frame.detail,color,target if follow else None))
        if target is not None and follow:
            self.pause();self._live=False
            c=next((c for c in frame.clips if c.start<=target<c.end),None)
            self.video.set_look((c.effect if c.effect!='none' else c.color_effect) if c and frame.agent in ('color','fx') else 'none',c.motion if c and frame.agent=='fx' else 'none',.5)
            if not self.video.work_frame_matches(target):
                self.player.setPosition(target)
                st['frame_wait']=(target,time.monotonic()+.65)
    def _update_format_ui(self):
        if not hasattr(self,'horizontal_tab'):return
        self.horizontal_tab.setChecked(self._format=='horizontal');self.vertical_tab.setChecked(self._format=='vertical')
        self.video.set_portrait(self._format=='vertical')
        self.program_video.set_portrait(self._format=='vertical') if hasattr(self,'program_video') else None
        self.shorts_button.setEnabled(self._director_data is not None and bool(self.current_path))
    def _store_draft(self):
        if self.current_path:self._drafts[self._format]={'edit':self.model.to_dict(),'options':asdict(self._last_options),'report':list(self._director_report)}
    def switch_format(self,fmt):
        if fmt==self._format:return
        if not self.current_path or self._auto_state or self._auto_ready or self._active_render() or (self._silence_scan and self._silence_scan.isRunning()):
            self._update_format_ui();self._set_status('Önce mevcut işlemi bitir ve video aç');return
        if fmt not in self._drafts:
            self._update_format_ui()
            if fmt=='vertical':self.generate_shorts()
            else:self._set_status('Yatay montaj henüz oluşturulmadı')
            return
        self.pause();self.restore_source();self.clear_review();self._store_draft()
        draft=self._drafts[fmt];self._format=fmt;self._director_report=list(draft.get('report',[]));self.model.restore(draft['edit'],self.model.total);self._last_options=ExportOptions(**draft['options']).validate()
        self.timeline.playhead=0;self._load_music();self._update_format_ui();self._refresh_edit();self.dirty=True
        if self.model.clips:self._live=True;self._live_seek(0,self.model.clips[0].start)
        self._set_status('Shorts · 9:16' if fmt=='vertical' else 'YouTube · 16:9')
    def generate_shorts(self):
        if not self._director_data or not self.current_path:self._set_status('Önce otomatik montajı tamamla ve uygula');self._update_format_ui();return
        if self._auto_state or self._auto_ready or self._active_render() or (self._silence_scan and self._silence_scan.isRunning()):self._set_status('Önce mevcut işlemi bitir');self._update_format_ui();return
        if 'vertical' in self._drafts or self._format=='vertical':
            if QMessageBox.question(self,'Shorts','Mevcut dikey montajı yeniden üretmek istiyor musun?')!=QMessageBox.StandardButton.Yes:self._update_format_ui();return
        events,signals,settings=self._director_data
        opts=deepcopy(self._last_options);opts.profile='vertical';opts.intro_title='';opts.outro_title='';opts.subtitles_path='';opts.music_offset_ms=0
        # Always make a separate candidate sequence from the source, never resize the horizontal edit.
        cfg=deepcopy(settings);cfg['disabled_tasks']=sorted(set(cfg.get('disabled_tasks',[]))-{'select','profile'})
        try:result=DirectorSession(self.model.total,events,signals,cfg,[Segment(0,self.model.total)],opts,True).run()
        except (ValueError,TypeError,RuntimeError) as exc:self._set_status('Shorts oluşturulamadı: '+str(exc));self._update_format_ui();return
        if result.rejected:self._set_status('Shorts için güvenilir olay yok · Kaynak korunuyor');self._update_format_ui();return
        self._store_draft();opts=result.options;opts.profile='vertical';opts.music_length_ms=min(opts.music_length_ms,planned_duration(result.clips)) if opts.music_length_ms else 0
        self._drafts['vertical']={'edit':{'clips':[asdict(c) for c in result.clips],'selected':0},'options':asdict(opts),'report':result.report()+self._scan_audit}
        if self._format=='vertical':
            self.pause();self.restore_source();self.model.restore(self._drafts['vertical']['edit'],self.model.total);self._last_options=opts;self._load_music();self._refresh_edit();self.dirty=True
        else:self.switch_format('vertical')
        self._director_report=result.report()+self._scan_audit;self.kill_review.refresh();self._task_runner=result;self._team_checkpoint(applied=True);self.agent_panel.refresh();self.agent_panel.status.setText(f'Shorts hazır · {len(TASKS)} görev · {planned_duration(result.clips)/1000:.1f} sn · 9:16');self._set_status('Shorts hazır · 9:16');self.prepare_auto_preview()
    def cancel_auto(self):
        if self._marker_stage():self.cancel_marker_scan();return
        self._auto_cancelled=True
        self.agent_panel.status.setText('OTO iptal edildi · Kaynak kurgu korunuyor')
        if self._auto_ready or self._auto_state:
            self._auto_cleanup('OTO iptal edildi · Montaj değişmedi')
        if self._silence_scan and self._silence_scan.isRunning():
            self._silence_scan.cancel()
    def _auto_finished(self):
        if not self._auto_state and not self._auto_ready:
            self.video.set_work(None);self.agent_panel.refresh()
            self.scan_progress.hide();self.scan_label.hide()
            self.auto_button.setEnabled(True);self.top_auto.setEnabled(True);self.auto_stop_button.hide();self.top_stop.hide()
            self._pulse.stop()
    def _auto_cleanup(self,message):
        self._auto_timer.stop();self._auto_state=None;self._auto_ready=None;self._team_paused=False;self._pending_review=False
        self.pause();self.clear_review();self.timeline.agent_pointers=[];self.agent_panel.refresh()
        self.auto_apply.hide();self.scan_progress.hide();self.scan_label.hide()
        self.timeline.stop_work_motion();self.timeline.work_frame=None;self.video.set_work(None);self.video.set_look('none');self.agent_panel.inspect.setEnabled(False);self.timeline.auto_marks=[];self.timeline.planned=[];self.timeline.virtual_x=None;self._refresh_events();self.timeline.update()
        self.auto_button.setEnabled(True);self.top_auto.setEnabled(True);self.auto_stop_button.hide();self.top_stop.hide()
        self._set_status(message)
    def _auto_found(self,spans):
        if self._auto_cancelled:return
        from core.auto_cut import plan
        if self.current_path!=self._auto_source or self.model.to_dict()['clips']!=self._auto_snapshot['clips']:return
        kept,removed,steps=plan(self.model.clips,spans,self.model.total)
        if not removed:
            self._set_status('Güvenle kaldırılabilecek sessizlik yok');return
        kept=suggest_transitions(kept,self.timeline.waveform,self.model.total,self.auto_settings["style"],settings=self.auto_settings)
        if self.auto_settings.get('flow',True):kept=smooth_existing(kept)
        self._auto_state={'kept':kept,'removed':removed,'steps':steps,'i':0,'phase':0,'stride':max(1,(len(steps)+11)//12)}
        self._auto_timer.start(100)
        self._set_status('OTO · Sessiz bölümler işaretleniyor',True)
    def _auto_step(self):
        st=self._auto_state
        if not st:return
        if st.get('marker_scan'):self._marker_step();return
        if st.get('team'):self._team_step(st);return
        if self.current_path!=self._auto_source or self.model.to_dict()['clips']!=self._auto_snapshot['clips']:
            self._auto_cleanup('Montaj değiştiği için OTO durduruldu');return
        if st['i']>=len(st['steps']):
            self._auto_timer.stop();self._auto_state=None;self._auto_ready=st
            self.timeline.virtual_x=None;self.timeline.planned=st['kept'];self.timeline.update()
            self.scan_progress.setRange(0,100);self.scan_progress.setValue(100)
            self.scan_label.setText(f"Hazır · {len(st['kept'])} klip / {len(st.get('director',([],))[0])} sayaç artışı")
            self.auto_apply.show();self._set_status('Montaj hazır · Uygula düğmesine basana kadar kaynak zaman çizelgesi korunur')
            return
        a,b=st['steps'][st['i']]
        t=a if st['phase']==0 else b
        for i,c in enumerate(self.model.clips):
            if c.start<=t<=c.end:
                x=self.timeline._x(self.model.to_timeline(i,t));self.timeline.virtual_x=x
                self.timeline_scroll.ensureVisible(int(x),75,80,20);break
        if st['phase']==0:
            self.timeline.auto_marks.extend(st['steps'][st['i']:st['i']+st['stride']]);self._set_status(f"OTO · {st['i']+1}/{len(st['steps'])} · Kesim başlangıcı",True)
        else:self._set_status(f"OTO · {st['i']+1}/{len(st['steps'])} · Kesim sonu / kaldırılacak",True);st['i']+=st['stride']
        self.scan_label.setText(f"Kesim {min(st['i']+1,len(st['steps']))}/{len(st['steps'])}");self.scan_progress.setRange(0,len(st['steps']));self.scan_progress.setValue(st['i']);st['phase']=1-st['phase'];self.timeline.update()
