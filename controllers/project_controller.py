"""ProjectController: extracted from MainWindow; shares Qt window state via mixin."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox
from core.edit_model import EditModel
from core.safety_tools import atomic_json_with_backup, load_json_with_backup
from engine.export_options import ExportOptions
from controllers.paths import session_file

class ProjectController:
    def _project_payload(self):
        self._store_draft()
        return {'app':'PUBGEditorStudio','version':2,'source':self.current_path,'edit':self.model.to_dict(),
                'source_files':list(self._source_files),'source_boundaries':list(self._source_boundaries),'append_from':self._append_from,'export_options':asdict(self._last_options),'manual_events':list(self.manual_events),'marked_kills':list(self._marked_kills),'format':self._format,'drafts':deepcopy(self._drafts),'director':self._director_payload()}
    def _director_payload(self):
        if not self._director_data:return None
        from core.auto_director import serialize_analysis
        try:return serialize_analysis(*self._director_data,source=self.current_path,report=self._director_report)
        except (OSError,ValueError):return None
    def autosave(self):
        if not self.current_path or not self.dirty:return
        try:atomic_json_with_backup(session_file(),self._project_payload())
        except OSError:pass  # No silent loss of source; user can still manually save.
    def offer_recovery(self):
        if self.current_path or not session_file().exists():return
        try:
            raw=load_json_with_backup(session_file())
            src=raw.get('source')
            if not src or not Path(src).is_file():return
        except (OSError,ValueError,AttributeError):return
        if QMessageBox.question(self,'Otomatik kurtarma',
              'Önceki oturumun otomatik montaj yedeği bulundu. Açmak ister misin?',
              QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
              QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self._open_project_data(raw)
    def save_project(self):
        if not self.current_path:
            QMessageBox.information(self,'Proje','Önce video aç.');return False
        suggested=self.project_path or str(Path(self._source_files[0] if self._source_files else self.current_path).with_suffix('.pubg.json'))
        path,_=QFileDialog.getSaveFileName(self,'Proje JSON kaydet',suggested,'PUBG Editor Projesi (*.json)')
        if not path:return False
        if not path.lower().endswith('.json'):path+='.json'
        try:
            atomic_json_with_backup(path,self._project_payload())
            self.project_path=str(Path(path).resolve());self.dirty=False
            self._set_status('Proje JSON ve önceki sürüm yedeği kaydedildi: '+Path(path).name)
            return True
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self,'Proje kaydedilemedi',str(exc));return False
    def open_project(self):
        if self._active_render():
            QMessageBox.information(self,'İşlem sürüyor','Önce dışa aktarmayı bitir.');return
        path,_=QFileDialog.getOpenFileName(self,'Proje aç',str(Path.home()),'Proje (*.json)')
        if not path:return
        try:
            data=load_json_with_backup(path)
            if self._open_project_data(data):
                self.project_path=str(Path(path).resolve());self.dirty=False
                self._set_status('Proje açıldı: '+Path(path).name)
        except (ValueError,KeyError,OSError,TypeError) as exc:QMessageBox.warning(self,'Proje açılamadı',str(exc))
    def _open_project_data(self,data):
        if not isinstance(data,dict) or not isinstance(data.get('edit'),dict):
            raise ValueError('Desteklenmeyen proje JSON biçimi. Beklenen alan: edit.')
        source=data.get('source') or data.get('video') or data.get('source_path')
        if not source or not Path(source).is_file():
            source,_=QFileDialog.getOpenFileName(self,'Projeye ait video dosyasını bul',str(Path.home()),
                   'Video (*.mp4 *.mkv *.mov *.avi *.webm *.m4v)')
            if not source:return False
        if not self.load_file(source):return False
        self.model.restore(data['edit'],self.model.total)
        self._source_files=[str(p) for p in data.get('source_files',[source]) if isinstance(p,str)] or [source]
        self._source_boundaries=sorted(set(b for b in data.get('source_boundaries',[]) if type(b) is int and 0<b<self.model.total))
        self._append_from=data.get('append_from',0) if data.get('append_from',0) in self._source_boundaries else 0
        self._refresh_edit();self.dirty=False
        from core.marker_stage import MarkerStage
        stage=MarkerStage(self.model.total)
        for e in data.get('marked_kills',[]) if isinstance(data.get('marked_kills'),list) else []:
            if isinstance(e,(list,tuple)) and len(e)==3 and all(type(v) is int for v in e):stage.ingest(0,[e])
        self._marked_kills=sorted(stage.seen);self._refresh_events()
        saved_events=data.get('manual_events',[])
        if isinstance(saved_events,list):
            self.manual_events=sorted(e for e in saved_events
                  if type(e) is int and 0<=e<=self.model.total)[:10000]
            self._refresh_events()
        saved=data.get('export_options')
        if isinstance(saved,dict):
            try:self._last_options=ExportOptions(**saved).validate()
            except (ValueError,TypeError):pass
        drafts=data.get('drafts',{})
        if isinstance(drafts,dict):
            for fmt,draft in drafts.items():
                if fmt not in ('horizontal','vertical'):continue
                try:
                    check=EditModel();check.restore(draft['edit'],self.model.total);options=ExportOptions(**draft['options']).validate()
                    self._drafts[fmt]={'edit':check.to_dict(),'options':asdict(options),'report':[x for x in draft.get('report',[]) if isinstance(x,str)][:10000]}
                except (KeyError,TypeError,ValueError,AttributeError):continue
        self._format='vertical' if data.get('format')=='vertical' else 'horizontal'
        from core.auto_director import restore_analysis
        try:self._director_data,self._director_report=restore_analysis(data.get('director'),self.current_path)
        except (OSError,ValueError,TypeError,KeyError):self._director_data=None;self._director_report=[]
        if not self._director_data and self._marked_kills:
            self._auto_events=list(self._marked_kills)
            self._director_report=list(self._drafts.get(self._format,{}).get('report',[]))
        self._refresh_events();self._update_format_ui()
        self._load_music()
        self.kill_review.refresh()
        return True
