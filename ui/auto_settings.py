from PySide6.QtWidgets import QDialog,QFormLayout,QComboBox,QDoubleSpinBox,QDialogButtonBox,QLabel,QSlider,QHBoxLayout,QSpinBox,QLineEdit,QPushButton,QFileDialog,QCheckBox

from PySide6.QtCore import Qt

def configure(window):
    dlg=QDialog(window);dlg.setWindowTitle('Otomatik Montaj Sihirbazı');form=QFormLayout(dlg)
    form.addRow(QLabel('Akıllı montaj · Kill, görüntü ve ses analizi'))
    style=QComboBox();style.addItems(['Hızlı Kill','Sinematik','Ritimli']);style.setCurrentText(window.auto_settings['style']);form.addRow('Stil',style)
    intensity=QComboBox();intensity.addItems(['Güvenli','Dengeli','Agresif']);intensity.setCurrentText(window.auto_settings.get('intensity','Dengeli'));form.addRow('Kurgu yoğunluğu',intensity)
    quality=QComboBox();quality.addItems(['Kaliteli · 720p','Hızlı · 360p']);quality.setCurrentIndex(1 if window.auto_settings.get('preview_quality')=='fast' else 0);form.addRow('Efektli önizleme',quality)
    fields={}
    for key,label,lo,hi,step in [('before','Kill öncesi (sn)',.1,10,.1),('after','Kill sonrası (sn)',.1,10,.1),('threshold','Sessizlik eşiği (dB)',-70,-10,1),('silence','Minimum sessizlik (sn)',.1,5,.05)]:
        box=QDoubleSpinBox();box.setRange(lo,hi);box.setDecimals(2);box.setSingleStep(step);box.setValue(window.auto_settings[key]);row=QHBoxLayout();slider=QSlider(Qt.Orientation.Horizontal);scale=100 if key=="silence" else 10 if key in ("before","after") else 1;slider.setRange(round(lo*scale),round(hi*scale));slider.setValue(round(box.value()*scale));slider.valueChanged.connect(lambda v,b=box,f=scale:b.setValue(v/f));box.valueChanged.connect(lambda v,a=slider,f=scale:a.setValue(round(v*f)));row.addWidget(slider,1);row.addWidget(box);form.addRow(label,row);fields[key]=box
    from core.audio_events import GAMES
    game=QComboBox();game.addItems(GAMES);game.setCurrentText(window.auto_settings.get('game','Genel'));form.addRow('Oyun profili (yerel ses örnekleri)',game)
    folder=QLineEdit(window.auto_settings.get('music_folder',''));browse=QPushButton('Klasör seç');browse.clicked.connect(lambda:folder.setText(QFileDialog.getExistingDirectory(dlg,'Yalnızca kullanım hakkın olan müzikler',folder.text()) or folder.text()));row=QHBoxLayout();row.addWidget(folder);row.addWidget(browse);form.addRow('Otomatik müzik klasörü',row)
    candidates=QCheckBox('Aday olayları kullan (yalnızca çok güçlü eş zamanlı ses + hareket)');candidates.setChecked(window.auto_settings.get('use_candidates',False));form.addRow(candidates)
    fallback=QCheckBox('Kill bulunamazsa görüntüyü kesmeden güvenli renk/ses düzenle');fallback.setChecked(window.auto_settings.get('safe_fallback',True));form.addRow(fallback)
    zero=QCheckBox('Sayaç 0 ile başlamalı (maç ortasında başlayan kayıtta kapat)');zero.setChecked(window.auto_settings.get('require_zero',False));form.addRow(zero)
    multi=QCheckBox('Birden fazla maç: 3 sn sabit sıfırda yeni sayaç');multi.setChecked(window.auto_settings.get('multiple_matches',False));form.addRow(multi)
    sfx=QCheckBox('Otomatik ses efektleri (özgün sentez)');sfx.setChecked(window.auto_settings.get('sfx',True));form.addRow(sfx)
    badges=QCheckBox('Videoya KILL yazısı ekle (isteğe bağlı)');badges.setChecked(window.auto_settings.get('badges',False));form.addRow(badges)
    flow=QCheckBox('Akıcı oyun: normal hız, az geçiş, kesintisiz sahneler');flow.setChecked(window.auto_settings.get('flow',True));form.addRow(flow)
    smooth=QCheckBox('Takılmayı önle: akıcı modda düz kesim, montajı tek parça hazır olunca oynat');smooth.setChecked(window.auto_settings.get('no_stutter',True));form.addRow(smooth)
    proxy=QCheckBox('Uygula sonrası akıcı efektli önizlemeyi hazırla');proxy.setChecked(window.auto_settings.get('auto_proxy',True));form.addRow(proxy)
    ramp=QCheckBox('Sinematik: kademeli hız değişimi');ramp.setChecked(window.auto_settings.get('ramp',True));form.addRow(ramp);ramp.setEnabled(not flow.isChecked());flow.toggled.connect(lambda on:ramp.setEnabled(not on))
    long=QSpinBox();long.setRange(0,3600);long.setSpecialValueText('Olaylara göre');long.setValue(window.auto_settings.get('horizontal_seconds',0));long.setSuffix(' sn');form.addRow('Yatay hedef süre (güvenlik öncelikli)',long)
    short=QSpinBox();short.setRange(15,180);short.setValue(window.auto_settings.get('short_seconds',55));short.setSuffix(' sn');form.addRow('Shorts hedefi',short)
    note=QLabel("Sessizlik yalnızca doğrulanmış kill varsa uzun, düşük hareketli aralıklarda kısaltılır. Aday seçimi açık izin gerektirir. Kill çevresi korunur. Ritimli stil, varsa A2 müziğinin vuruşlarını değerlendirir. Ayarlar sonraki taramaya uygulanır.");note.setWordWrap(True);form.addRow(note)
    buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);form.addRow(buttons)
    if dlg.exec()!=QDialog.DialogCode.Accepted:return False
    window.auto_settings.update({k:v.value() for k,v in fields.items()});window.auto_settings.update(style=style.currentText(),intensity=intensity.currentText(),preview_quality='fast' if quality.currentIndex() else 'quality',game=game.currentText(),music_folder=folder.text().strip(),sfx=sfx.isChecked(),badges=badges.isChecked(),ramp=ramp.isChecked(),flow=flow.isChecked(),auto_proxy=proxy.isChecked(),strict_kills=True,no_stutter=smooth.isChecked(),use_candidates=candidates.isChecked(),protect_candidates=candidates.isChecked(),safe_fallback=fallback.isChecked(),multiple_matches=multi.isChecked(),require_zero=zero.isChecked(),horizontal_seconds=long.value(),short_seconds=short.value());return True
