"""Conservative extra highlight retention, without promoting guesses to kills."""
from statistics import median
from core.auto_director import _merge, STEP
from core.edit_model import Segment
from copy import deepcopy


def split_at_boundaries(clips,boundaries,total):
    out=[]
    for c in clips:
        points=[c.start,*[x for x in boundaries if c.start<x<c.end],c.end]
        for a,b in zip(points,points[1:]):
            if b-a<100:continue
            p=deepcopy(c);p.start=a;p.end=b
            if b!=c.end:p.transition='cut'
            if not a<=p.event_ms<b:p.event_ms=-1;p.kill_badge=False
            if not a<=p.audio_event_ms<b:p.audio_event_ms=-1
            out.append(p)
    return out


def guard_selection(clips,signals,events,total,settings,scope=0):
    """Only for unlimited horizontal montage. Preserve unclassified action as candidates."""
    bounds=sorted(set(x for x in settings.get('source_boundaries',[]) if type(x) is int and scope<x<total))
    partitions=list(zip([scope,*bounds],[*bounds,total]))
    spans=[(max(scope,c.start),c.end) for c in clips if c.end>scope]
    times=[t for t,_,_ in events if t>=scope]; added=[];unknown=[]
    if bounds or scope:
        for a,b in partitions:
            if not any(a<=t<b for t in times):spans.append((a,b));unknown.append((a,b))
    from core.selection_policy import candidates
    for t in candidates(signals,total,settings):
        if t<scope or any(x<=t<y for x,y in spans):continue
        lo,hi=next((a,b) for a,b in partitions if a<=t<b)
        spans.append((max(lo,t-2000),min(hi,t+3500)));added.append(t)
    out=[Segment(a,b) for a,b in _merge(spans) if b-a>=100]
    return split_at_boundaries(out,bounds,total),added,unknown
