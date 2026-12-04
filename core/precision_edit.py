"""Conservative local cut analysis and rendered-timeline coordinate mapping."""
from bisect import bisect_right
from statistics import median
from copy import deepcopy


def refine_boundaries(clips, signals, events, before_ms=1500, after_ms=2000):
    """Trim only inside confirmed windows, at quieter local edit points.

    Do not create extra clips, invent events or add footage outside chosen windows.
    Preserve at least 1 s around every event (or the user's shorter chosen margin).
    """
    result=deepcopy(clips);changes=[]
    if not signals.motion or not signals.audio:return result,changes
    floor_before=min(1000,before_ms);floor_after=min(1000,after_ms)
    def activity(t):
        return .65*signals.mean('motion',max(0,t-250),t+250)+.35*signals.mean('audio',max(0,t-250),t+250)
    for c in result:
        ts=[t for t in events if c.start<=t<c.end]
        if not ts:continue
        old=(c.start,c.end);a,b=old
        # A cut in the middle of loud/high-motion action is worse than a slightly longer lead.
        for side,edge,limit in [('start',a,min(a+500,ts[0]-floor_before)),('end',b,max(b-500,ts[-1]+floor_after))]:
            if side=='start':choices=range(edge+125,limit+1,125)
            else:choices=range(edge-125,limit-1,-125)
            base=activity(edge);candidates=[(activity(t),abs(t-edge),t) for t in choices]
            if not candidates or base<.045:continue
            score,_,t=min(candidates)
            if score<=base*.65 and base-score>=.025:
                if side=='start':c.start=t
                else:c.end=t
        if (c.start,c.end)!=old:changes.append((old,(c.start,c.end)))
    return result,changes


def boundary_activity(signals,t):
    return (signals.peak('motion',max(0,t-250),t+250),signals.peak('audio',max(0,t-250),t+250))


def quiet_gap_guard(signals,a,b):
    """True only when an entire transition overlap is quiet enough."""
    if not signals.motion or not signals.audio:return True
    ma,aa=boundary_activity(signals,a.end-1);mb,ab=boundary_activity(signals,b.start)
    return max(ma,mb)<=.085 and max(aa,ab)<=.23


class PreviewMap:
    """UI uses a non-overlapped edit ruler; rendered MP4 overlaps transitions.
    Use frame-rounded durations matching single_pass.py and map overlap to its nearer side.
    """
    def __init__(self,clips,fps):
        self.items=[];self.edit_starts=[];self.render_starts=[];edit=0;render=0
        f=max(1,min(60,float(fps)));self.frame_ms=1000/f
        for i,c in enumerate(clips):
            n=max(1,round(c.timeline_duration*f/1000));overlap=0
            if i+1<len(clips) and c.transition!='cut':
                nxt=max(1,round(clips[i+1].timeline_duration*f/1000));overlap=max(0,min(max(1,round(c.transition_ms*f/1000)),n-1,nxt-1))
            self.items.append((edit,c.timeline_duration,render,n,overlap));self.edit_starts.append(edit);self.render_starts.append(render)
            edit+=c.timeline_duration;render+=n-overlap
        self.edit_total=edit;self.render_total=round(render*self.frame_ms)
    def to_render(self,t):
        if not self.items:return 0
        t=max(0,min(self.edit_total,t));i=max(0,bisect_right(self.edit_starts,t)-1);e,d,r,n,_=self.items[i]
        return max(0,min(self.render_total,round((r+(t-e)/max(1,d)*n)*self.frame_ms)))
    def to_edit(self,t):
        if not self.items:return 0
        t=max(0,min(self.render_total,t));f=t/self.frame_ms;i=max(0,bisect_right(self.render_starts,f)-1)
        if i and f<self.items[i][2]+self.items[i-1][4]/2:i-=1
        e,d,r,n,_=self.items[i]
        return max(0,min(self.edit_total,round(e+max(0,min(1,(f-r)/n))*d)))
