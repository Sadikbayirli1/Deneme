from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QGroupBox,
 QLabel,QComboBox,QPushButton,QLineEdit,QFileDialog,QDoubleSpinBox,QCheckBox,QDialogButtonBox,QSpinBox,QScrollArea,QWidget)
from engine.export_options import ExportOptions

class ExportOptionsDialog(QDialog):
    def __init__(self,parent=None,defaults=None):
        super().__init__(parent)
        self.setWindowTitle('MP4 Ayarları · S.b Editör')
        self.setMinimumWidth(470)
        self.defaults=defaults or ExportOptions()
        outer=QVBoxLayout(self);scroll=QScrollArea(self);scroll.setWidgetResizable(True);content=QWidget();scroll.setWidget(content);outer.addWidget(scroll,1)
        layout=QVBoxLayout(content);layout.setSpacing(9);self.resize(660,720)
        note=QLabel('Orijinal video korunur. İşlem yeni bir MP4 dosyası oluşturur.');note.setWordWrap(True)
        layout.addWidget(note)
        grp=QGroupBox('Görüntü');form=QFormLayout(grp)
        self.profile=QComboBox()
        for title,key in [('Kaynak boyutu / FPS','source'),('YouTube · 1080p (kaynak FPS, en çok 60)','1080p60'),
                          ('YouTube · 1440p','1440p'),('YouTube · 4K','4k'),('Shorts · 1080×1920','vertical'),('TikTok · 1080×1920','tiktok'),('Reels · 1080×1920','reels'),('Hızlı önizleme · 640×360','proxy'),('Dikey proxy','proxy_vertical')]:
            self.profile.addItem(title,key)
        self.profile.setCurrentIndex(max(0,self.profile.findData(self.defaults.profile)))
        form.addRow('Çıkış profili',self.profile)
        self.encoder=QComboBox()
        for title,key in [('Otomatik (GPU → CPU yedekli)','auto'),('CPU · H.264','cpu'),('NVIDIA NVENC','nvenc')]:
            self.encoder.addItem(title,key)
        self.encoder.setCurrentIndex(max(0,self.encoder.findData(self.defaults.encoder)))
        form.addRow('Kodlayıcı',self.encoder)
        self.quality=QSpinBox();self.quality.setRange(14,28);self.quality.setValue(self.defaults.quality);self.quality.setToolTip('Düşük CRF = daha yüksek kalite, daha büyük dosya');form.addRow('Kalite (CRF)',self.quality)
        self.crop=QComboBox();self.crop.addItem('Bulanık arka plan (HUD korunur)','blur');self.crop.addItem('Merkez kırpma','center');self.crop.addItem('Hareket ağırlıklı klip kadrajı','action');self.crop.setCurrentIndex(max(0,self.crop.findData(self.defaults.vertical_mode)));form.addRow('Dikey kadraj',self.crop)
        self.interpolate=QCheckBox('Ağır çekimde hareket interpolasyonu (yavaş)');self.interpolate.setChecked(self.defaults.motion_interp);form.addRow(self.interpolate)
        def file_field(label,value,pattern):
            row=QHBoxLayout();line=QLineEdit(value);b=QPushButton('Seç');b.clicked.connect(lambda:line.setText(QFileDialog.getOpenFileName(self,label,'',pattern)[0] or line.text()));row.addWidget(line);row.addWidget(b);form.addRow(label,row);return line
        self.lut=file_field('LUT',self.defaults.lut_path,'LUT (*.cube)');self.subs=file_field('Montaj altyazısı',self.defaults.subtitles_path,'Altyazı (*.srt *.ass)');layout.addWidget(grp)
        audio=QGroupBox('Ses ve müzik');af=QFormLayout(audio)
        musicbox=QHBoxLayout();self.music=QLineEdit(self.defaults.music_path)
        self.music.setPlaceholderText('İsteğe bağlı MP3/WAV/M4A dosyası')
        musicbox.addWidget(self.music,1)
        browse=QPushButton('Gözat')
        browse.clicked.connect(self.browse_music);musicbox.addWidget(browse)
        af.addRow('Müzik dosyası',musicbox)
        self.music_start=QDoubleSpinBox();self.music_start.setRange(0,1000000);self.music_start.setDecimals(3);self.music_start.setValue(self.defaults.music_offset_ms/1000);self.music_start.setSuffix(' sn');af.addRow('Müzik başlangıcı',self.music_start)
        self.music_volume=QDoubleSpinBox();self.music_volume.setRange(0,1)
        self.music_volume.setSingleStep(.05);self.music_volume.setValue(self.defaults.music_volume)
        af.addRow('Müzik ses seviyesi',self.music_volume)
        self.duck=QCheckBox('Oyun sesi yükselince müziği kıs')
        self.duck.setChecked(self.defaults.duck_music);af.addRow('',self.duck)
        self.normalize=QCheckBox('Ses yüksekliğini dengele (yavaş olabilir)')
        self.normalize.setChecked(self.defaults.normalize_audio);af.addRow('',self.normalize)
        self.sfx=QCheckBox('Olay ve geçiş ses efektleri');self.sfx.setChecked(self.defaults.sfx);af.addRow(self.sfx)
        self.badges=QCheckBox('Doğrulanmış kill rozeti');self.badges.setChecked(self.defaults.badges);af.addRow(self.badges)
        self.clean=QCheckBox('Oyun/mikrofon karışımına gürültü azaltma ve kompresör');self.clean.setChecked(self.defaults.cleanup_audio);af.addRow(self.clean)
        self.sfx_volume=QDoubleSpinBox();self.sfx_volume.setRange(0,1);self.sfx_volume.setSingleStep(.05);self.sfx_volume.setValue(self.defaults.sfx_volume);af.addRow('SFX seviyesi',self.sfx_volume)
        self.loudness=QComboBox();[self.loudness.addItem(str(v)+' LUFS',v) for v in (-14,-16,-18)];self.loudness.setCurrentIndex(max(0,self.loudness.findData(self.defaults.loudness)));af.addRow('Ses hedefi',self.loudness)
        layout.addWidget(audio)
        intro=QGroupBox('Açılış animasyonu');ff=QFormLayout(intro)
        self.title=QLineEdit(self.defaults.intro_title);self.title.setMaxLength(120)
        self.title.setPlaceholderText('İsteğe bağlı giriş başlığı')
        ff.addRow('Başlık',self.title)
        self.overlay=QLineEdit(self.defaults.overlay_text);self.overlay.setMaxLength(120);ff.addRow('Video üstü yazı',self.overlay)
        self.outro=QLineEdit(self.defaults.outro_title);self.outro.setMaxLength(120);ff.addRow('Kapanış başlığı',self.outro);layout.addWidget(intro)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Onayla')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Vazgeç')
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def browse_music(self):
        path,_=QFileDialog.getOpenFileName(self,'Müzik dosyası seç','','Ses (*.mp3 *.wav *.m4a *.aac *.flac *.ogg)')
        if path:self.music.setText(path)

    def options(self):
        return ExportOptions(profile=self.profile.currentData(),encoder=self.encoder.currentData(),
          music_path=self.music.text().strip(),music_source_ms=self.defaults.music_source_ms if self.music.text().strip()==self.defaults.music_path else 0,music_length_ms=self.defaults.music_length_ms if self.music.text().strip()==self.defaults.music_path else 0,music_offset_ms=round(self.music_start.value()*1000),music_volume=self.music_volume.value(),
          duck_music=self.duck.isChecked(),normalize_audio=self.normalize.isChecked(),
          intro_title=self.title.text().strip(),overlay_text=self.overlay.text().strip(),outro_title=self.outro.text().strip(),quality=self.quality.value(),vertical_mode=self.crop.currentData(),lut_path=self.lut.text().strip(),subtitles_path=self.subs.text().strip(),sfx=self.sfx.isChecked(),badges=self.badges.isChecked(),motion_interp=self.interpolate.isChecked(),cleanup_audio=self.clean.isChecked(),sfx_volume=self.sfx_volume.value(),loudness=self.loudness.currentData(),group_size=self.defaults.group_size)
