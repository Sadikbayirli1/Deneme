from copy import deepcopy

def suggest_transitions(clips, peaks=(), total=0, style=None, *, signals=None, events=(), settings=None):
    """Automatic joins require motion AND sound evidence; audio alone is insufficient."""
    from core.flow_policy import safe_transition, enforce
    from core.auto_director import Signals
    cfg=dict(settings or {})
    out=deepcopy(clips)
    sig=signals if signals is not None else Signals()
    for a,b in zip(out,out[1:]):
        key,ms=safe_transition(a,b,sig,events,cfg)
        a.transition=key
        if key!='cut':a.transition_ms=ms
    if out:out[-1].transition='cut'
    # Keep existing manual clip looks; only joins are being proposed here.
    previous='cut';elapsed=0;last=-3500
    for c in out:
        elapsed+=c.timeline_duration
        if c.transition!='cut':
            if c.transition==previous or elapsed-last<3500:c.transition='cut'
            else:last=elapsed
        previous=c.transition
    return out

def mute_interval(clip,a,b):
    a=max(clip.start,int(a));b=min(clip.end,int(b))
    if b<=a:return list(clip.muted_ranges)
    out=[]
    for x,y in sorted([*clip.muted_ranges,(a,b)]):
        if out and x<=out[-1][1]:out[-1][1]=max(y,out[-1][1])
        else:out.append([x,y])
    return out
