"""Non-modal event review tab, thumbnails loaded only for visible rows."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtGui import QPixmap,QIcon
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QListWidget,QListWidgetItem,QLabel,QPushButton,QComboBox,QMessageBox,QAbstractItemView
from core.kill_review import rows,restore_window,removed_rows,restore_range
from engine.export_video import resolve_tool

def thumbnail(path,t):
    ff=resolve_tool('ffmpeg')
    if not ff:return b''
    try:
        p=subprocess.run([ff,'-v','error','-ss',str(t/1000),'-i',path,'-frames:v','1','-vf','scale=144:-2','-f','image2pipe','-vcodec','mjpeg','pipe:1'],capture_output=True,timeout=6,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return p.stdout if p.returncode==0 else b''
    except (OSError,subprocess.TimeoutExpired):return b''

class KillReview(QWidget):
    def __init__(self,w):
        super().__init__(w);self.w=w;self.data=[];self.gaps=[];self.signature=None;self.cache={};self.job=None;self.pool=ThreadPoolExecutor(max_workers=1);self.source=None;self.rejected=set()
        l=QVBoxLayout(self);l.setContentsMargins(5,5,5,5);l.setSpacing(5)
        self.info=QLabel('Tarama sonrası olaylar burada.');self.info.setWordWrap(True);l.addWidget(self.info)
        self.filter=QComboBox();self.filter.addItems(['Tüm gözlemler','Montaj dışında','Montajda','Doğrulanmamış','Tüm dışarıda kalan videolar','Elle reddedilenler']);self.filter.setCurrentIndex(4);l.addWidget(self.filter)
        self.list=QListWidget();self.list.setIconSize(QSize(144,82));self.list.setWordWrap(True);self.list.setUniformItemSizes(True);self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);l.addWidget(self.list,1)
        self.reason=QLabel('Olay seç.');self.reason.setWordWrap(True);self.reason.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);l.addWidget(self.reason)
        row=QHBoxLayout();self.jump=QPushButton('▶ Bölümü izle');self.add=QPushButton('+ Montaja ekle');self.add.setObjectName('primary');row.addWidget(self.jump);row.addWidget(self.add);l.addLayout(row)
        row=QHBoxLayout();self.reject=QPushButton('İncelemede reddet');self.reject.setObjectName('danger');self.reject.clicked.connect(self.reject_selected);self.bulk=QPushButton('Tüm görünenleri seç');self.bulk.clicked.connect(self.list.selectAll);row.addWidget(self.reject);row.addWidget(self.bulk);l.addLayout(row)
        back=QPushButton('↩ Montajı izle');back.clicked.connect(w.return_to_montage);l.addWidget(back)
        self.filter.currentIndexChanged.connect(self.populate);self.list.currentItemChanged.connect(self.selection);self.list.itemSelectionChanged.connect(self.selection);self.list.itemDoubleClicked.connect(lambda _:self.seek());self.jump.clicked.connect(self.seek);self.add.clicked.connect(self.restore)
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(150)
    def refresh(self):
        w=self.w;pending=w._auto_ready;director=pending.get('director') if pending else w._director_data
        events,_,settings=director if director else (getattr(w,'_auto_events',[]),None,w.auto_settings)
        clips=pending['kept'] if pending else w.model.clips
        report=list(dict.fromkeys(pending.get('report',[]) if pending else w._director_report+w._scan_audit))
        if not pending and w._scan_audit and not all(line in w._director_report for line in w._scan_audit):
            events=getattr(w,'_auto_events',[]);report=list(dict.fromkeys(w._director_report+w._scan_audit))
        source=w.current_path
        if self.source!=source:self.cache.clear();self.rejected.clear();self.source=source;self.signature=None
        data=rows(events,report,clips,settings,w._format=='vertical') if source else []
        gaps=removed_rows(clips,w.model.total,report,events) if source else []
        signature=(source,w._format,repr(data),repr(gaps),bool(pending))
        if signature==self.signature:return
        self.signature=signature;self.data=data;self.gaps=gaps;self.populate()
    def populate(self,*_):
        key=self.filter.currentIndex();old=self.selected();self.reject.setText('Reddetmeyi geri al' if key==5 else 'İncelemede reddet');self.list.clear()
        for e in (self.gaps if key==4 else self.gaps+self.data if key==5 else self.data):
            rejected=self.key(e) in self.rejected
            if (key==5 and not rejected) or (key!=5 and rejected):continue
            if e['status']=='ARALIK':
                item=QListWidgetItem(f"{e['start']/1000:.3f} – {e['end']/1000:.3f} sn\nDışarıda · {(e['end']-e['start'])/1000:.2f} sn")
                item.setData(Qt.ItemDataRole.UserRole,e);item.setToolTip(e['reason']);item.setSizeHint(QSize(180,86));self.list.addItem(item);self.set_icon(item,e['t'])
                if old and old.get('start')==e['start'] and old.get('end')==e['end']:self.list.setCurrentItem(item)
                continue
            if (key==1 and e['included']) or (key==2 and not e['included']) or (key==3 and e['status']=='KABUL'):continue
            status=('Montajda' if e['included'] else 'Dışarıda')+' · '+('Doğrulandı' if e['status']=='KABUL' else 'Belirsiz' if e['status'] in ('BELİRSİZ','ADAY') else 'Düşüş/HUD')
            item=QListWidgetItem(f"{e['t']/1000:.3f} sn | {e['a']} → {e['b']}\n{status}");item.setData(Qt.ItemDataRole.UserRole,e);item.setToolTip(e['reason']);item.setSizeHint(QSize(180,86));self.list.addItem(item)
            self.set_icon(item,e['t'])
        n=sum(e['status']=='KABUL' for e in self.data);inc=sum(e['status']=='KABUL' and e['included'] for e in self.data)
        self.info.setText(f'{inc}/{n} doğrulanmış olay montajda · {len(self.gaps)} inceleme bölümü / {sum(e["end"]-e["start"] for e in self.gaps)/1000:.2f} sn dışarıda. Kaçırılan kill’leri videolardan kontrol et.')
        if self.list.count() and self.list.currentRow()<0:self.list.setCurrentRow(0)
        self.selection()
    def set_icon(self,item,t):
        if t in self.cache and self.cache[t]:
            pix=QPixmap();pix.loadFromData(self.cache[t]);item.setIcon(QIcon(pix))
    def selection(self,*_):
        e=self.selected();self.reason.setText(e['reason'] if e else 'Olay seç.');self.jump.setEnabled(bool(e));chosen=self.selected_many();allowed=bool(chosen and not self.w._auto_ready and not self.w._auto_state);self.add.setEnabled(allowed and any(not v['included'] for v in chosen));self.reject.setEnabled(bool(chosen));self.add.setText(f'+ {len(chosen)} bölümü ekle' if len(chosen)>1 else '+ Montaja ekle')
    @staticmethod
    def key(e):
        return (e.get('status'),e.get('start',e['t']),e.get('end',e['t']),e.get('a'),e.get('b'))
    def selected_many(self):
        return [item.data(Qt.ItemDataRole.UserRole) for item in self.list.selectedItems()]
    def reject_selected(self):
        chosen=self.selected_many()
        if self.filter.currentIndex()==5:
            self.rejected.difference_update(self.key(e) for e in chosen)
        else:self.rejected.update(self.key(e) for e in chosen if not e['included'])
        self.populate()
    def selected(self):
        item=self.list.currentItem();return item.data(Qt.ItemDataRole.UserRole) if item else None
    def tick(self):
        if self.job and self.job[2].done():
            src,t,f=self.job;self.job=None
            if src==self.source:
                try:self.cache[t]=f.result()
                except Exception:self.cache[t]=b''
                for i in range(self.list.count()):
                    item=self.list.item(i)
                    if item.data(Qt.ItemDataRole.UserRole)['t']==t:self.set_icon(item,t)
        if self.job or not self.isVisible() or not self.source:return
        for i in range(self.list.count()):
            item=self.list.item(i)
            if not self.list.visualItemRect(item).intersects(self.list.viewport().rect()):continue
            t=item.data(Qt.ItemDataRole.UserRole)['t']
            if t not in self.cache:self.job=(self.source,t,self.pool.submit(thumbnail,self.source,t));break
    def seek(self):
        e=self.selected();w=self.w
        if not e or not w.current_path or w._auto_state or (w._silence_scan and w._silence_scan.isRunning()):return
        cfg=w._director_data[2] if w._director_data else w.auto_settings
        a=e.get('start',max(0,e['t']-round(cfg.get('before',1.5)*1000)))
        b=e.get('end',min(w.model.total,e['t']+round(cfg.get('after',2)*1000)))
        w.play_source_range(a,b)
    def restore(self):
        chosen=[e for e in self.selected_many() if not e['included']];w=self.w
        if not chosen or w._auto_ready or w._auto_state or (w._silence_scan and w._silence_scan.isRunning()) or (w.export_job and w.export_job.isRunning()):return
        if any(e['status'] not in ('KABUL','ARALIK') for e in chosen) and QMessageBox.question(w,'Belirsiz olay','Seçilenler arasında doğrulanmamış gözlem var. Kaynak görüntüyü geri ekle?')!=QMessageBox.StandardButton.Yes:return
        cfg=w._director_data[2] if w._director_data else w.auto_settings
        try:
            clips=w.model.clips
            for e in sorted(chosen,key=lambda e:e.get('start',e['t'])):
                clips=restore_range(clips,e['start'],e['end'],w.model.total) if e['status']=='ARALIK' else restore_window(clips,e['t'],w.model.total,cfg['before'],cfg['after'],e['status']=='KABUL')
            if w.model._change(clips,0):
                self.rejected.difference_update(self.key(e) for e in chosen);w._changed(f'{len(chosen)} kaynak inceleme bölümü geri eklendi');w._store_draft();self.refresh()
            else:w._set_status('Yeni eklenebilir aralık yok (minimum klip 0,1 sn).')
        except ValueError as exc:w._set_status(str(exc))
    def shutdown(self):self.timer.stop();self.pool.shutdown(wait=False,cancel_futures=True)
