"""Custom-drawn V1/A1 visual timeline, real thumbnails and audio peaks."""
from __future__ import annotations
from PySide6.QtCore import Qt,Signal,QRectF,QPointF,QTimer
import time
from PySide6.QtGui import QColor,QPainter,QLinearGradient,QPen,QPixmap,QFont
from PySide6.QtWidgets import QWidget,QToolTip
from main_utils import format_time
from core.timeline_edit import insertion_slot,insertion_target,music_bounds,edit_music

class TimelineView(QWidget):
    music_context=Signal(object)
    music_edited=Signal(int,int,int)
    target_selected=Signal(str,int,int)
    razor_requested=Signal(int,int)
    clip_selected=Signal(int)
    seek_requested=Signal(int,int)    # clip index and source time
    reorder_requested=Signal(int,int)
    trim_requested=Signal(int,int,int)
    context_requested=Signal(int,int,object)
    audio_context=Signal(int,int,object)
    audio_cut=Signal(int,int)
    boundary_requested=Signal(int,object)

    def __init__(self,model,parent=None):
        super().__init__(parent)
        self.target="video";self.audio_source=0;self.model=model;self.track_scale=1.;self.zoom=1;self.playhead=0;self.tool="select"
        self.thumbnails={};self.waveform=[];self.markers=[];self.drag_start=None;self.scrubbing=False;self.auto_marks=[];self.virtual_x=None;self.setMouseTracking(True)
        self.scan_view=False;self.scan_cut=None;self.scan_marks=[];self.scan_position=None;self.scan_frontier=0;self.scan_done=False;self.work_frame=None;self.work_cursor=None;self._work_motion=QTimer(self);self._work_motion.setInterval(24);self._work_motion.timeout.connect(self._move_work_cursor);self.edge_drag=None;self.edge_preview=None;self.planned=[];self.agent_pointers=[];self.agent_rects=[];self.active_agent_rect=None;self.setFixedHeight(309)
        self.drop_slot=None;self.music_drag=None;self.music_preview=None
        self.setToolTip('Klip kenarını sürükle: uzat / kısalt • Gövdeyi sürükle: sırala • Cetveli sürükle: oynatma konumu')

    def set_track_scale(self,value):
        self.track_scale=value/100
        self.setFixedHeight(round(309*self.track_scale));self.update()

    def set_tool(self,tool):
        self.tool=tool
        self.setCursor(Qt.CursorShape.CrossCursor if tool=='razor' else Qt.CursorShape.ArrowCursor)

    def set_zoom(self,value,viewport=900):
        self.zoom=max(1,min(64,int(value)))
        self.setFixedWidth(max(int(viewport),round(max(300,viewport)*self.zoom)))
        self.update()

    def set_thumbnails(self,images):
        self.thumbnails=dict(images);self.update()

    def set_waveform(self,peaks):
        self.waveform=list(peaks);self.update()

    def _range(self):
        return max(100, self.model.timeline_total)

    def _x(self,ms):
        return 64+(self.width()-90)*ms/self._range()

    def _time(self,x):
        return max(0,min(self._range(),round((x-64)*self._range()/max(1,self.width()-90))))

    def _hit_clip(self,x):
        elapsed=0
        for i,c in enumerate(self.model.clips):
            next_pos=elapsed+c.timeline_duration
            if self._x(elapsed)<=x<=self._x(next_pos):return i,elapsed
            elapsed=next_pos
        return -1,0

    def _music_rect(self):
        w=self.window();opts=getattr(w,'_last_options',None)
        if not opts or not opts.music_path:return None
        a,b=music_bounds(opts,getattr(w,'music_duration',0),self.model.timeline_total)
        if self.music_preview:
            a,source,length=self.music_preview;b=min(self.model.timeline_total,a+length)
        return QRectF(self._x(a),210,max(0,self._x(b)-self._x(a)),29) if b>a else None

    def set_work_frame(self,frame):
        self.work_frame=frame
        if frame.target is None:
            self.stop_work_motion();self.update();return
        start=self.work_cursor if self.work_cursor is not None else frame.target
        self._work_start=start;self._work_target=frame.target;self._work_since=time.monotonic()
        self.work_cursor=start;self._work_motion.start();self.update()

    def move_scan_cursor(self,target):
        start=self.work_cursor if self.work_cursor is not None else (self.scan_position or 0)
        self.scan_position=target;self._work_start=start;self._work_target=target;self._work_since=time.monotonic()
        self.work_cursor=start;self._work_motion.start();self.update()

    def _move_work_cursor(self):
        t=min(1.,(time.monotonic()-self._work_since)/.09)
        self.work_cursor=self._work_start+(self._work_target-self._work_start)*(1-(1-t)**2)
        if t>=1:self._work_motion.stop()
        self.update()

    def stop_work_motion(self):
        self._work_motion.stop();self.work_cursor=None;self.update()

    def work_source_x(self,t):
        return 64+(self.width()-90)*t/max(1,self.model.total)

    def paintEvent(self,event):
        if self.scan_view:
            from ui.marker_view import paint_markers
            paint_markers(self);return
        if self.work_frame is not None:
            from ui.live_work_view import paint_work
            paint_work(self);return
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QColor('#0d1117'));p.scale(1,self.track_scale)
        width=self.width();total=self._range()
        p.setPen(QColor('#8b949e'))
        p.setFont(QFont('Consolas',9))
        p.drawText(12,31,'ZAMAN')
        p.drawText(19,95,'V1')
        p.drawText(19,172,'A1')
        p.fillRect(QRectF(54,44,width-70,88),QColor('#161b22'))
        p.fillRect(QRectF(54,142,width-70,61),QColor('#161b22'))
        ticks=8 if self.zoom==1 else min(55,8*self.zoom)
        for tick in range(ticks+1):
            t=total*tick/ticks;x=self._x(t)
            p.setPen(QPen(QColor('#30363d'),1))
            p.drawLine(QPointF(x,38),QPointF(x,204))
            p.setPen(QColor('#8b949e'))
            p.drawText(QPointF(x+3,22),format_time(t))
        elapsed=0
        colors=[('#1d4d36','#276749'),('#24476c','#30577e'),('#4d3b72','#68538b'),('#674629','#885c37')]
        for i,c in enumerate(self.model.clips):
            x1=self._x(elapsed);elapsed+=c.timeline_duration;x2=self._x(elapsed)
            rect=QRectF(x1+1,49,max(2,x2-x1-2),79)
            a,b=colors[i%len(colors)]
            grad=QLinearGradient(rect.topLeft(),rect.bottomRight())
            grad.setColorAt(0,QColor(a));grad.setColorAt(1,QColor(b))
            p.setBrush(grad)
            p.setPen(QPen(QColor('#f0883e') if i==self.model.selected and self.target=='video' else QColor('#30363d'),2 if i==self.model.selected and self.target=='video' else 1))
            p.drawRoundedRect(rect,5,5)
            if rect.width()>16:
                p.fillRect(QRectF(rect.left()+2,rect.top()+25,3,28),QColor('#c4e5f5'))
                p.fillRect(QRectF(rect.right()-5,rect.top()+25,3,28),QColor('#c4e5f5'))
            if rect.width()>85 and self.thumbnails:
                # Thumb is a real frame from current video, shown without distortion.
                n=min(160,max(12,round(self.model.total/3000)))
                pick=min(n-1,max(0,int(((c.start+c.end)/2)/max(1,self.model.total)*n)))
                pix=self.thumbnails.get(pick)
                if pix and not pix.isNull():
                    r=QRectF(rect.left()+5,rect.top()+5,min(92,rect.width()*.36),54)
                    p.save();p.setClipRect(r)
                    p.drawPixmap(r,pix,QRectF(pix.rect()))
                    p.restore()
            p.setPen(QColor('#e6edf3'))
            p.setFont(QFont('Segoe UI',10,QFont.Weight.DemiBold))
            offset=101 if rect.width()>190 and self.thumbnails else 10
            if rect.width()>30:p.drawText(QRectF(rect.left()+offset,rect.top()+10,max(0,rect.width()-offset-4),20),
                 Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,f'{i+1:02d}  {format_time(c.timeline_duration)}')
            p.setPen(QColor('#e6edf3'))
            p.setFont(QFont('Segoe UI',8))
            tags=' · '.join([v for v in (c.effect if c.effect!='none' else c.color_effect if c.color_effect!='none' else '',f'{c.speed:g}×' if c.speed!=1 else '',c.transition if c.transition!='cut' else '') if v])
            if rect.width()>120:p.drawText(QRectF(rect.left()+offset,rect.top()+32,max(0,rect.width()-offset-5),20),
                            Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,tags or 'KAYNAK KLİP')
        for i,c in enumerate(self.model.clips):
            x1=self._x(self.model.to_timeline(i,c.start));x2=self._x(self.model.to_timeline(i,c.end))
            p.fillRect(QRectF(x1+1,144,max(1,x2-x1-2),57),QColor('#244c43'))
            if c.transition!='cut' and i<len(self.model.clips)-1:
                p.setBrush(QColor('#665127') if self.target=='transition' and i==self.model.selected else QColor('#28251c'));p.setPen(QPen(QColor('#ffe07b'),2 if self.target=='transition' and i==self.model.selected else 1));p.drawRoundedRect(QRectF(x2-10,52,20,20),3,3);p.setPen(QColor('#ffe07b'));p.drawText(QRectF(x2-10,52,20,20),Qt.AlignmentFlag.AlignCenter,'◇')
        # A1 real waveform: source peaks projected along each edited segment.
        p.setPen(QPen(QColor('#3fb950'),1))
        if self.waveform and self.model.clips:
            elapsed=0
            for c in self.model.clips:
                x1=self._x(elapsed);elapsed+=c.timeline_duration;x2=self._x(elapsed)
                steps=max(1,min(2000,int(x2-x1)))
                for j in range(steps):
                    position=(j+.5)/steps
                    src=c.start+position*c.duration
                    index=min(len(self.waveform)-1,max(0,int(src/max(1,self.model.total)*len(self.waveform))))
                    peak=self.waveform[index]
                    x=x1+(x2-x1)*position
                    size=2+min(24,peak*24)
                    p.drawLine(QPointF(x,173-size),QPointF(x,173+size))
        else:
            p.setPen(QColor('#607c93'))
            p.drawText(QRectF(65,154,width-80,38),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,
                       'Gerçek ses dalgası analiz edildiğinde burada gösterilir.')
        for i,c in enumerate(self.model.clips):
            for a,b in c.muted_ranges:
                a=max(a,c.start);b=min(b,c.end)
                if b>a:
                    x1=self._x(self.model.to_timeline(i,a));x2=self._x(self.model.to_timeline(i,b))
                    p.fillRect(QRectF(x1,144,max(1,x2-x1),57),QColor(143,44,66,220))
        for i,c in enumerate(self.model.clips):
            for t in c.audio_cuts:
                if c.start<t<c.end:
                    x=self._x(self.model.to_timeline(i,t));p.setPen(QPen(QColor('#f1c96b'),1));p.drawLine(QPointF(x,144),QPointF(x,201))
            if self.target=='audio' and i==self.model.selected:
                from core.track_selection import audio_interval
                a,b=audio_interval(c,self.audio_source);x1=self._x(self.model.to_timeline(i,a));x2=self._x(self.model.to_timeline(i,b));p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor('#a8ffcc'),2));p.drawRect(QRectF(x1+1,144,max(1,x2-x1-2),57))
        opts=getattr(self.window(),'_last_options',None)
        p.setPen(QColor('#8b949e'));p.drawText(19,227,'A2')
        p.fillRect(QRectF(54,208,width-70,34),QColor('#192b2a'))
        r=self._music_rect()
        if r is not None:
            from pathlib import Path
            p.setPen(QPen(QColor('#a8ffcc') if self.target=='music' else QColor('#45aa86'),2));p.setBrush(QColor('#245c48'));p.drawRoundedRect(r,4,4)
            if r.width()>14:
                p.fillRect(QRectF(r.left()+2,216,3,17),QColor('#aeefca'));p.fillRect(QRectF(r.right()-5,216,3,17),QColor('#aeefca'))
            p.setPen(QColor('#d8fff0'));p.save();p.setClipRect(r);p.drawText(r.adjusted(9,0,-8,0),Qt.AlignmentFlag.AlignVCenter,Path(opts.music_path).name);p.restore()
        elif not opts or not opts.music_path:
            p.setPen(QColor('#638d81'));p.drawText(QRectF(65,210,width-90,29),Qt.AlignmentFlag.AlignVCenter,'Ses ekle ile müzik yerleştir')
        if self.drop_slot is not None:
            x=self._x(sum(c.timeline_duration for c in self.model.clips[:self.drop_slot]));p.setPen(QPen(QColor('#ffbd55'),3));p.drawLine(QPointF(x,42),QPointF(x,204))
            p.setPen(QColor('#ffdb93'));p.drawText(QPointF(x+5,42),'BURAYA TAŞI')
        if self.markers:
            p.setPen(QPen(QColor('#f5d547'),1));p.setBrush(QColor('#f5d547'))
            for moment in self.markers:
                for i,c in enumerate(self.model.clips):
                    if c.start<=moment<=c.end:
                        x=self._x(self.model.to_timeline(i,moment))
                        p.drawEllipse(QPointF(x,44),4,4)
        if self.model.clips:
            x=self._x(min(total,self.playhead))
            p.setPen(QPen(QColor('#58a6ff'),2))
            p.drawLine(QPointF(x,33),QPointF(x,242))
            p.setBrush(QColor('#58a6ff'));p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x,36),5,5)
        for a,b in self.auto_marks:
            for i,c in enumerate(self.model.clips):
                lo=max(a,c.start);hi=min(b,c.end)
                if hi>lo:
                    x1=self._x(self.model.to_timeline(i,lo));x2=self._x(self.model.to_timeline(i,hi))
                    p.fillRect(QRectF(x1,45,max(2,x2-x1),157),QColor(235,65,65,110))
        if self.planned:
            p.setPen(QColor('#9ad9c9'));p.setFont(QFont('Segoe UI',9));p.drawText(10,270,'OTO')
            draft_total=max(1,sum(c.timeline_duration for c in self.planned));elapsed=0
            for c in self.planned:
                x=64+(width-90)*elapsed/draft_total;elapsed+=c.timeline_duration
                x2=64+(width-90)*elapsed/draft_total
                color='#3b5965' if c.effect=='none' and c.color_effect=='none' else '#357a73'
                p.setBrush(QColor(color));p.setPen(QPen(QColor('#68c5b6'),1));p.drawRoundedRect(QRectF(x,250,max(2,x2-x-2),25),4,4)
                if c.transition!='cut':p.fillRect(QRectF(max(x,x2-5),251,4,23),QColor('#d7b4ef'))
                if c.kill_badge and x2-x>8:p.fillRect(QRectF(x+2,253,3,18),QColor('#efb975'))
        self.agent_rects=[];self.active_agent_rect=None
        if self.agent_pointers:
            # Role cursors remain available in the visible viewport when scrolling.
            window=self.window();scroll=getattr(window,'timeline_scroll',None)
            left=scroll.horizontalScrollBar().value() if scroll else 0
            visible=scroll.viewport().width() if scroll else width
            tile=max(42,min(105,(visible-22)/6));x=left+8
            for key,name,color,status,active in self.agent_pointers:
                rect=QRectF(x,282,tile-3,21);self.agent_rects.append((rect,key))
                p.setBrush(QColor('#243647' if active else '#172431'));p.setPen(QPen(QColor(color),2 if active else 1));p.drawRoundedRect(rect,4,4)
                p.setFont(QFont('Segoe UI',8));p.drawText(rect,Qt.AlignmentFlag.AlignCenter,'↖ '+name+(' ✓' if status=='Tamam' else ' ·' if status=='Kapalı' else ''))
                x+=tile
        if self.edge_preview is not None:
            x=self.edge_preview;p.setPen(QPen(QColor('#f6d278'),3));p.drawLine(QPointF(x,40),QPointF(x,204))
        if self.virtual_x is not None:
            from PySide6.QtGui import QPolygonF
            x=self.virtual_x;y=75
            active=next((a for a in self.agent_pointers if a[4]),None)
            p.setPen(QPen(QColor('#101010'),2));p.setBrush(QColor(active[2] if active else '#ffffff'))
            if active:self.active_agent_rect=(QRectF(x-5,y-5,32,39),active[0])
            p.drawPolygon(QPolygonF([QPointF(x,y),QPointF(x,y+24),QPointF(x+7,y+17),QPointF(x+13,y+28),QPointF(x+18,y+25),QPointF(x+11,y+14),QPointF(x+23,y+14)]))
        p.end()

    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton:return
        if self.scan_view:
            if self.scan_done and self.scan_marks:
                px=event.position().x();t,_,_=min(self.scan_marks,key=lambda e:abs(self.work_source_x(e[0])-px))
                if abs(self.work_source_x(t)-px)<=12:self.window().inspect_marker(t)
            event.accept();return
        point=QPointF(event.position().x(),event.position().y()/self.track_scale)
        for rect,key in self.agent_rects+([self.active_agent_rect] if self.active_agent_rect else []):
            if rect.contains(point):
                panel=getattr(self.window(),'agent_panel',None)
                if panel:panel.select_agent(key)
                event.accept();return
        if self.scan_view or self.work_frame is not None:event.accept();return
        idx,_=self._hit_clip(event.position().x())
        y=event.position().y()/self.track_scale
        if 208<=y<=242:
            r=self._music_rect();w=self.window();opts=w._last_options;x=event.position().x()
            if r is not None and r.left()-2<=x<=r.right()+2:
                self.target_selected.emit('music',self.model.selected,0)
                length=opts.music_length_ms or max(0,w.music_duration-opts.music_source_ms)
                edge=min(8,r.width()/3)
                mode='left' if abs(x-r.left())<=edge else 'right' if abs(x-r.right())<=edge else 'move'
                if mode!='move':length=min(length,self.model.timeline_total-opts.music_offset_ms)
                self.music_drag=(mode,x,opts.music_offset_ms,opts.music_source_ms,length,w.music_duration,self.model.timeline_total,self._range()/max(1,self.width()-90))
                self.setCursor(Qt.CursorShape.SizeHorCursor if mode!='move' else Qt.CursorShape.ClosedHandCursor)
            self.update();return
        if self.tool=='select' and 50<=y<=74:
            for i,c in enumerate(self.model.clips[:-1]):
                if c.transition!='cut' and abs(event.position().x()-self._x(self.model.to_timeline(i,c.end)))<=10:
                    self.target_selected.emit('transition',i,c.end);return
        if idx>=0 and 142<=y<=203 and self.tool!='razor':
            i,src=self.model.at_timeline(self._time(event.position().x()));self.target_selected.emit('audio',i,src);return
        if idx>=0 and 142<=y<=203 and self.tool=='razor':
            i,src=self.model.at_timeline(self._time(event.position().x()));self.audio_cut.emit(i,src);return
        if self.tool=='razor' and idx>=0 and 49<=(event.position().y()/self.track_scale)<=128:
            i,src=self.model.at_timeline(self._time(event.position().x()))
            if i>=0:self.razor_requested.emit(i,src)
            self.drag_start=None;return
        if idx>=0 and self.tool=='select' and 49<=(event.position().y()/self.track_scale)<=128:
            c=self.model.clips[idx];_,elapsed=self._hit_clip(event.position().x());x=event.position().x()
            left,right=self._x(elapsed),self._x(elapsed+c.timeline_duration)
            if min(abs(x-left),abs(x-right))<=min(10,(right-left)/3):
                self.edge_drag=(idx,'left' if abs(x-left)<abs(x-right) else 'right',x,c.start,c.end,c.speed,self._range()/max(1,self.width()-90));self.edge_preview=x;self.target_selected.emit('video',idx,c.start);return
        self.scrubbing=y<45
        if self.scrubbing:
            self.drag_start=None;self._seek_at(event.position().x());return
        self.drag_start=(idx,event.position().x()) if idx>=0 and 46<=(event.position().y()/self.track_scale)<=133 else None
        if idx>=0:
            self.target_selected.emit('video',idx,self.model.at_timeline(self._time(event.position().x()))[1])
            self.update()
        if self.drag_start is None:self._seek_at(event.position().x())

    def mouseMoveEvent(self,event):
        if self.scan_view or self.work_frame is not None:event.accept();return
        if self.music_drag:
            mode,x,a,src,length,duration,total,scale=self.music_drag
            self.music_preview=edit_music(mode,round((event.position().x()-x)*scale),a,src,length,duration,total);self.update();return
        if self.drag_start and event.buttons() & Qt.MouseButton.LeftButton:
            orig,x=self.drag_start
            if abs(event.position().x()-x)>=5 or self.drop_slot is not None:
                self.drop_slot=insertion_slot(self.model.clips,self._time(event.position().x()));self.setCursor(Qt.CursorShape.ClosedHandCursor)
                scroll=getattr(self.window(),'timeline_scroll',None)
                if scroll:scroll.ensureVisible(int(event.position().x()),70,40,0)
                self.update();return
        if self.edge_drag:
            self.edge_preview=event.position().x();self.update();return
        if not event.buttons():
            i,t=self._hit_clip(event.position().x());x=event.position().x()
            edge=i>=0 and 49<=(event.position().y()/self.track_scale)<=128 and min(abs(x-self._x(t)),abs(x-self._x(t+self.model.clips[i].timeline_duration)))<=9
            if self.tool=='select':self.setCursor(Qt.CursorShape.SizeHorCursor if edge else Qt.CursorShape.ArrowCursor)
        if self.scrubbing and event.buttons() & Qt.MouseButton.LeftButton:
            self._seek_at(event.position().x())
            window=self.window()
            if hasattr(window,'timeline_scroll'):window.timeline_scroll.ensureVisible(int(event.position().x()),36,50,0)
            event.accept();return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if self.scan_view or self.work_frame is not None:event.accept();return
        if event.button()!=Qt.MouseButton.LeftButton:return
        if self.music_drag:
            result=self.music_preview;self.music_drag=None;self.music_preview=None;self.setCursor(Qt.CursorShape.ArrowCursor)
            if result:self.music_edited.emit(*result)
            self.update();return
        if self.edge_drag:
            i,side,x,a,b,speed,scale=self.edge_drag
            delta=round((event.position().x()-x)*scale*speed)
            if side=='left':a=max(0,min(b-100,a+delta))
            else:b=max(a+100,min(self.model.total,b+delta))
            self.edge_drag=None;self.edge_preview=None;self.trim_requested.emit(i,a,b);self.update();return
        if self.scrubbing:
            self.scrubbing=False;self._seek_at(event.position().x());return
        if self.drag_start:
            orig,x=self.drag_start;slot=self.drop_slot
            self.drag_start=None;self.drop_slot=None;self.setCursor(Qt.CursorShape.ArrowCursor)
            if slot is not None or abs(event.position().x()-x)>=5:
                slot=insertion_slot(self.model.clips,self._time(event.position().x()))
                target=insertion_target(orig,slot,len(self.model.clips))
                if orig!=target:self.reorder_requested.emit(orig,target)
            else:self._seek_at(event.position().x())
            self.update()

    def mouseDoubleClickEvent(self,event):
        if self.scan_view or self.work_frame is not None:event.accept();return
        if self.tool=='select' and event.button()==Qt.MouseButton.LeftButton:
            x=event.position().x();y=event.position().y()/self.track_scale
            for i,c in enumerate(self.model.clips[:-1]):
                if 49<=y<=128 and abs(x-self._x(self.model.to_timeline(i,c.end)))<=12:
                    self.boundary_requested.emit(i,event.globalPosition().toPoint());return
            self._seek_at(x)

    def _seek_at(self,x):
        idx,src=self.model.at_timeline(self._time(x))
        if idx>=0:
            self.playhead=self._time(x)
            self.seek_requested.emit(idx,src)
            self.update()

    def contextMenuEvent(self,event):
        if self.scan_view or self.work_frame is not None:event.accept();return
        if 208<=event.pos().y()/self.track_scale<=242:
            self.music_context.emit(event.globalPos());event.accept();return
        idx,_=self._hit_clip(event.pos().x())
        if idx>=0:
            _,src=self.model.at_timeline(self._time(event.pos().x()))
            if 50<=event.pos().y()/self.track_scale<=74:
                for i,c in enumerate(self.model.clips[:-1]):
                    if abs(event.pos().x()-self._x(self.model.to_timeline(i,c.end)))<=10:self.boundary_requested.emit(i,event.globalPos());event.accept();return
            if 142<=event.pos().y()/self.track_scale<=203:self.audio_context.emit(idx,src,event.globalPos())
            else:self.context_requested.emit(idx,src,event.globalPos())
        event.accept()

    def wheelEvent(self,event):
        """Premiere-style timeline wheel controls.

        - Alt + wheel: zoom in/out around the mouse pointer.
        - Wheel: horizontal scroll to inspect later/earlier parts of the edit.
        - Shift + wheel: faster horizontal scroll.
        """
        window=self.window()
        scroll=getattr(window,'timeline_scroll',None)
        if scroll is None:
            super().wheelEvent(event)
            return

        delta=event.angleDelta().y() or event.angleDelta().x()
        if delta==0:
            event.ignore()
            return

        mods=event.modifiers()
        if mods & Qt.KeyboardModifier.AltModifier:
            zoom_slider=getattr(window,'zoom',None)
            if zoom_slider is None:
                event.ignore()
                return
            old_zoom=zoom_slider.value()
            new_zoom=max(zoom_slider.minimum(),min(zoom_slider.maximum(),old_zoom + (1 if delta>0 else -1)))
            if new_zoom==old_zoom:
                event.accept()
                return
            # Keep the frame under the cursor as stable as possible while zooming.
            bar=scroll.horizontalScrollBar()
            viewport=scroll.viewport().width()
            cursor_offset=event.position().x()-bar.value()
            content_x=event.position().x()
            old_width=max(1,self.width())
            anchor=self._time(content_x)
            zoom_slider.setValue(new_zoom)
            new_width=max(1,self.width())
            target=round(self._x(anchor)-cursor_offset)
            bar.setValue(max(bar.minimum(),min(bar.maximum(),target)))
            event.accept()
            return

        if mods & Qt.KeyboardModifier.ControlModifier:
            height=getattr(window,"track_height",None)
            if height is not None:height.setValue(height.value()+(10 if delta>0 else -10))
            event.accept();return

        # Default wheel behavior inside the timeline is horizontal travel, like a sequence navigator.
        bar=scroll.horizontalScrollBar()
        step=max(80,scroll.viewport().width()//7)
        if mods & Qt.KeyboardModifier.ShiftModifier:
            step=int(step*1.8)
        bar.setValue(bar.value() - (step if delta>0 else -step))
        event.accept()
