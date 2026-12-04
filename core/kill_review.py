"""Review observed counter decisions, not invented kills; source coordinates in ms."""
import re
from copy import deepcopy
from core.edit_model import Segment

_PATTERN=re.compile(r'^(\d+(?:\.\d+)?) sn \| (KABUL|BELİRSİZ|ATLANDI|ADAY) \| (\d+) → (\d+) \| (.+)$')

def rows(events, report, clips, settings, vertical=False):
    found={};excluded={};evidence={}
    for line in report:
        if line.startswith("OLAY KANITI | "):
            try:
                _,t,detail=line.split(" | ",2);evidence[int(t)]=detail
            except ValueError:pass
        if line.startswith("OLAY DIŞARIDA | "):
            try:
                _,t,reason=line.split(" | ",2);excluded[int(t)]=reason
            except ValueError:pass
        m=_PATTERN.match(line)
        if m:
            t=round(float(m[1])*1000);a,b=int(m[3]),int(m[4])
            found[t,a,b]=(m[2],m[5])
    for t,a,b in events:found[t,a,b]=('KABUL','Sayaç artışı doğrulandı.')
    result=[]
    for (t,a,b),(status,reason) in sorted(found.items()):
        included=any(c.start<=t<c.end for c in clips)
        if status=='KABUL':
            reason=('Doğrulandı; olay karesi montajda.' if included else
                    'Doğrulandı; Shorts süre/puan seçimi dışında veya sonradan çıkarıldı.' if vertical else
                    'Doğrulandı; yatay süre sınırı veya sonradan düzenleme nedeniyle montaj dışında.' if settings.get('horizontal_seconds') else
                    'Doğrulandı; mevcut klip düzeninde olay karesi yok.')
        if status=='KABUL' and not included and t in excluded:reason='Doğrulandı; otomatik karar: '+excluded[t]+'.'
        if status=='KABUL' and t in evidence:reason+=' '+evidence[t]
        result.append(dict(t=t,a=a,b=b,status=status,reason=reason,included=included))
    return result

def restore_window(clips,t,total,before=1.5,after=2.,confirmed=False):
    if not 0<=t<total:raise ValueError('Olay kaynak dışında.')
    lo=max(0,t-round(before*1000));hi=min(total,t+round(after*1000));parts=[(lo,hi)]
    for c in clips:
        parts=[piece for a,b in parts for piece in ((a,min(b,c.start)),(max(a,c.end),b)) if piece[1]-piece[0]>=100] if parts else []
    out=deepcopy(clips)
    for a,b in parts:
        pos=next((i for i,c in enumerate(out) if c.start>=b),len(out))
        # A changed boundary cannot keep its old overlap transition.
        if pos:out[pos-1].transition='cut'
        out.insert(pos,Segment(a,b,event_ms=t if confirmed and a<=t<b else -1))
    return out


def subtract_ranges(spans, covered):
    """Half-open source intervals, independent of timeline order."""
    from core.auto_director import _merge
    covered=_merge(covered)
    out=[]
    for a,b in _merge(spans):
        pos=a
        for x,y in covered:
            if y<=pos:continue
            if x>=b:break
            if x>pos:out.append((pos,min(x,b)))
            pos=max(pos,y)
            if pos>=b:break
        if pos<b:out.append((pos,b))
    return out


def removed_rows(clips,total,report=(),events=(),max_ms=20000):
    """Every uncovered source interval, including completely missed OCR events.
    Recorded stage reasons are evidence, not a claim that no kill occurred.
    """
    gaps=subtract_ranges([(0,total)],[(c.start,c.end) for c in clips])
    decisions=[]
    for line in report:
        if line.startswith('ARALIK DIŞARIDA | '):
            try:
                _,a,b,why=line.split(' | ',3);a,b=int(a),int(b)
                if 0<=a<b<=total:decisions.append((a,b,why))
            except (ValueError,TypeError):continue
    result=[]
    for a,b in gaps:
        edges=sorted({a,b}|{x for lo,hi,_ in decisions for x in (lo,hi) if a<x<b})
        for lo,hi in zip(edges,edges[1:]):
            # Last recorded removal wins if a range was restored then removed again.
            why=next((why for x,y,why in reversed(decisions) if x<=lo and hi<=y), 'Bu aralık mevcut kurguda yok. Eski veya manuel kesimin kesin nedeni kaydedilmemiş.')
            for x in range(lo,hi,max(100,int(max_ms))):
                y=min(hi,x+max(100,int(max_ms)))
                n=sum(x<=t<y for t,_,_ in events)
                result.append(dict(t=x+(y-x)//2,start=x,end=y,status='ARALIK',included=False,reason=why+f' Doğrulanmış olay: {n}. OCR’nin kaçırdığı bir kill bulunabilir; videoyu incele.'))
    return result


def restore_range(clips,start,end,total):
    """Restore the exact selected range without duplicating retained footage."""
    if not 0<=start<end<=total:raise ValueError('Kaynak aralığı geçersiz.')
    out=deepcopy(clips)
    for a,b in subtract_ranges([(start,end)],[(c.start,c.end) for c in clips]):
        if b-a<100:continue  # model minimum duration; don't silently change neighbouring clips
        pos=next((i for i,c in enumerate(out) if c.start>=b),len(out))
        if pos:out[pos-1].transition='cut'
        out.insert(pos,Segment(a,b))
    return out
