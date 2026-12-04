"""Complete, independent studio layout: all controls have real handlers."""
from PySide6.QtCore import Qt,QPropertyAnimation,QEasingCurve,QTimer
from PySide6.QtGui import QAction,QKeySequence,QPixmap
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
 QStackedWidget,QSplitter,QSlider,QScrollArea,QTabWidget,QComboBox,QDoubleSpinBox,
 QGroupBox,QFormLayout,QProgressBar,QSizePolicy,QButtonGroup,QGraphicsOpacityEffect)
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from ui.timeline import TimelineView
from ui.live_monitor import LiveMonitor
from effects import EFFECTS,TRANSITIONS
from main_utils import format_time
from ui.theme import STUDIO_STYLE

class PreviewVideoWidget(QVideoWidget):
    def mouseDoubleClickEvent(self,event):
        self.setFullScreen(not self.isFullScreen());event.accept()
    def keyPressEvent(self,event):
        if self.isFullScreen() and event.key() in (Qt.Key.Key_Escape,Qt.Key.Key_F11):
            self.setFullScreen(False);event.accept()
        else:super().keyPressEvent(event)

class TimelineScrollArea(QScrollArea):
    def resizeEvent(self,event):
        super().resizeEvent(event)
        w=self.window()
        if hasattr(w,'timeline_scroll') and hasattr(w,'timeline'):
            QTimer.singleShot(0,w.update_zoom)


def button(text,handler=None,kind=None,tooltip=None):
    b=QPushButton(text);b.setMinimumHeight(34)
    if kind:b.setObjectName(kind)
    b.setToolTip(tooltip or text)
    if handler:b.clicked.connect(handler)
    return b

def text_label(value,kind=None):
    w=QLabel(value);w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if kind:w.setObjectName(kind)
    return w

def stack_v(parent=None,spacing=8,margins=(12,12,12,12)):
    layout=QVBoxLayout(parent);layout.setSpacing(spacing);layout.setContentsMargins(*margins)
    return layout

