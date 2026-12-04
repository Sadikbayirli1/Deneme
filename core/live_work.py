"""Read-only visual replay of actual DirectorSession deltas, in source milliseconds.
Intermediate splits are display-only; the final frame is the exact task output.
No edit decisions, effects or source files are changed here.
"""
from copy import deepcopy
from dataclasses import dataclass, replace
from core.selection_policy import subtract, merge


@dataclass
class WorkFrame:
    agent: str
    title: str
    detail: str
    clips: list
    target: int | None = None
    span: tuple | None = None
    phase: str = 'check'


def _split(clips, t):
    out=[]
    for c in clips:
        if c.start<t<c.end:
            out.extend((replace(c,end=t,transition='cut'),replace(c,start=t)))
        else:out.append(c)
    return out


def _remove(clips,a,b):
    return [c for c in clips if not (a<=c.start and c.end<=b)]


def task_frames(before, after, record, decisions=(), signals=None, settings=None):
    """Yield one split at each boundary and one removal per actual removed range.
    A separate final frame faithfully shows reordered/merged/modified task output.
    Snapshots never share mutable state with the director or committed model.
    """
    agent=record['agent'];title=record['label'];detail=record['detail']
    old=deepcopy(before);new=deepcopy(after)
    removed=subtract(merge([(c.start,c.end) for c in old]),[(c.start,c.end) for c in new])
    if removed:
        current=old
        for a,b in removed:
            why=next((reason for x,y,reason in reversed(decisions) if x<=a and b<=y),title)
            if signals is not None:why+= " · "+removal_evidence(signals,a,b,settings or {})
            # Source coordinates remain stable as the packed draft shrinks.
            current=_split(current,a)
            yield WorkFrame(agent,title,f'Başlangıç {a/1000:.3f} sn · {why}',current,a,(a,b),'split')
            current=_split(current,b)
            yield WorkFrame(agent,title,f'Bitiş {b/1000:.3f} sn · {why}',current,b-1,(a,b),'split')
            current=_remove(current,a,b)
            yield WorkFrame(agent,title,f'Çıkarıldı {a/1000:.3f}–{b/1000:.3f} sn · {why}',current,a,(a,b),'remove')
        yield WorkFrame(agent,title,'Kalan klipler görev sonucuna göre birleştirildi · '+detail,new,new[0].start if new else None,None,'join')
        return
    # For unchanged topology, expose every actually modified clip individually.
    if [(c.start,c.end) for c in old]==[(c.start,c.end) for c in new]:
        current=list(old);changed=False
        for i,(a,b) in enumerate(zip(old,new)):
            if a==b:continue
            changed=True;current=current.copy();current[i]=b
            fields=[k for k in vars(a) if getattr(a,k)!=getattr(b,k)]
            yield WorkFrame(agent,title,f'Klip {i+1}: '+', '.join(f'{k}: {getattr(a,k)} → {getattr(b,k)}' for k in fields),current,(b.start+b.end)//2,(b.start,b.end),'change')
        if changed:return
    elif old!=new:
        target=next((c.start for i,c in enumerate(new) if i>=len(old) or c!=old[i]),new[0].start if new else None)
        yield WorkFrame(agent,title,detail,new,target,None,'join');return
    yield WorkFrame(agent,title,('Çıktı ayarı değişti · ' if record.get('option_changes') else 'Klip değişikliği yok · ')+detail,new,None,None,'check')


def action_evidence(events, signals, settings, total, clips):
    """Report actual local score (not probability of a kill or aesthetic quality)."""
    from core.selection_policy import partitions, window, event_action_score
    lines=[]
    for t,old,new in events:
        if not 0<=t<total or new!=old+1:continue
        lo,hi=next((a,b) for a,b in partitions(total,settings) if a<=t<b)
        a,b=window(t,signals,settings,lo,hi)
        score=event_action_score(signals,t,a,b)
        kept=any(c.start<=t<c.end for c in clips)
        lines.append(f'OLAY KANITI | {t} | Sayaç {old} → {new}; aksiyon puanı {score:.3f}/1 (ses + hareket, güzellik veya kill güveni değil); pencere {a/1000:.3f}–{b/1000:.3f} sn; '+('OTO taslağında olay karesi kurguda.' if kept else 'OTO taslağında olay karesi kurgu dışında.'))
    return lines


def removal_evidence(signals,a,b,settings):
    """Measured evidence, no fabricated semantic labels or implicit opt-in."""
    from core.selection_policy import STEP, QUIET_MOTION, quiet_audio_threshold
    lo=a//STEP;hi=(b+STEP-1)//STEP
    m=signals.motion[lo:hi];v=signals.audio[lo:hi]
    count=min(len(m),len(v));known=(count==hi-lo and count>0)
    if not known:return 'Tam ses/hareket ölçümü yok; olay olmadığı kesin değil.'
    quiet=sum(0<=x<QUIET_MOTION and 0<=y<quiet_audio_threshold(settings) for x,y in zip(m,v))
    return f'{quiet}/{count} örnek eş zamanlı düşük ses/hareket; kill olmadığı kesin değil.'
