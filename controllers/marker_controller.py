"""Sequential marker scan, split, remove, and atomic timeline commit."""
from copy import deepcopy
from pathlib import Path
from PySide6.QtWidgets import QMessageBox
from core.marker_stage import MarkerStage
from core.marker_cut import MarkerCutStage
from core.kill_scan import tesseract_path
from workers.kill_scan import KillScan


class MarkerController:
    def start_marker_scan(self, *, cut_after=False):
        if not self.current_path:
            self._set_status('Önce video aç');return
        if self._auto_state or self._auto_ready or self._active_render() or (self._silence_scan and self._silence_scan.isRunning()):
            self._set_status('Önce mevcut işlemi bitir veya iptal et');return
        if not tesseract_path():
            QMessageBox.warning(self,'Kill sayacı','Tesseract bulunamadı. KUR.bat ile kurulumu kontrol et.');return
        self.leave_marker_view()
        # Each run requires explicit selection; cancel never reuses an older region.
        if not self.choose_kill_region():
            self._set_status('Sayaç seçimi iptal edildi · Montaj değişmedi');return
        region=self.load_kill_region()
        if not region:return
        try:
            stat=Path(self.current_path).stat()
        except OSError:
            self._set_status('Kaynak video okunamadı');return
        self.pause();self.restore_source();self.clear_review();self._live=False
        self.video.set_look('none');self.video.set_portrait(False)
        self._auto_cancelled=False;self._team_paused=False
        self._marker_original=(self.current_path,stat.st_size,stat.st_mtime_ns,deepcopy(self.model.snapshot()))
        self._marker_old_events=list(self._auto_events);self._marker_old_audit=list(self._scan_audit)
        self._scan_audit=[];self._marker_audit=[]
        stage=MarkerStage(self.model.total)
        self._auto_state={'marker_scan':True,'kept':deepcopy(self.model.clips),'removed':[],'stage':stage,'cut_after':cut_after}
        self.timeline.scan_view=True;self.timeline.scan_cut=None;self.timeline.scan_marks=[];self.timeline.scan_position=0;self.timeline.scan_frontier=0;self.timeline.scan_done=False
        self.timeline.agent_pointers=[];self.timeline.work_frame=None;self.timeline.virtual_x=None;self.timeline.stop_work_motion()
        self.timeline.update();self.marker_back.hide();self.marker_pause.setText('Ⅱ Duraklat');self.marker_pause.show()
        self.auto_apply.hide();self.auto_button.setEnabled(False);self.top_auto.setEnabled(False);self.export_button.setEnabled(False)
        self.top_stop.show();self.auto_stop_button.show();self.scan_label.show();self.scan_progress.show();self.scan_progress.setRange(0,100);self.scan_progress.setValue(0)
        self.scan_label.setText('1. Kill işaretleme')
        self._set_status('Sayaç okunuyor · Tek imleç · Tarama ve taslak tamamlanana kadar kurgu korunur',True)
        self.effect_panel.show();self.effect_tabs.setCurrentWidget(self.kill_review);self.kill_review.setEnabled(False);self.agent_panel.setEnabled(False)
        self._cancel_media_scan()
        settings=dict(deepcopy(self.auto_settings),source_boundaries=list(self._source_boundaries))
        worker=KillScan(self.current_path,self.current_meta,region,self,settings=settings,markers_only=True)
        self._silence_scan=worker
        worker.marker_batch.connect(self._marker_batch)
        worker.audit_ready.connect(self._marker_report)
        worker.found.connect(self._marker_found)
        worker.failed.connect(self._marker_failed)
        worker.finished.connect(self._marker_worker_finished)
        self._auto_timer.start(100);worker.start()

    def _marker_stage(self):
        state=self._auto_state or {}
        return state.get('stage') if state.get('marker_scan') else None

    def _marker_batch(self,position,events):
        stage=self._marker_stage()
        if stage and not self._auto_cancelled:stage.ingest(position,events)

    def _marker_report(self,lines):
        if self._marker_stage() and not self._auto_cancelled:self._marker_audit=list(lines)

    def _marker_found(self,events):
        stage=self._marker_stage()
        if stage and not self._auto_cancelled:stage.finish(events)

    def _marker_worker_finished(self):
        stage=self._marker_stage()
        if stage and not stage.complete and not self._auto_cancelled:
            self._marker_failed('Sayaç taraması tamamlanamadı.')
        elif not stage:
            self._marker_buttons_idle()

    def _marker_valid(self):
        try:
            path,size,mtime,snapshot=self._marker_original
            stat=Path(self.current_path).stat()
            return path==self.current_path and (size,mtime)==(stat.st_size,stat.st_mtime_ns) and snapshot==self.model.snapshot()
        except (OSError,TypeError,ValueError):return False

    def _marker_step(self):
        stage=self._marker_stage()
        if not stage or stage.paused:return
        if not self._marker_valid():self.cancel_marker_scan('Kaynak veya kurgu değişti · Tarama iptal edildi');return
        if self._auto_state.get('cut_stage') is not None:
            self._marker_cut_step(self._auto_state['cut_stage']);return
        self.timeline.scan_frontier=stage.frontier
        # Move to the real event timestamp first; drop the marker on the next tick.
        if stage.pending and self.timeline.scan_position!=stage.pending[0][0]:
            t=stage.pending[0][0];self.timeline.move_scan_cursor(t);self.player.setPosition(t)
            self._set_status(f'Doğrulanan artışa gidiliyor · {t/1000:.3f} sn',True)
        elif stage.pending:
            t,before,after=stage.step()
            self.timeline.scan_marks=list(stage.marks)
            self._set_status(f'Kill {len(stage.marks)} · {before} → {after} · {t/1000:.3f} sn · Sarı işaret eklendi',True)
        elif stage.ready:
            if self._auto_state.get('cut_after') and stage.marks:
                self._begin_marker_cut(stage)
            else:self._finish_marker_scan(stage)
            return
        elif self.timeline.scan_position!=stage.frontier:
            self.timeline.move_scan_cursor(stage.frontier)
            self.player.setPosition(min(self.model.total-1,stage.frontier))
            self._set_status(f'Sayaç taranıyor · {len(stage.marks)} doğrulanmış artış',True)
        self.scan_progress.setValue(min(99,round(100*stage.frontier/stage.total)))
        x=self.timeline.work_source_x(self.timeline.scan_position)
        self.timeline_scroll.ensureVisible(int(x),75,60,0);self.timeline.update()

    def _begin_marker_cut(self, stage):
        try:
            cut=MarkerCutStage(self.model.total,stage.marks,self._source_boundaries)
        except ValueError as exc:
            self._finish_marker_scan(stage);self._set_status(str(exc));return
        self._auto_state['cut_stage']=cut
        self.timeline.scan_cut=cut
        self.scan_label.setText('2. Kill pencerelerini böl')
        self.scan_progress.setRange(0,max(1,cut.action_count));self.scan_progress.setValue(0)
        self._set_status(f'{len(stage.marks)} sarı nokta hazır · Önce bütün ±1 sn bölmeleri yapılacak',True)
        self.timeline.update()

    def _marker_cut_step(self,cut):
        if cut.done:
            self._commit_marker_cut(cut);return
        action=cut.pending[0]
        if self.timeline.scan_position!=action.target:
            self.timeline.move_scan_cursor(action.target);self.player.setPosition(action.target)
            self._set_status(f'İmleç {action.target/1000:.3f} sn konumuna gidiyor',True)
        else:
            cut.step()
            if action.kind=='split':
                self.scan_label.setText('2. Kill pencerelerini böl')
                self._set_status(f'Bölündü · {action.target/1000:.3f} sn · {len(cut.cuts)} sınır',True)
            else:
                a,b=action.span
                self.scan_label.setText('3. İşaretsiz aralıkları çıkar')
                self._set_status(f'Çıkarıldı · {a/1000:.3f}–{b/1000:.3f} sn · Sarı pencere dışında',True)
            self.scan_progress.setValue(cut.action_count-len(cut.pending))
        self.timeline_scroll.ensureVisible(int(self.timeline.work_source_x(action.target)),75,60,0)
        self.timeline.update()

    def _commit_marker_cut(self,cut):
        if not self._marker_valid():
            self.cancel_marker_scan('Kaynak veya kurgu değişti · İşlem iptal edildi');return
        try:
            clips=cut.result()
            if clips is None:
                self._finish_marker_scan(self._marker_stage());return
            changed=self.model._change(clips,0)
        except ValueError as exc:
            self.cancel_marker_scan(str(exc));return
        self._auto_timer.stop();self._auto_state=None
        self._auto_events=list(cut.marks);self._marked_kills=list(cut.marks)
        self._scan_audit=list(self._marker_audit);self._director_report=cut.report()+self._scan_audit
        self._director_data=None;self._task_runner=None;self._append_from=0
        self.leave_marker_view();self._marker_buttons_idle();self._refresh_events()
        self._changed(f'{len(cut.marks)} kill · {len(clips)} klip · {len(cut.removed)} aralık çıkarıldı')
        self.timeline.playhead=0;self.player.setPosition(clips[0].start)
        self._store_draft();self.kill_review.filter.setCurrentIndex(4);self.kill_review.refresh()
        self.effect_tabs.setCurrentWidget(self.kill_review)
        if changed:self.prepare_auto_preview()
        self._set_status(f'Kill montajı tamamlandı · {len(cut.marks)} işaret / {len(clips)} klip · Geri Al kullanılabilir')

    def toggle_marker_pause(self):
        stage=self._marker_stage()
        if not stage:return
        stage.paused=not stage.paused
        if self._silence_scan and self._silence_scan.isRunning():self._silence_scan.set_paused(stage.paused)
        self.marker_pause.setText('▶ Devam' if stage.paused else 'Ⅱ Duraklat')
        if stage.paused:self.timeline.stop_work_motion();self._set_status('Kill işaretleme duraklatıldı · Mevcut OCR grubu tamamlanabilir')
        else:self._set_status('Kill işaretleme devam ediyor',True)

    def _marker_buttons_idle(self):
        self.auto_button.setEnabled(True);self.top_auto.setEnabled(True);self.export_button.setEnabled(True)
        self.top_stop.hide();self.auto_stop_button.hide();self.marker_pause.hide()
        self.scan_label.hide();self.scan_progress.hide();self.kill_review.setEnabled(True);self.agent_panel.setEnabled(True)

    def _finish_marker_scan(self,stage):
        self._auto_timer.stop();self._auto_state=None;self.timeline.stop_work_motion();self.timeline.scan_done=True;self.timeline.scan_position=None
        self._auto_events=list(stage.marks);self._scan_audit=list(self._marker_audit)
        self._marked_kills=list(stage.marks)
        self._refresh_events();self.timeline.update();self._marker_buttons_idle();self.marker_back.show()
        self.kill_review.filter.setCurrentIndex(0);self.kill_review.refresh()
        self._set_status(f'İşaretleme tamamlandı · {len(stage.marks)} doğrulanmış kill · Hiçbir klip kesilmedi' if stage.marks else 'Doğrulanmış kill yok · Sayaç alanını ve raporu kontrol et · Hiçbir klip kesilmedi')
        self.dirty=True

    def _marker_failed(self,msg):
        if not self._marker_stage():return
        self.cancel_marker_scan('Sayaç taraması başarısız · Kurgu değişmedi')
        QMessageBox.warning(self,'Kill işaretleme',msg)

    def cancel_marker_scan(self,message='İşaretleme iptal edildi · Kurgu değişmedi'):
        if not self._marker_stage():return
        self._auto_cancelled=True;self._auto_timer.stop();self._auto_state=None
        if self._silence_scan and self._silence_scan.isRunning():self._silence_scan.cancel()
        self._auto_events=self._marker_old_events;self._scan_audit=self._marker_old_audit
        self.leave_marker_view();self._refresh_events();self.marker_pause.hide();self.scan_label.hide();self.scan_progress.hide()
        if not self._silence_scan or not self._silence_scan.isRunning():self._marker_buttons_idle()
        self._set_status(message)

    def leave_marker_view(self):
        if self.timeline.scan_view:
            self.pause();self.clear_review();self.timeline.stop_work_motion()
        self.timeline.scan_view=False;self.timeline.scan_cut=None;self.timeline.scan_marks=[];self.timeline.scan_position=None;self.timeline.scan_done=False
        self.marker_back.hide();self.timeline.update();self.video.set_portrait(self._format=='vertical')

    def show_marker_view(self):
        if self._auto_state or self._auto_ready or not self.current_path:return
        self.timeline.scan_view=True;self.timeline.scan_cut=None;self.timeline.scan_done=True;self.timeline.scan_position=None
        self.timeline.scan_marks=list(self._marked_kills);self.marker_back.show();self.timeline.update()

    def inspect_marker(self,t):
        if self._marker_stage():return
        self.play_source_range(max(0,t-2500),min(self.model.total,t+3500))
