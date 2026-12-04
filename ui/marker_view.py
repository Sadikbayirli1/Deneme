"""Source-time marker lane; no committed clip is ever altered here."""
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QPolygonF
from main_utils import format_time


def paint_markers(view):
    p=QPainter(view);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(view.rect(),QColor('#0d1117'));p.scale(1,view.track_scale)
    x=view.work_source_x;total=max(1,view.model.total);width=view.width()
    p.setFont(QFont('Segoe UI',10));p.setPen(QColor('#e6edf3'))
    cut=view.scan_cut
    title=('3 · İŞARETSİZ ARALIKLARI ÇIKAR' if cut and cut.removed else '2 · ±1 SN BÖLME / KAYNAK ZAMANI' if cut else '1 · KILL İŞARETLEME / KAYNAK ZAMANI')
    p.drawText(8,18,title)
    p.fillRect(QRectF(64,62,width-90,65),QColor('#161b22'))
    p.fillRect(QRectF(64,139,width-90,47),QColor('#161b22'))
    frontier=total if view.scan_done else min(total,view.scan_frontier)
    p.fillRect(QRectF(64,62,max(0,x(frontier)-64),65),QColor('#22563a'))
    p.setPen(QColor('#8b949e'));p.drawText(10,96,'V1');p.drawText(10,166,'A1')
    for i in range(9):
        t=total*i/8;px=x(t);p.setPen(QColor('#30363d'));p.drawLine(QPointF(px,55),QPointF(px,187));p.setPen(QColor('#8b949e'));p.drawText(QPointF(px,47),format_time(t))
    if view.waveform:
        p.setPen(QPen(QColor('#3fb950'),1));n=min(1600,max(1,int(width-90)))
        for j in range(n):
            peak=view.waveform[min(len(view.waveform)-1,int(j/n*len(view.waveform)))];px=x(total*j/n);h=min(20,peak*20)
            p.drawLine(QPointF(px,163-h),QPointF(px,163+h))
    if cut:
        # Keep source positions stable until every split and removal is shown.
        for a,b in cut.windows:
            p.fillRect(QRectF(x(a),62,max(1,x(b)-x(a)),65),QColor('#387b47'))
        for a,b in cut.removed:
            for y,h in ((62,65),(139,47)):
                r=QRectF(x(a),y,max(1,x(b)-x(a)),h)
                p.fillRect(r,QColor('#161b22'));p.setPen(QPen(QColor('#f85149'),1,Qt.PenStyle.DashLine));p.drawRect(r)
        for t in cut.cuts:
            p.setPen(QPen(QColor('#f0883e'),2));p.drawLine(QPointF(x(t),62),QPointF(x(t),186))
    p.setFont(QFont('Segoe UI',9));last=-1000
    for i,(t,before,after) in enumerate(view.scan_marks,1):
        px=x(t);p.setPen(QPen(QColor('#f5d547'),2));p.drawLine(QPointF(px,56),QPointF(px,127));p.setBrush(QColor('#f5d547'));p.drawEllipse(QPointF(px,57),5,5)
        if px-last>39:p.drawText(QPointF(px+5,76),str(after));last=px
    if not view.scan_done:
        px=x(view.work_cursor if view.work_cursor is not None else (view.scan_position or 0));y=89;p.setPen(QPen(QColor('#0d1117'),2));p.setBrush(QColor('#f5d547'))
        p.drawPolygon(QPolygonF([QPointF(px,y),QPointF(px,y+26),QPointF(px+7,y+19),QPointF(px+13,y+30),QPointF(px+18,y+27),QPointF(px+11,y+16),QPointF(px+23,y+16)]))
    p.setPen(QColor('#e6edf3'));p.drawText(8,212,f'{len(view.scan_marks)} doğrulanmış artış · '+(f'{len(cut.cuts)} bölme / {len(cut.removed)} çıkarma · Canlı taslak' if cut else 'Kaynak ve klipler değişmedi'))
    p.setPen(QColor('#8b949e'));p.drawText(8,235,'Turuncu: bölme · Kırmızı: çıkarılan · Yeşil: korunan ±1 sn' if cut else 'Sarı nokta: doğrulanmış +1 · Tamamlanınca noktaya tıkla ve kaynakta izle.')
    if not view.scan_done:p.drawText(8,257,'Tek imleç · Önce böl, sonra çıkar; kaynak dosya değişmez.' if cut else 'Tek imleç · OCR taraması ilerledikçe işaretler eklenir.')
    p.end()
