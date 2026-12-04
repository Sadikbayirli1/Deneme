"""Conservative source-time selection. Evidence is not a semantic kill classifier."""
from bisect import bisect_left, bisect_right
from math import isfinite
from statistics import median

STEP = 250
QUIET_MOTION = .018
QUIET_EDGE_MS = 250
MIN_QUIET_MS = 2000
MIN_REMOVAL_MS = 1000


def quiet_audio_threshold(settings):
    return min(.025, 10 ** (float(settings.get('threshold', -32)) / 20))


def merge(spans):
    out = []
    for a,b in sorted(spans):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b,out[-1][1]))
        else:
            out.append((a,b))
    return out


def subtract(spans, blocked):
    out = list(spans)
    for x,y in merge(blocked):
        next_spans = []
        for a,b in out:
            if y <= a or x >= b:
                next_spans.append((a,b))
            else:
                if a < x: next_spans.append((a,x))
                if y < b: next_spans.append((y,b))
        out = next_spans
    return out


def partitions(total, settings):
    boundaries = [*settings.get('source_boundaries', []), settings.get('scope_start', 0)]
    points = [0, *sorted({x for x in boundaries if type(x) is int and 0 < x < total}), total]
    return list(zip(points, points[1:]))


def candidates(signals, total, settings):
    """Fresh explicit opt-in; old 'strict_kills' and 'protect_candidates' cannot opt in."""
    if settings.get('use_candidates') is not True:
        return []
    m,a = signals.motion,signals.audio
    if not m or not a:
        return []
    mt=max(.12, median(m)*1.8); at=max(.30,median(a)*1.8)
    require_template = bool(signals.sound_hits or getattr(signals,'sound_templates_available',False))
    result=[]
    for i,(mv,av) in enumerate(zip(m,a)):
        t=i*STEP
        if t>=total:break
        if not (isfinite(mv) and isfinite(av) and mv>=mt and av>=at):continue
        if any(x<=t<y for x,y in signals.death_ranges):continue
        if require_template and not any(abs(t-h)<=350 and score>=.88 for h,score in signals.sound_hits):continue
        if result and t-result[-1]<2000:continue
        result.append(t)
    return result


def window(t, signals, settings, lo, hi, vertical=False):
    before=max(350,round(float(settings.get('before',2.5))*1000))
    after=max(350,round(float(settings.get('after',3.5))*1000))
    a=max(lo,t-before); b=min(hi,t+after)
    # Include preceding loud attack, even if the configured lead was shorter.
    start=max(lo,t-before-2000); stop=min(t,a+250)
    for i in range((start+STEP-1)//STEP,min(len(signals.audio),(stop+STEP-1)//STEP)):
        if signals.audio[i]>=.22:
            a=min(a,max(lo,i*STEP-250));break
    return a,b


def quiet_ranges(signals, lo, hi, settings, protected):
    """Only complete simultaneous low-signal bins; retain longer shoulders near strong attacks."""
    if not signals.audio or not signals.motion:return []
    quiet=quiet_audio_threshold(settings)
    minimum=max(MIN_QUIET_MS,round(float(settings.get('silence',.65))*1000))
    start=None;out=[]
    def close(end):
        if start is not None and end-start>=minimum:
            def shoulder(i):
                if 0 <= i < min(len(signals.motion),len(signals.audio)):
                    if signals.motion[i]>=.12 or signals.audio[i]>=.22:
                        return 750  # retain the tail/lead of strong action
                return QUIET_EDGE_MS
            a=start if start==lo else start+shoulder(start//STEP-1)
            b=end if end==hi else end-shoulder(end//STEP)
            if b-a>=MIN_REMOVAL_MS:out.append((a,b))
    for i in range((lo+STEP-1)//STEP,min(hi//STEP,len(signals.audio),len(signals.motion))):
        m,a=signals.motion[i],signals.audio[i];t=i*STEP
        if isfinite(m) and isfinite(a) and 0<=m<QUIET_MOTION and 0<=a<quiet:
            if start is None:start=t
        else:
            close(t);start=None
    close(min(hi//STEP,len(signals.audio),len(signals.motion))*STEP)
    return [(a,b) for a,b in subtract(out,protected) if b-a>=MIN_REMOVAL_MS]


def can_trim(signals, start, end, settings, protected):
    """A refinement may only remove fully observed quiet bins outside all event windows."""
    if end<=start or any(start<b and end>a for a,b in protected):return False
    lo=start//STEP;hi=(end+STEP-1)//STEP
    if lo<0 or hi>min(len(signals.motion),len(signals.audio)):return False
    quiet=quiet_audio_threshold(settings)
    return all(0<=m<QUIET_MOTION and 0<=a<quiet for m,a in zip(signals.motion[lo:hi],signals.audio[lo:hi]))


def event_action_score(signals, t, lo, hi):
    """Local joint activity score; not semantic kill confidence."""
    start=max(lo,t-1500);end=min(hi,t+1000)
    first=(start+STEP-1)//STEP
    last=min(end//STEP,len(signals.motion),len(signals.audio))
    samples=[]
    for i in range(first,last):
        m,a=signals.motion[i],signals.audio[i]
        if not (isfinite(m) and isfinite(a) and m>=0 and a>=0):
            continue
        samples.append(min(1.,m/.20,a/.40))
    expected=max(1,(end//STEP)-first)
    return round(.8*sum(samples)/expected+.2*max(samples,default=0.),6)


def short_selection(event_windows, confirmed, signals, budget):
    """Whole verified windows first; never partially select another kill's guard.

    Rank by local joint activity, deterministic earlier-time tie breaks.
    Windows touching a different verified kill's guard include its full window.
    """
    confirmed=set(confirmed)
    verified=sorted((t,a,b) for t,a,b in event_windows if t in confirmed)
    times=[t for t,_,_ in verified]
    def closed(spans):
        spans=merge(spans)
        while True:
            if sum(y-x for x,y in spans)>budget:return None
            additions=[]
            for x,y in spans:
                first=bisect_right(times,x-350)
                last=bisect_left(times,y+350)
                additions.extend((a,b) for t,a,b in verified[first:last]
                                 if x<min(b,t+350) and y>max(a,t-350))
            expanded=merge(spans+additions)
            if expanded==spans:return spans
            spans=expanded
    def rank(item):
        t,a,b=item
        return (t in confirmed,event_action_score(signals,t,a,b),-t)
    chosen=[]
    for t,a,b in sorted(event_windows,key=rank,reverse=True):
        if any(x<=a and b<=y for x,y in chosen):continue
        trial=closed(chosen+[(a,b)])
        if trial is not None:chosen=trial
    return chosen
