"""Paint actual read-only draft snapshots on the main timeline."""
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QPolygonF
from main_utils import format_time

def paint_work(view):
    f=view.work_frame;p=QPainter(view);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(view.rect(),QColor('#0d1117'));p.scale(1,view.track_scale)
    width=view.width();total=max(1,view.model.total);x=view.work_source_x
    p.setFont(QFont('Segoe UI',9));p.setPen(QColor('#8b949e'))
    p.drawText(6,17,'KAYNAK');p.drawText(6,83,'V1');p.drawText(6,150,'A1')
    p.fillRect(QRectF(64,25,width-90,23),QColor('#30363d'))
    for c in f.clips:p.fillRect(QRectF(x(c.start),25,max(1,x(c.end)-x(c.start)),23),QColor('#276749'))
    for t in view.markers:
        p.setPen(QPen(QColor('#f0883e'),2));p.drawLine(QPointF(x(t),22),QPointF(x(t),48))
    if f.span and f.phase in ('split','remove'):
        a,b=f.span;p.fillRect(QRectF(x(a),25,max(2,x(b)-x(a)),23),QColor(248,81,73,170))
    p.setPen(QColor('#8b949e'))
    for i in range(9):
        t=total*i/8;p.drawText(QPointF(x(t),20),format_time(t))
    scroll=getattr(view.window(),'timeline_scroll',None);left=scroll.horizontalScrollBar().value() if scroll else 0;visible=scroll.viewport().width() if scroll else width
    elapsed=0;scale=(width-90)/max(total,sum(c.timeline_duration for c in f.clips),1)
    def dx(t):return 64+t*scale
    for i,c in enumerate(f.clips):
        a=dx(elapsed);elapsed+=c.timeline_duration;b=dx(elapsed)
        if b<left or a>left+visible:continue
        highlighted=f.target is not None and c.start<=f.target<c.end
        selected=f.span and f.phase in ('split','remove') and f.span[0]<=c.start and c.end<=f.span[1]
        col='#803e3e' if selected else '#276749' if c.color_effect=='none' and c.effect=='none' else '#245478'
        p.setBrush(QColor(col));p.setPen(QPen(QColor('#f0883e' if highlighted else '#30363d'),2 if highlighted else 1))
        rect=QRectF(a,58,max(1,b-a-1),69);p.drawRoundedRect(rect,3,3)
        if rect.width()>70:
            p.setPen(QColor('#e6edf3'));p.save();p.setClipRect(rect)
            p.drawText(rect.adjusted(5,3,-2,-20),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,f'{i+1} · {c.duration/1000:.2f} sn')
            tags=' · '.join(v for v in (c.color_effect if c.color_effect!='none' else '',c.effect if c.effect!='none' else '',c.transition if c.transition!='cut' else '',f'{c.speed:g}×' if c.speed!=1 else '') if v)
            p.drawText(rect.adjusted(5,30,-2,0),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,tags or 'TASLAK');p.restore()
        p.fillRect(QRectF(a,137,max(1,b-a-1),45),QColor('#244c43'))
        if view.waveform:
            p.setPen(QPen(QColor('#3fb950'),1));n=max(1,min(250,int(b-a),int(1500*max(1,b-a)/max(1,width-90))+1))
            for j in range(n):
                ratio=(j+.5)/n;src=c.start+ratio*c.duration
                peak=view.waveform[min(len(view.waveform)-1,int(src/total*len(view.waveform)))];px=a+(b-a)*ratio;h=min(20,peak*20)
                p.drawLine(QPointF(px,159-h),QPointF(px,159+h))
        if c.transition!='cut':p.fillRect(QRectF(max(a,b-5),58,5,18),QColor('#d7b4ef'))
    p.setPen(QColor('#e6edf3'));p.drawText(8,207,f'TASLAK · {len(f.clips)} klip · {elapsed/1000:.2f} sn · Kaynak korunuyor')
    p.setPen(QColor('#8b949e'));p.drawText(QRectF(left+8,214,max(50,visible-16),53),int(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)|int(Qt.TextFlag.TextWordWrap),f.title+' · '+f.detail)
    view.agent_rects=[];view.active_agent_rect=None
    tile=max(42,min(110,(visible-22)/6));pos=left+8
    for key,name,color,status,active in view.agent_pointers:
        rect=QRectF(pos,282,tile-3,22);view.agent_rects.append((rect,key))
        p.setBrush(QColor('#30363d' if active else '#161b22'));p.setPen(QPen(QColor(color),2 if active else 1));p.drawRoundedRect(rect,4,4)
        p.drawText(rect,Qt.AlignmentFlag.AlignCenter,'↖ '+name+(' ✓' if status=='Tamam' else ''));pos+=tile
    if f.target is not None:
        px=x(view.work_cursor if view.work_cursor is not None else f.target);color=next((a[2] for a in view.agent_pointers if a[0]==f.agent),'#58a6ff');y=28
        p.setPen(QPen(QColor(color),2));p.drawLine(QPointF(px,24),QPointF(px,54))
        p.setBrush(QColor(color));p.setPen(QPen(QColor('#0d1117'),2));p.drawPolygon(QPolygonF([QPointF(px,y),QPointF(px,y+26),QPointF(px+7,y+19),QPointF(px+13,y+30),QPointF(px+18,y+27),QPointF(px+11,y+16),QPointF(px+23,y+16)]))
        view.active_agent_rect=(QRectF(px-5,y-5,32,39),f.agent)
    p.end()