def build_studio_ui(w):
    root=QWidget();w.setCentralWidget(root)
    layout=stack_v(root,0,(0,0,0,0))
    header=QFrame();header.setObjectName('header')
    toolbar=QHBoxLayout(header);toolbar.setContentsMargins(10,5,10,5);toolbar.setSpacing(8)
    toolbar.addWidget(text_label('S.b Editör','brand'))
    toolbar.addSpacing(12)
    w.import_button=button('Video Aç / Ekle',w.select_file,'ghost','Ctrl+O · Mevcut projeye video ekle')
    toolbar.addWidget(w.import_button);toolbar.addStretch(1)
    w.top_auto=button('✦ OTOMATİK MONTAJ',w.start_auto,'autoPrimary','Sayaç seç → sarı işaretleri yerleştir → ±1 sn böl → işaretsiz aralıkları çıkar.');w.top_auto.setMinimumHeight(42);w.top_auto.setMinimumWidth(190);toolbar.addWidget(w.top_auto)
    w.export_button=button('Dışa Aktar',w.save_mp4,'primary','Ctrl+Shift+S · MP4');toolbar.addWidget(w.export_button)
    toolbar.addWidget(button('⚙ Ayarlar',w.configure_auto,'ghost','Otomatik montaj ayarları'))
    layout.addWidget(header)
    taskbar=QFrame();taskbar.setObjectName('taskbar');task=QHBoxLayout(taskbar);task.setContentsMargins(12,6,12,6);task.setSpacing(8)
    w.status_led=text_label('●','subbrand');task.addWidget(w.status_led)
    w.status_message=text_label('Hazır · Video yükle','muted');w.status_message.setWordWrap(True);w.status_message.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);task.addWidget(w.status_message,1)
    w.scan_label=text_label('OTO hazırlanıyor','subbrand');w.scan_label.setMaximumWidth(180);w.scan_label.setWordWrap(True);task.addWidget(w.scan_label);w.scan_label.hide()
    w.scan_progress=QProgressBar();w.scan_progress.setFixedWidth(160);task.addWidget(w.scan_progress);w.scan_progress.hide()
    w.export_progress=QProgressBar();w.export_progress.setFixedWidth(155);task.addWidget(w.export_progress);w.export_progress.hide()
    w.top_stop=button('■ İptal',w.cancel_auto,'danger');task.addWidget(w.top_stop);w.top_stop.hide()
    w.marker_pause=button('Ⅱ Duraklat',w.toggle_marker_pause,'secondary');task.addWidget(w.marker_pause);w.marker_pause.hide()
    w.marker_back=button('↩ Kurguya dön',w.leave_marker_view,'secondary');task.addWidget(w.marker_back);w.marker_back.hide()
    w.auto_apply=button('✓ Montajı Uygula',w.apply_auto,'primary');task.addWidget(w.auto_apply);w.auto_apply.hide()
    w.cancel_export_button=button('■ İptal',w.cancel_export,'danger');task.addWidget(w.cancel_export_button);w.cancel_export_button.hide()
    layout.addWidget(taskbar)

    # Compact sequence navigation, inside the middle region rather than a workspace ribbon.
    workbar=QFrame();workbar.setObjectName('workspaceBar')
    work=QHBoxLayout(workbar);work.setContentsMargins(8,4,8,4);work.setSpacing(8)
    formats=QButtonGroup(w);formats.setExclusive(True)
    w.horizontal_tab=button('YouTube · 16:9',lambda:w.switch_format('horizontal'),'workspace','Yatay kurgu');w.horizontal_tab.setCheckable(True);w.horizontal_tab.setChecked(True)
    w.vertical_tab=button('Shorts · 9:16',lambda:w.switch_format('vertical'),'workspace','Bağımsız dikey kurgu');w.vertical_tab.setCheckable(True)
    for b in (w.horizontal_tab,w.vertical_tab):formats.addButton(b);work.addWidget(b)
    work.addStretch(1)
    w.shorts_button=button('Shorts üret',w.generate_shorts,'ghost','Bağımsız kısa kurgu');w.shorts_button.setEnabled(False);work.addWidget(w.shorts_button)
    w.pages=QStackedWidget();layout.addWidget(w.pages,1)
    # Fade the page transition, not the actual video frame stream.
    def page_fade(index):
        page=w.pages.widget(index)
        if page is None:return
        old=getattr(w,'_page_fade',None)
        if old:old.stop()
        effect=QGraphicsOpacityEffect(page);effect.setOpacity(.72);page.setGraphicsEffect(effect)
        anim=QPropertyAnimation(effect,b'opacity',page);anim.setDuration(170);anim.setStartValue(.72);anim.setEndValue(1.);anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda:page.setGraphicsEffect(None));w._page_fade=anim;anim.start()
    w.pages.currentChanged.connect(page_fade)
    home=QWidget();welcome=stack_v(home,10,(20,10,20,10))
    welcome.addStretch()
    from pathlib import Path
    import sys
    art=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'assets'/'splash.png'
    hero=QLabel();hero.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pix=QPixmap(str(art))
    if not pix.isNull():
        hero.setPixmap(pix.scaled(540,300,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));welcome.addWidget(hero)
    title=text_label('S.b Editör  ✦  Montaja başla','title')
    title.setAlignment(Qt.AlignmentFlag.AlignCenter);welcome.addWidget(title)
    sub=text_label('1. Video aç     →     2. Otomatik montaj     →     3. MP4 dışa aktar','muted')
    sub.setAlignment(Qt.AlignmentFlag.AlignCenter);welcome.addWidget(sub)
    subtitle=text_label('Videonu buraya sürükle ve bırak · Orijinal dosya korunur','subtle')
    subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter);welcome.addWidget(subtitle)
    openrow=QHBoxLayout();openrow.addStretch()
    openrow.addWidget(button('＋ İlk Videonu Aç',w.select_file,'primary'))
    openrow.addWidget(button('Kaydedilmiş Projeyi Aç',w.open_project,'ghost'))
    openrow.addStretch();welcome.addLayout(openrow)
    notice=text_label('Videoyu pencereye sürükleyip bırakabilirsin. Kill sayacı alanını seçerek otomatik montaj yapabilirsin.','muted')
    notice.setAlignment(Qt.AlignmentFlag.AlignCenter);notice.setWordWrap(True)
    welcome.addWidget(notice);welcome.addStretch()
    w.pages.addWidget(home)

    editor=QWidget();ed=stack_v(editor,9,(11,10,11,10))
    from ui.auto_team_panel import TeamPanel
    upper=QSplitter(Qt.Orientation.Horizontal);w.upper_split=upper;upper.setChildrenCollapsible(True)
    ed.addWidget(upper,1)
    w.main_split=QSplitter(Qt.Orientation.Vertical);w.main_split.setChildrenCollapsible(True)
    left=QFrame();left.setObjectName('panel')
    ll=stack_v(left,12,(12,12,12,12))
    ll.addWidget(text_label('PROJE  /  MEDYA','section'))
    w.file_label=text_label('Video yüklenmedi','title');w.file_label.setWordWrap(True)
    w.file_label.setStyleSheet('font-size:15px;');ll.addWidget(w.file_label)
    w.path_label=text_label('','muted');w.path_label.setWordWrap(True);ll.addWidget(w.path_label)
    w.source_info=text_label('–','subtle');w.source_info.setWordWrap(True);ll.addWidget(w.source_info)
    # Legacy manual-event state retained for old project compatibility, not displayed.
    w.events_label=text_label('');w.before_spin=QDoubleSpinBox(w);w.after_spin=QDoubleSpinBox(w)
    w.before_spin.setRange(0,30);w.before_spin.setValue(1);w.after_spin.setRange(.1,30);w.after_spin.setValue(1)
    w.events_label.hide();w.before_spin.hide();w.after_spin.hide()
    # Legacy controller handles reference hidden controls; no duplicate visible actions.
    legacy=QWidget(left);legacy.hide()
    w.auto_button=button('Kill montajı',w.start_auto,'ghost');w.auto_button.setParent(legacy)
    w.auto_stop_button=button('Taramayı Durdur',w.cancel_auto,'danger');w.auto_stop_button.setParent(legacy)
    # All calibration and reports remain accessible from the OTO menu.
    ll.addStretch()
    left_scroll=QScrollArea();left_scroll.setObjectName('mediaScroll')
    left_scroll.setWidgetResizable(True);left_scroll.setFrameShape(QFrame.Shape.NoFrame)
    left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    left_scroll.setMinimumWidth(100);left_scroll.setWidget(left)
    upper.addWidget(left_scroll)
    left_toggle=button('Medya',None,'ghost','Sol paneli aç / kapat');work.insertWidget(0,left_toggle)
    upper.addWidget(w.main_split)

    center=QFrame();w.monitor_center=center;center.setObjectName('previewPanel');center.setMinimumWidth(220)
    cl=stack_v(center,8,(8,8,8,8));cl.addWidget(workbar)
    monitors=QSplitter(Qt.Orientation.Horizontal);monitors.setChildrenCollapsible(False)
    source=QFrame();w.source_panel=source;source.setObjectName('monitor');src=stack_v(source,4,(5,5,5,5))
    
    w.video=LiveMonitor();w.video.setMinimumHeight(60)
    w.video.setStyleSheet('background:#090909;');src.addWidget(w.video,1)
    program=QFrame();w.program_panel=program;program.setObjectName('monitor');pr=stack_v(program,4,(5,5,5,5))
    
    w.program_stack=QStackedWidget()
    w.program_notice=text_label('Montajı izle\n\nÖnizleme oluşturmak için aşağıdaki butonu kullan.','muted')
    w.program_notice.setWordWrap(True);w.program_notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
    w.program_stack.addWidget(w.program_notice)
    w.program_video=LiveMonitor();w.program_video.setMinimumHeight(60);w.program_video.setStyleSheet('background:#090909;')
    w.program_stack.addWidget(w.program_video);pr.addWidget(w.program_stack,1)
    monitors.addWidget(source);monitors.addWidget(program);monitors.setSizes([360,360]);cl.addWidget(monitors,1)
    overlay=QFrame();overlay.setObjectName('monitorOverlay');ol=stack_v(overlay,3,(7,4,7,4));ctop=QHBoxLayout();ctop.addStretch()
    w.preview_label=text_label('KAYNAK','subbrand');ctop.addWidget(w.preview_label);ol.addLayout(ctop)
    w.seek=QSlider(Qt.Orientation.Horizontal);w.seek.setRange(0,0)
    w.seek.sliderMoved.connect(w.seek_slider)
    w.seek.sliderPressed.connect(w.pause)
    ol.addWidget(w.seek)
    controls=QHBoxLayout();controls.setSpacing(6)
    w.time_label=text_label('00:00 / 00:00','time');controls.addWidget(w.time_label)
    controls.addStretch()
    controls.addWidget(button('«',lambda:w.jump_seconds(-5),'ghost','5 saniye geri'))
    controls.addWidget(button('‹',lambda:w.step_frame(-1),'ghost','Önceki kare'))
    w.play_button=button('▶ Oynat',w.toggle_play,'primary')
    controls.addWidget(w.play_button)
    controls.addWidget(button('›',lambda:w.step_frame(1),'ghost','Sonraki kare'))
    controls.addWidget(button('»',lambda:w.jump_seconds(5),'ghost','5 saniye ileri'))
    w.mute_button=button('🔊',w.toggle_mute,'ghost');controls.addWidget(w.mute_button);controls.addWidget(button("⛶",w.toggle_video_fullscreen,"ghost","Tam ekran · F11 / Esc"))
    ol.addLayout(controls)
    controls2=QHBoxLayout();controls2.addWidget(text_label('Hız','muted'))
    w.playback_speed=QComboBox()
    for rate in (0.5,0.75,1.0,1.25,1.5,2.0):w.playback_speed.addItem(f'{rate:g}×',rate)
    w.playback_speed.setCurrentIndex(w.playback_speed.findData(1.0))
    w.playback_speed.currentIndexChanged.connect(w.change_playback_speed)
    controls2.addWidget(w.playback_speed)
    controls2.addWidget(text_label('Ses','muted'))
    w.volume=QSlider(Qt.Orientation.Horizontal);w.volume.setRange(0,100);w.volume.setValue(80)
    controls2.addWidget(w.volume,1)
    w.preview_button=button('▶ Montaj',lambda:w.start_preview(),'ghost',
                      'Akıcı montajı izle; gerçek efektler hazırlanmış proxy veya MP4 çıktısında görünür.')
    controls2.addWidget(w.preview_button)
    w.restore_button=button('↶ Kaynak',w.restore_source,'ghost');w.restore_button.hide()
    controls2.addWidget(w.restore_button)
    ol.addLayout(controls2)
    w.video.attach_controls(overlay);w.monitor_overlay=overlay
    w.review_bar=QWidget();review=QHBoxLayout(w.review_bar);review.setContentsMargins(0,0,0,0)
    w.review_combo=QComboBox();w.review_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);w.review_combo.setMinimumContentsLength(12)
    review.addWidget(w.review_combo,1)
    review.addWidget(button('▶ Montajı izle',lambda:w.play_review(0,True),'primary'))
    review.addWidget(button('▶ Bölüm',lambda:w.play_review(w.review_combo.currentIndex()),'ghost'))
    review.addWidget(button('Gizle',w.review_bar.hide,'ghost'))
    cl.addWidget(w.review_bar);w.review_bar.hide()
    w.main_split.addWidget(center)

    right=QFrame();right.setObjectName('panel');right.setMinimumWidth(120)
    rl=stack_v(right,8,(10,11,10,11))
    rl.addWidget(text_label('Kurgu araçları','section'))
    w.clip_label=text_label('Bir klip seç','subbrand');w.clip_label.setWordWrap(True);rl.addWidget(w.clip_label)
    tabs=QTabWidget();tabs.setUsesScrollButtons(True);w.effect_tabs=tabs;rl.addWidget(tabs,1)
    trimtab=QWidget();tr=stack_v(trimtab,10,(8,12,8,10))
    form=QFormLayout()
    w.trim_start=QDoubleSpinBox();w.trim_start.setRange(0,1000000);w.trim_start.setDecimals(3);w.trim_start.setSuffix(' sn')
    w.trim_end=QDoubleSpinBox();w.trim_end.setRange(0,1000000);w.trim_end.setDecimals(3);w.trim_end.setSuffix(' sn')
    form.addRow('Başlangıç',w.trim_start);form.addRow('Bitiş',w.trim_end)
    tr.addLayout(form)
    w.trim_apply=button('✓ Kırpma Uygula',w.apply_trim,'primary');tr.addWidget(w.trim_apply)
    tr.addWidget(text_label('Zaman değerleri kaynak video zamanıdır.','muted'))
    tr.addSpacing(9)
    tr.addWidget(text_label('KLİP HIZI','section'))
    w.clip_speed=QComboBox()
    for rate in (0.25,0.5,0.75,1,1.25,1.5,2,3,4):w.clip_speed.addItem(f'{rate:g}×',float(rate))
    tr.addWidget(w.clip_speed)
    tr.addWidget(button('✓ Hızı Uygula',w.apply_speed,'ghost'))
    tr.addStretch();tabs.addTab(trimtab,'Kırp / Hız')
    efftab=QWidget();el=stack_v(efftab,10,(8,12,8,10))
    el.addWidget(text_label('RENK PROFİLİ','section'))
    w.effect=QComboBox()
    for key,(name,_) in EFFECTS.items():w.effect.addItem(name,key)
    el.addWidget(w.effect)
    el.addWidget(text_label('KAMERA HAREKETİ','section'))
    w.motion=QComboBox()
    for name,key in [('Yok','none'),('Yavaş yakınlaşma','zoom_in'),('Yavaş uzaklaşma','zoom_out')]:
        w.motion.addItem(name,key)
    el.addWidget(w.motion)
    el.addWidget(button('✓ Görünümü Uygula',w.apply_look,'primary'))
    el.addWidget(button('Efektleri kaldır',w.clear_look,'danger'))
    w.effect.currentIndexChanged.connect(w.preview_look);w.motion.currentIndexChanged.connect(w.preview_look)
    el.addStretch();tabs.addTab(efftab,'Renk / FX')
    trans=QWidget();tx=stack_v(trans,10,(8,12,8,10))
    tx.addWidget(text_label('SEÇİLİ KLİPTEN SONRAKİ GEÇİŞ','section'))
    w.transition=QComboBox()
    for key,(name,_) in TRANSITIONS.items():w.transition.addItem(name,key)
    tx.addWidget(w.transition)
    w.transition_duration=QDoubleSpinBox();w.transition_duration.setRange(.15,2.0)
    w.transition_duration.setValue(.4);w.transition_duration.setSingleStep(.05)
    w.transition_duration.setSuffix(' sn')
    tx.addWidget(w.transition_duration)
    tx.addWidget(button('✓ Geçiş Uygula',w.apply_transition,'primary'))
    tx.addWidget(button('▶ Kesimi izle',w.preview_transition,'transition','Kesimi canlı izle; tam geçiş görünümü için efektli düşük çözünürlük önizlemesini kullan'))
    tx.addWidget(button('Geçişi kaldır',w.clear_transition,'danger'))
    infot=text_label('Geçiş, seçili klipten sonraki klibe uygulanır.\nSon klibe geçiş eklenmez.','muted')
    infot.setWordWrap(True);tx.addWidget(infot);tx.addStretch()
    tabs.addTab(trans,'Geçiş')
    from ui.kill_review import KillReview
    w.kill_review=KillReview(w);tabs.addTab(w.kill_review,'İnceleme')
    w.agent_panel=TeamPanel(w);tabs.addTab(w.agent_panel,'OTO görevleri')
    tabs.currentChanged.connect(lambda index:w.agent_panel.refresh() if tabs.widget(index) is w.agent_panel else None)
    # Preview accuracy note remains in the player's tooltip rather than consuming panel space.
    right_scroll=QScrollArea();right_scroll.setWidgetResizable(True);right_scroll.setFrameShape(QFrame.Shape.NoFrame);right_scroll.setWidget(right);right_scroll.setMinimumWidth(300);w.effect_panel=right_scroll
    right_toggle=button('Araçlar',None,'ghost','Sağ paneli aç / kapat');work.addWidget(right_toggle)
    upper.addWidget(right_scroll)
    upper.setHandleWidth(6);w.main_split.setHandleWidth(6)
    upper.setStretchFactor(0,0);upper.setStretchFactor(1,5);upper.setStretchFactor(2,2)
    upper.setSizes([210,990,380]);left_scroll.hide()

    bottom=QFrame();bottom.setObjectName('timelinePanel')
    bl=stack_v(bottom,6,(11,9,11,9))
    row=QHBoxLayout();row.setSpacing(8)
    row.addWidget(text_label('Zaman çizelgesi','section'))
    w.timeline_info=text_label('Henüz klip yok','muted');row.addWidget(w.timeline_info,1)
    row.addWidget(text_label('Alt: zoom · Ctrl: yükseklik','muted'))
    w.zoom=QSlider(Qt.Orientation.Horizontal);w.zoom.setRange(1,64);w.zoom.setValue(1)
    w.zoom.setFixedWidth(160);w.zoom.valueChanged.connect(w.update_zoom);w.zoom.setParent(w);w.zoom.hide()
    
    height=QSlider(Qt.Orientation.Horizontal);height.setRange(75,180);height.setValue(100);height.setFixedWidth(95);height.setParent(w);height.hide();w.track_height=height
    bl.addLayout(row)
    w.timeline=TimelineView(w.model)
    height.valueChanged.connect(w.timeline.set_track_scale)
    w.timeline.clip_selected.connect(w.choose_clip)
    w.timeline.seek_requested.connect(w.seek_clip)
    w.timeline.reorder_requested.connect(w.reorder_clip)
    w.timeline.trim_requested.connect(w.trim_edge)
    w.timeline.context_requested.connect(w.timeline_context_menu)
    w.timeline.audio_context.connect(w.audio_context_menu)
    w.timeline.audio_cut.connect(w.cut_audio_at)
    w.timeline.boundary_requested.connect(w.transition_menu)
    w.timeline.music_context.connect(w.music_menu)
    w.timeline.music_edited.connect(w.edit_music_clip)
    w.timeline.target_selected.connect(w.select_target)
    w.timeline_scroll=TimelineScrollArea();w.timeline_scroll.setWidgetResizable(False)
    w.timeline_scroll.setMinimumHeight(50)
    w.timeline_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    w.timeline_scroll.setWidget(w.timeline)
    tools=QHBoxLayout();tools.setSpacing(3)
    modes=QButtonGroup(w);modes.setExclusive(True)
    select=button('V  Seçim',kind='workspace',tooltip='Klip seç ve sürükle');select.setCheckable(True);select.setChecked(True)
    razor=button('C  Jilet',kind='workspace',tooltip='Tıkladığın noktada klibi böl');razor.setCheckable(True)
    modes.addButton(select);modes.addButton(razor)
    select.clicked.connect(lambda:w.timeline.set_tool('select'));razor.clicked.connect(lambda:w.timeline.set_tool('razor'))
    tools.addWidget(select);tools.addWidget(razor)
    tools.addWidget(button('Böl',w.split_at_playhead));tools.addWidget(button('Sil',w.delete_selected,'danger'));tools.addWidget(button('↶',w.undo_edit));tools.addWidget(button('↷',w.redo_edit))
    tools.addWidget(button('♫ Ses ekle',w.add_audio,'audio','A2 müzik ekle; sürükleyerek taşı, kenarından kırp'));tools.addWidget(button('◇ Geçiş',w.default_transition,'transition'));tools.addStretch();bl.addLayout(tools)
    w.timeline.razor_requested.connect(w.razor_split)
    bl.addWidget(w.timeline_scroll,1)
    w.main_split.addWidget(bottom);w.main_split.setStretchFactor(0,5);w.main_split.setStretchFactor(1,4)
    w.main_split.setSizes([480,390]);w.pages.addWidget(editor)
    w.pages.setCurrentIndex(0)

    w.player=QMediaPlayer(w);w.audio=QAudioOutput(w)
    w.player.setAudioOutput(w.audio);w.player.setVideoSink(w.video.videoSink())
    w.audio.setVolume(.8)
    w.volume.valueChanged.connect(lambda val:w.audio.setVolume(val/100))

    menu=w.menuBar();file=menu.addMenu('Dosya');edit=menu.addMenu('Düzen');view=menu.addMenu('Görünüm')
    for m,label,fn in [(file,'Video aç / ekle',w.select_file),(file,'Yeni video projesi',w.new_video_project),(file,'Proje aç',w.open_project),(file,'Proje kaydet',w.save_project),(file,'MP4 dışa aktar',w.save_mp4),(file,'Çıkış',w.close),(edit,'Geri al',w.undo_edit),(edit,'Yinele',w.redo_edit),(edit,'Klibi böl',w.split_at_playhead),(edit,'Klibi sil',w.delete_selected),(view,'Tam ekran video',w.toggle_video_fullscreen),(view,'Panel boyutlarını sıfırla',lambda:(upper.setSizes([210,990,380]),w.main_split.setSizes([480,390])))]:
        action=m.addAction(label,fn)
        if label=='Proje aç':w.open_project_button=action
    w.batch_button=file.addAction('MP4 kuyruğu',w.open_batch_queue)
    auto=menu.addMenu('Otomatik montaj');auto.addAction('Kill montajı (±1 sn)',w.start_auto);auto.addAction('Yalnızca kill işaretle (kesme yok)',w.start_markers_only);auto.addAction('Kaynak kill işaretlerini göster',w.show_marker_view);auto.addAction('Tam OTO montaj (ayrı işlem)',w.start_full_auto);auto.addAction('Tüm kaynakları yeniden montajla',w.start_auto_all);auto.addAction('Montaj sihirbazı / ayarlar',w.configure_auto);auto.addAction('Mevcut montajı akıcı yap',w.repair_flow);auto.addAction('Montaj raporu',w.director_report);auto.addAction('Kill inceleme paneli',w.show_kill_review);auto.addAction('OTO görevleri',w.toggle_team_panel);auto.addAction('KILL yazılarını kaldır',w.remove_kill_badges);auto.addAction('Hızlı efektli önizleme · 360p',lambda:w.set_preview_quality('fast'));auto.addAction('Kaliteli efektli önizleme · 720p',lambda:w.set_preview_quality('quality'));auto.addAction('Thumbnail ve yayın taslağı üret',w.publish_pack);auto.addAction('Shorts üret',w.generate_shorts);auto.addAction('Sayaç alanını değiştir',w.choose_kill_region);auto.addAction('Yalnızca sessizlikleri kes',w.start_silence_auto);auto.addAction('Ölüm / izleme / killcam şablonu ekle',w.choose_death_template);auto.addAction('Ölüm şablonlarını yönet',w.manage_death_templates);auto.addAction('Tüm ölüm şablonlarını devre dışı bırak',w.clear_death_template)
    # Panel visibility is independent of splitter resizing.
    panel_actions=[]
    for label,panel in [('Medya paneli',left_scroll),('Efekt paneli',right_scroll),('Zaman çizelgesi',bottom),('Sekans seçimi',workbar)]:
        action=view.addAction(label);action.setCheckable(True);action.setChecked(not panel.isHidden());action.toggled.connect(panel.setVisible);panel_actions.append(action)
    def toggle_panel(index,panel):
        show=panel.isHidden();panel.setVisible(show);panel_actions[index].setChecked(show)
    left_toggle.clicked.connect(lambda:toggle_panel(0,left_scroll))
    right_toggle.clicked.connect(lambda:toggle_panel(1,right_scroll))
    view.aboutToShow.connect(lambda:[action.setChecked(not panel.isHidden()) for action,panel in zip(panel_actions,[left_scroll,right_scroll,bottom,workbar])])
    w.dual_monitors=view.addAction('İki monitör göster');w.dual_monitors.setCheckable(True);w.dual_monitors.setChecked(False)
    def toggle_monitors(on):
        if on:source.show();program.show();monitors.setSizes([1,1])
        else:w.focus_active_monitor()
    w.dual_monitors.toggled.connect(toggle_monitors);program.hide()
    def cinema():
        panels=[left_scroll,right_scroll,bottom,workbar]
        if getattr(w,'_cinema_visibility',None) is None:
            w._cinema_visibility=[not p.isHidden() for p in panels]
            for action,panel in zip(panel_actions,panels):panel.hide();action.setChecked(False)
        else:
            for action,panel,visible in zip(panel_actions,panels,w._cinema_visibility):panel.setVisible(visible);action.setChecked(visible)
            w._cinema_visibility=None
    view.addAction('Oynatıcıya odaklan',cinema)
    view.addAction('OTO inceleme şeridini göster',lambda:w.review_bar.setVisible(bool(w._review_items)))
    controls.addWidget(button('Odak',cinema,'ghost','Panelleri geçici gizle / geri getir'))
    shortcuts=[
        ('Ctrl+O',w.select_file),('Ctrl+Shift+O',w.open_project),('Ctrl+S',w.save_project),
        ('Ctrl+Shift+S',w.save_mp4),('Ctrl+Z',w.undo_edit),('Ctrl+Y',w.redo_edit),
        ('Ctrl+B',w.split_at_playhead),('Ctrl+K',w.split_at_playhead),('Ctrl+D',w.default_transition),('Ctrl+Shift+D',w.default_audio_transition),('Shift+D',w.default_transition),('=',lambda:w.zoom.setValue(w.zoom.value()+1)),('-',lambda:w.zoom.setValue(w.zoom.value()-1)),('Shift+1',lambda:left_scroll.show()),('Shift+3',lambda:(bottom.show(),w.timeline.setFocus())),('Shift+4',lambda:w.video.setFocus()),('Shift+5',lambda:right_scroll.show()),('K',w.pause),('L',w.play),('Delete',w.delete_selected),('Space',w.toggle_play),
        ('Left',lambda:w.step_frame(-1)),('Right',lambda:w.step_frame(1)),
        ('F11',w.toggle_video_fullscreen),('F10',cinema),('V',lambda:select.click()),('C',lambda:razor.click()),
    ]
    helpmenu=menu.addMenu('Kısayollar');
    for text in ('Alt + teker — yakınlaştır / uzaklaştır','Ctrl + teker — kanal yüksekliği','Teker — yatay gezinme'):
        helpmenu.addAction(text).setEnabled(False)
    for key,handler in shortcuts:
        labels={'V':'Seçim','C':'Jilet','=':'Yakınlaştır','-':'Uzaklaştır','Shift+1':'Medya paneli','Shift+3':'Zaman çizelgesi','Shift+4':'Monitör','Shift+5':'Efekt paneli','Left':'Önceki kare','Right':'Sonraki kare','Ctrl+K':'Klip böl','Ctrl+D':'Video geçişi','Ctrl+Shift+D':'Ses yumuşatma','Shift+D':'Varsayılan geçiş','Space':'Oynat / duraklat','F10':'Odak','F11':'Tam ekran','K':'Duraklat','L':'Oynat','Ctrl+O':'Video aç','Ctrl+Shift+O':'Proje aç','Ctrl+S':'Kaydet','Ctrl+Shift+S':'MP4 dışa aktar','Ctrl+Z':'Geri al','Ctrl+Y':'Yinele','Ctrl+B':'Klip böl','Delete':'Klibi sil'}
        action=QAction(labels.get(key,key),w);action.setShortcut(QKeySequence(key))
        action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        action.triggered.connect(handler);w.addAction(action);helpmenu.addAction(action)

    from PySide6.QtWidgets import QMessageBox
    info=menu.addMenu('Bilgi')
    info.addAction('Sürüm · V5.44',lambda:QMessageBox.information(w,'S.b Editör','V5.44'))
    info.addAction('Nasıl kullanılır?',lambda:QMessageBox.information(w,'Kullanım rehberi','1. Video aç veya sürükle.\n2. Otomatik montaj: üstteki yeşil butondan başlat. Dişli ile stil ve aralıkları ayarla.\n3. Sayaç alanını işaretle. Sarı imleç doğrulanan +1 artışları işaretler; tüm ±1 sn bölmelerinden sonra işaretsiz aralıkları çıkarır.\n4. Kill İnceleme panelinden çıkarılan aralıkları izle ve geri ekle.\n5. Otomatik montaj → Montaj raporu ile OCR sonuçlarını kontrol et.\n6. Kurguya dön ile normal zaman çizelgesine dön.'))
