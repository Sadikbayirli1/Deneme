from PySide6.QtCore import Qt,QRect,QPoint
from PySide6.QtGui import QPixmap,QPainter,QPen,QColor
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QWidget,QDialogButtonBox

class FramePicker(QWidget):
    def __init__(self,pix,parent=None):
        super().__init__(parent);self.pix=pix;self.a=None;self.b=None;self.setMinimumSize(480,270);self.setCursor(Qt.CursorShape.CrossCursor)
    def image_rect(self):
        s=self.pix.size();s.scale(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        return QRect((self.width()-s.width())//2,(self.height()-s.height())//2,s.width(),s.height())
    def bounded(self,p):
        r=self.image_rect();return QPoint(max(r.left(),min(r.right()+1,p.x())),max(r.top(),min(r.bottom()+1,p.y())))
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:self.a=self.b=self.bounded(e.position().toPoint());self.update()
    def mouseMoveEvent(self,e):
        if self.a is not None and e.buttons() & Qt.MouseButton.LeftButton:self.b=self.bounded(e.position().toPoint());self.update()
    def mouseReleaseEvent(self,e):
        if self.a is not None:self.b=self.bounded(e.position().toPoint());self.update()
    def region(self):
        if self.a is None or self.b is None:return None
        r=self.image_rect();a,b=self.a,self.b
        if abs(a.x()-b.x())<3 or abs(a.y()-b.y())<3:return None
        return [(min(a.x(),b.x())-r.x())/r.width(),(min(a.y(),b.y())-r.y())/r.height(),(max(a.x(),b.x())-r.x())/r.width(),(max(a.y(),b.y())-r.y())/r.height()]
    def paintEvent(self,e):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#090d12'));p.drawPixmap(self.image_rect(),self.pix)
        if self.a is not None and self.b is not None:
            r=QRect(self.a,self.b).normalized();p.fillRect(r,QColor(0,200,230,45));p.setPen(QPen(QColor('#23d9ef'),2));p.drawRect(r)

class RegionDialog(QDialog):
    def __init__(self,pix,parent=None,death=False):
        super().__init__(parent);self.setWindowTitle('Ölüm / izleme yazısını seç' if death else 'Kill sayacı alanını seç');self.resize(1150,750);self.result_region=None
        layout=QVBoxLayout(self);layout.addWidget(QLabel('Sabit ölüm / izleme / killcam yazısını çevrele; kenarlarda az boşluk bırak. Yazının en az bir saniye göründüğü bir anı seç.' if death else 'Fareyle yalnızca kendi kill sayını (0–100) çevreleyen dikdörtgeni çiz. Sayı iki/üç basamaklı olunca da alana sığmalı. Takım skoru, simge ve diğer sayıları dahil etme.'))
        self.picker=FramePicker(pix);layout.addWidget(self.picker,1)
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(self.save);b.rejected.connect(self.reject);layout.addWidget(b)
    def save(self):
        r=self.picker.region()
        if r:self.result_region=r;self.accept()
