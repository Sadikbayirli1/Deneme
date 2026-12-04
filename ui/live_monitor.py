"""Software-painted video sink, with in-widget hover controls and live effect previews."""
from PySide6.QtCore import Qt,QTimer,QRectF,QPointF,QEvent
from PySide6.QtGui import QPainter,QImage,QColor,QPainterPath,QPolygonF,QPen,QFont
from PySide6.QtWidgets import QWidget,QFrame
from PySide6.QtMultimedia import QVideoSink
import time,math

class LiveMonitor(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.setMouseTracking(True);self.setMinimumHeight(60)
        self.work=None;self.frame_ms=None;self.sink=QVideoSink(self);self.sink.videoFrameChanged.connect(self.receive)
        self.frame=QImage();self.previous=QImage();self.look='none';self.motion='none';self.motion_progress=0.;self.elapsed_ms=0.;self.transition='cut';self.started=0.;self.duration=.3;self.controls=None;self._full=False;self._home=None;self.portrait=False;self._blur_frame=QImage()
        self.hide_timer=QTimer(self);self.hide_timer.setSingleShot(True);self.hide_timer.timeout.connect(self.hide_controls)
        self.repaint_timer=QTimer(self);self.repaint_timer.setInterval(16);self.repaint_timer.timeout.connect(self.tick)
    def videoSink(self):return self.sink
    def receive(self,frame):
        if frame.isValid():
            img=frame.toImage()
            if not img.isNull():
                self.frame=img;self.frame_ms=frame.startTime()/1000 if frame.startTime()>=0 else None;self._blur_frame=QImage()
                if self.transition!='cut' and not self.started:
                    stamp=frame.startTime()/1000
                    if self.transition_target is None or stamp<0 or abs(stamp-self.transition_target)<300:self.started=time.monotonic()
                self.update()
    def clear(self):self.frame_ms=None;self.frame=QImage();self.previous=QImage();self.transition='cut';self.repaint_timer.stop();self.update()
    def cancel_transition(self):
        self.transition='cut';self.previous=QImage();self.repaint_timer.stop()
    def begin_transition(self,key,ms,target=None):
        if key=='cut' or self.frame.isNull():return
        self.previous=self.frame.copy();self.transition=key;self.started=0.;self.transition_target=target;self.wait_started=time.monotonic();self.duration=max(.15,ms/1000);self.repaint_timer.start()
    def tick(self):
        if (self.started and time.monotonic()-self.started>=self.duration) or (not self.started and time.monotonic()-self.wait_started>2):self.transition='cut';self.previous=QImage();self.repaint_timer.stop()
        self.update()
    def set_look(self,key,motion='none',progress=0.,elapsed_ms=None):
        # A static grade is repainted by incoming video frames, not a second position callback.
        if (self.look,self.motion)==(key,motion) and motion=='none' and key not in ('punch','flash'):return
        self.look=key;self.motion=motion;self.motion_progress=max(0.,min(1.,progress));self.elapsed_ms=max(0.,elapsed_ms if elapsed_ms is not None else progress*1000);self.update()
    def set_portrait(self,on):
        self.portrait=bool(on);self.update()
    def draw_frame(self,p,img,r):
        if img.isNull():return
        if self.look=="bw":img=img.convertToFormat(QImage.Format.Format_Grayscale8)
        z=1.+.12*(self.motion_progress if self.motion=='zoom_in' else 1-self.motion_progress) if self.motion!='none' else 1.
        if self.look=='punch':z=max(z,1+.18*max(0,1-self.elapsed_ms/350))
        crop=QRectF((img.width()-img.width()/z)/2,(img.height()-img.height()/z)/2,img.width()/z,img.height()/z)
        p.drawImage(r,img,crop)
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#080b10'));p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.frame.isNull():return
        if self.portrait:
            h=min(self.height(),self.width()*16/9);w=h*9/16;canvas=QRectF((self.width()-w)/2,(self.height()-h)/2,w,h)
            if self._blur_frame.isNull():self._blur_frame=self.frame.scaled(24,14,Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
            # Approximate blurred fill in the monitor; export uses real Gaussian blur.
            bg=self._blur_frame;cropw=bg.height()*9/16
            p.drawImage(canvas,bg,QRectF((bg.width()-cropw)/2,0,cropw,bg.height()))
            fw=min(w,h*self.frame.width()/self.frame.height());fh=fw*self.frame.height()/self.frame.width()
            r=QRectF(canvas.center().x()-fw/2,canvas.center().y()-fh/2,fw,fh)
        else:
            s=self.frame.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio);r=QRectF((self.width()-s.width())/2,(self.height()-s.height())/2,s.width(),s.height())
        self.draw_frame(p,self.frame,r)
        if self.transition!='cut' and not self.previous.isNull():
            t=min(1.,(time.monotonic()-self.started)/self.duration) if self.started else 0.;p.save();p.setClipRect(r)
            if self.transition.startswith('wipe'):
                old=QRectF(r)
                if self.transition.endswith(('up','down')):
                    old.setHeight(r.height()*(1-t))
                    if self.transition.endswith('down'):old.moveBottom(r.bottom())
                else:
                    old.setWidth(r.width()*(1-t))
                    if self.transition.endswith('right'):old.moveRight(r.right())
                p.setClipRect(old);self.draw_frame(p,self.previous,r)
            elif self.transition.startswith(('slide','smooth')):
                eased=t*t*(3-2*t) if self.transition.startswith('smooth') else t
                dx=dy=0.
                if self.transition.endswith('right'):dx=r.width()*eased
                elif self.transition.endswith('up'):dy=-r.height()*eased
                elif self.transition.endswith('down'):dy=r.height()*eased
                else:dx=-r.width()*eased
                old=r.translated(dx,dy);self.draw_frame(p,self.previous,old)
            elif self.transition=='zoomin':
                z=1+.5*t;old=QRectF(r.center().x()-r.width()*z/2,r.center().y()-r.height()*z/2,r.width()*z,r.height()*z);p.setOpacity(1-t);self.draw_frame(p,self.previous,old)
            elif self.transition=='hblur':
                tiny=self.previous.scaled(max(2,int(self.previous.width()/(1+15*t))),self.previous.height(),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation);p.setOpacity(1-t);self.draw_frame(p,tiny,r)
            elif self.transition=='radial':
                path=QPainterPath();path.moveTo(r.center());radius=max(r.width(),r.height())*2;circle=QRectF(r.center().x()-radius,r.center().y()-radius,radius*2,radius*2);path.arcTo(circle,90-360*t,-360*(1-t));path.closeSubpath();p.setClipPath(path);self.draw_frame(p,self.previous,r)
            elif self.transition=='pixelize':
                scale=max(2,int(1+22*math.sin(math.pi*t)))
                img=self.previous if t<.5 else self.frame
                tiny=img.scaled(max(1,img.width()//scale),max(1,img.height()//scale));p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,False);p.drawImage(r,tiny,QRectF(tiny.rect()));p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
            elif self.transition in ('circleopen','circleclose'):
                path=QPainterPath();rad=(r.width()**2+r.height()**2)**.5*(t if self.transition=='circleopen' else 1-t)/2
                if self.transition=='circleopen':path.addRect(r);path.setFillRule(Qt.FillRule.OddEvenFill)
                path.addEllipse(r.center(),rad,rad);p.setClipPath(path);self.draw_frame(p,self.previous,r)
            elif self.transition in ('fadeblack','fadewhite'):
                if t<.5:self.draw_frame(p,self.previous,r)
                p.fillRect(r,QColor(0,0,0,round(255*(1-abs(2*t-1)))) if self.transition=='fadeblack' else QColor(255,255,255,round(255*(1-abs(2*t-1)))))
            else:
                p.setOpacity(1-t);self.draw_frame(p,self.previous,r)
            p.restore()
        if self.look=='bw':
            # Qt grayscale conversion is applied to the current source frame.
            if self.transition=='cut':self.draw_frame(p,self.frame.convertToFormat(QImage.Format.Format_Grayscale8),r)
        else:
            tint={'warm':(255,159,65,29),'cool':(50,140,255,30),'cinema':(17,30,56,30),'bright':(255,255,255,27),'contrast':(0,0,0,24),'vivid':(24,184,122,15),'game':(0,145,210,13),'soft_lift':(255,255,255,12),'soft_highlight':(0,0,0,12),'soft_vivid':(24,184,122,8),'soft_cinema':(17,30,56,10),'soft_game':(0,145,210,5)}.get(self.look)
            if tint:p.fillRect(r,QColor(*tint))
        if self.look=='flash' and self.elapsed_ms<250:p.fillRect(r,QColor(255,255,255,round(100*(1-self.elapsed_ms/250))))
        if self.look=='vignette':
            from PySide6.QtGui import QRadialGradient,QBrush
            g=QRadialGradient(r.center(),max(r.width(),r.height())*.65);g.setColorAt(.35,QColor(0,0,0,0));g.setColorAt(1.,QColor(0,0,0,160));p.fillRect(r,QBrush(g))
        if self.work:
            title,detail,color,target=self.work
            box=QRectF(8,8,max(1,self.width()-16),62)
            p.fillRect(box,QColor(13,17,23,225));p.setPen(QColor(color));p.setFont(QFont('Segoe UI',10,QFont.Weight.DemiBold))
            p.drawText(box.adjusted(35,3,-5,-35),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,title)
            p.setPen(QColor('#e6edf3'));p.setFont(QFont('Segoe UI',9))
            status=(f'Hedef {target/1000:.3f} sn'+(' · Kare doğrulandı' if self.work_frame_matches(target) else ' · Kare bekleniyor / konumlanamadı')) if target is not None else ''
            p.drawText(box.adjusted(35,25,-5,-3),int(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)|int(Qt.TextFlag.TextWordWrap),status if status else detail[:200])
            p.setPen(QPen(QColor('#0d1117'),1));p.setBrush(QColor(color));p.drawPolygon(QPolygonF([QPointF(15,16),QPointF(15,39),QPointF(21,33),QPointF(27,44),QPointF(32,41),QPointF(25,30),QPointF(35,30)]))
    def set_work(self,work):
        self.work=work;self.update()
    def work_frame_matches(self,target):
        return self.frame_ms is not None and abs(self.frame_ms-target)<=180
    def attach_controls(self,controls):
        old=controls.parentWidget()
        if isinstance(old,LiveMonitor) and old is not self:
            old.controls=None;old.hide_timer.stop()
            for child in [controls,*controls.findChildren(QWidget)]:child.removeEventFilter(old)
        self.controls=controls;controls.setParent(self);controls.hide();self.place_controls()
        for child in [controls,*controls.findChildren(QWidget)]:child.setMouseTracking(True);child.removeEventFilter(self);child.installEventFilter(self)
    def place_controls(self):
        if self.controls:
            h=self.controls.sizeHint().height();self.controls.setGeometry(5,max(0,self.height()-h-5),max(1,self.width()-10),h);self.controls.raise_()
    def reveal(self):
        if self.controls:self.place_controls();self.controls.show();self.hide_timer.start(1500)
    def hide_controls(self):
        if self.controls:
            if any(child.underMouse() and child.isVisible() for child in self.controls.findChildren(QWidget)):self.hide_timer.start(600)
            else:self.controls.hide()
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.MouseMove,QEvent.Type.Enter,QEvent.Type.MouseButtonPress):self.reveal()
        return super().eventFilter(obj,event)
    def mouseMoveEvent(self,event):self.reveal();super().mouseMoveEvent(event)
    def enterEvent(self,event):self.reveal();super().enterEvent(event)
    def leaveEvent(self,event):self.hide_timer.start(400);super().leaveEvent(event)
    def resizeEvent(self,event):self.place_controls();super().resizeEvent(event)
    def mouseDoubleClickEvent(self,event):self.setFullScreen(not self.isFullScreen());event.accept()
    def isFullScreen(self):return self._full
    def setFullScreen(self,on):
        if bool(on)==self._full:return
        if on:
            self._home=self.parentWidget();self._layout=self._home.layout();self._index=self._layout.indexOf(self);self._layout.removeWidget(self);self.setParent(None);self._full=True;self.showFullScreen();self.setFocus()
        else:
            self._full=False;self.hide();self.setParent(self._home);self._layout.insertWidget(self._index,self,1) if hasattr(self._layout,'insertWidget') else self._layout.addWidget(self);self.show()
    def keyPressEvent(self,event):
        if self._full and event.key() in (Qt.Key.Key_Escape,Qt.Key.Key_F11):self.setFullScreen(False);event.accept()
        else:super().keyPressEvent(event)
