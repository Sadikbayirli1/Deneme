"""Inline, collapsible director controls; no secondary video window."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget,QFrame,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QListWidget,QListWidgetItem,QCheckBox,QGridLayout,QComboBox
from core.auto_team import AGENTS,TASKS,task_category

class TeamPanel(QFrame):
    def __init__(self,window):
        super().__init__(window);self.w=window;self.agent='cut';self.refreshing=False;self.setObjectName('directorPanel')
        layout=QVBoxLayout(self);layout.setContentsMargins(8,8,8,8);layout.setSpacing(8)
        grid=QGridLayout();grid.setSpacing(8);self.buttons={}
        for i,(key,name,color) in enumerate(AGENTS):
            b=QPushButton('↖ '+name);b.setMinimumHeight(34);b.setCheckable(True);b.setObjectName('agent')
            b.setToolTip(name+' görevleri: seç, değiştir, kapat veya tekrar çalıştır')
            b.clicked.connect(lambda checked=False,k=key:self.select_agent(k));grid.addWidget(b,i//2,i%2);self.buttons[key]=b
        layout.addLayout(grid)
        row=QHBoxLayout();row.setSpacing(8)
        self.pause=QPushButton('Ⅱ Duraklat');self.pause.clicked.connect(window.toggle_team_pause);row.addWidget(self.pause)
        self.preview=QPushButton('▶ Taslak');self.preview.clicked.connect(window.preview_team);self.preview.setToolTip('Mevcut oynatıcıda korunan kaynak aralıklarını izle');row.addWidget(self.preview)
        layout.addLayout(row)
        self.status=QLabel('OTO görevleri · Otomatik Montaj ile başlat');self.status.setObjectName('subbrand');self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);self.status.setWordWrap(True);layout.addWidget(self.status)
        self.detail=QWidget();dl=QVBoxLayout(self.detail);dl.setContentsMargins(0,0,0,0);dl.setSpacing(8)
        self.active=QCheckBox('Seçili görev grubu etkin');self.active.toggled.connect(self.toggle_group);dl.addWidget(self.active)
        self.follow=QCheckBox('İşlemleri monitörde göster');self.follow.setChecked(True);dl.addWidget(self.follow)
        self.work_speed=QComboBox();self.work_speed.addItem('Canlı kurgu · Hızlı',100);self.work_speed.addItem('Canlı kurgu · Normal',220);self.work_speed.addItem('Canlı kurgu · İncele',600);self.work_speed.setCurrentIndex(1);dl.addWidget(self.work_speed)
        self.inspect=QPushButton('▶ Bu işlem aralığını izle');self.inspect.setEnabled(False);self.inspect.clicked.connect(window.inspect_work_range);dl.addWidget(self.inspect)
        self.history=QListWidget();self.history.setWordWrap(True);self.history.setMaximumHeight(110);self.history.setToolTip('Son 500 gerçek işlem adımı; tam görev raporu ayrıca kaydedilir.');dl.addWidget(self.history)
        self.restart=QPushButton('↻ Görevleri yeniden hesapla');self.restart.clicked.connect(lambda:window.restart_team());dl.addWidget(self.restart)
        self.tasks=QListWidget();self.tasks.setWordWrap(True);self.tasks.setMinimumHeight(130);self.tasks.itemChanged.connect(self.task_changed);dl.addWidget(self.tasks,1)
        layout.addWidget(self.detail,1);self.refresh()
    def select_agent(self,key):
        if (getattr(self.w,'_auto_state',None) or {}).get('team') and not self.w._team_paused:self.w.toggle_team_pause()
        self.agent=key;self.w.show_team_panel()
    def _disabled(self):
        runner=getattr(self.w,'_task_runner',None)
        return set(runner.disabled if runner and ((getattr(self.w,'_auto_state',None) or {}).get('team') or (getattr(self.w,'_auto_ready',None) or {}).get('team')) else self.w.auto_settings.get('disabled_tasks',[]))
    def toggle_group(self,on):
        if self.refreshing:return
        disabled=self._disabled();ids={t[1] for t in TASKS if t[0]==self.agent}
        self.w.change_team_tasks(disabled-ids if on else disabled|ids)
    def task_changed(self,item):
        if self.refreshing:return
        disabled=self._disabled();key=item.data(Qt.ItemDataRole.UserRole)
        if not key:return
        if item.checkState()==Qt.CheckState.Checked:disabled.discard(key)
        else:disabled.add(key)
        self.w.change_team_tasks(disabled)
    def refresh(self,detail=True):
        self.refreshing=True
        runner=getattr(self.w,'_task_runner',None);disabled=self._disabled();log={r['key']:r for r in runner.log} if runner else {}
        try:
            for key,name,color in AGENTS:
                b=self.buttons[key];b.setChecked(key==self.agent)
                status=runner.stage_status(key) if runner else ('Kapalı' if all(t[1] in disabled for t in TASKS if t[0]==key) else 'Hazır')
                b.setText(f'↖ {name}'+(' ✓' if status=='Tamam' else ' ×' if status=='Kapalı' else ' ·' if '/' in status else ''));b.setToolTip(name+' · '+status+' | Görevleri düzenle')
            busy=bool(getattr(self.w,'_auto_state',None) and runner and not runner.finished) or bool(getattr(self.w,'_auto_state',None) and runner)
            self.pause.setEnabled(busy);self.pause.setText('▶ Devam' if getattr(self.w,'_team_paused',False) else 'Ⅱ Duraklat')
            self.preview.setEnabled(bool(runner and runner.log and not runner.rejected and (getattr(self.w,'_auto_state',None) or getattr(self.w,'_auto_ready',None))))
            self.restart.setEnabled(bool(runner and (getattr(self.w,'_auto_state',None) or getattr(self.w,'_auto_ready',None))))
            ids=[t for t in TASKS if t[0]==self.agent];self.active.setChecked(any(t[1] not in disabled for t in ids))
            if detail:
                position=self.tasks.verticalScrollBar().value();self.tasks.clear()
                for category in ('Güvenlik','Aktif Kurgu','Stil / Cila','Rapor'):
                    members=[t for t in ids if task_category(t[1])==category]
                    if not members:continue
                    heading=QListWidgetItem(category);heading.setForeground(QColor('#8b949e'));heading.setFlags(Qt.ItemFlag.NoItemFlags);self.tasks.addItem(heading)
                    for _,key,label in members:
                        r=log.get(key);desc=f" · {r['status']}: {r['detail']}" if r else ''
                        item=QListWidgetItem(('✓ ' if r and r['status']=='İşlendi' else '')+label)
                        item.setData(Qt.ItemDataRole.UserRole,key);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(Qt.CheckState.Unchecked if key in disabled else Qt.CheckState.Checked)
                        item.setToolTip(label+desc);self.tasks.addItem(item)
                self.tasks.verticalScrollBar().setValue(position)
        finally:self.refreshing=False
