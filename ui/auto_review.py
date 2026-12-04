from PySide6.QtCore import Qt,QUrl
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,QSlider
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from main_utils import format_time
class AutoReview(QDialog):
    def __init__(self,w,kept,removed):
        super().__init__(w);self.w=w;self.source=w.current_path;self.kept=kept;self.removed=removed;self.setWindowTitle('OTO • Montaj inceleme');self.resize(780,620)
        self.setModal(False);self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        l=QVBoxLayout(self);l.addWidget(QLabel(f'{len(kept)} kalan klip • {len(removed)} silinen bölüm — kaynak korunur'))
        self.video=QVideoWidget();l.addWidget(self.video,1)
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.player.setAudioOutput(self.audio);self.player.setVideoOutput(self.video);self.player.setSource(QUrl.fromLocalFile(w.current_path))
        self.entries=QListWidget();l.addWidget(self.entries);self.items=[]
        for c in kept:self.items.append((c.start,c.end));self.entries.addItem('KALAN  '+format_time(c.start)+' → '+format_time(c.end))
        for a,b in removed:self.items.append((a,b));self.entries.addItem('SİLİNEN  '+format_time(a)+' → '+format_time(b))
        self.end=0;self.sequence=False;self.index=0;self.entries.itemClicked.connect(lambda _:self.select(self.entries.currentRow()))
        self.player.positionChanged.connect(self.position);self.slider=QSlider(Qt.Orientation.Horizontal);l.addWidget(self.slider);self.slider.sliderMoved.connect(self.player.setPosition)
        row=QHBoxLayout();l.addLayout(row)
        for label,fn in [('▶ Montajı izle',self.play_all),('▶ Seçili bölümü izle',lambda:self.select(self.entries.currentRow())),('Ⅱ Duraklat',self.player.pause),('▶ Devam',self.player.play),('Montajla devam et',self.accept),('Geri al',self.revert)]:
            b=QPushButton(label);b.clicked.connect(fn);row.addWidget(b)
        self.finished.connect(lambda _:self.player.stop());self.entries.setCurrentRow(0)
    def select(self,i,sequence=False):
        if not 0<=i<len(self.items):return
        self.sequence=sequence;self.index=i;a,self.end=self.items[i];self.slider.setRange(a,self.end);self.player.setPosition(a);self.player.play();self.entries.setCurrentRow(i)
    def play_all(self):self.select(0,True)
    def position(self,p):
        if not self.slider.isSliderDown():self.slider.setValue(p)
        if self.end and p>=self.end:
            if self.sequence and self.index+1<len(self.kept):self.select(self.index+1,True)
            else:self.player.pause();self.end=0
    def revert(self):
        if self.w.current_path==self.source and self.w.model.to_dict()['clips']==self.snapshot['clips']:self.w.undo_edit()
        self.reject()
