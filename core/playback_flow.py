"""Non-destructive flow policy."""
from copy import deepcopy

def can_continue(left,right,position):
    return left.end==right.start and right.start<=position<right.end

def smooth_existing(clips, *, signals=None, events=(), settings=None):
    out=deepcopy(clips)
    for i,c in enumerate(out):
        c.speed=1.0
        if c.effect in ('flash','punch','shake','glitch'):
            c.effect=c.color_effect;c.color_effect='none'
        c.motion='none'
        adjacent=i+1<len(out) and c.end==out[i+1].start
        if adjacent or i==len(out)-1:c.transition='cut'
        elif c.transition!='cut':
            from core.flow_policy import safe_transition
            from core.auto_director import Signals
            key,ms=safe_transition(c,out[i+1],signals or Signals(),events,dict(settings or {},flow=True))
            c.transition=key
            if key!='cut':c.transition_ms=ms
        if adjacent or (i and out[i-1].end==c.start):c.audio_fade=False
    previous="cut";elapsed=0;last=-3500
    for c in out:
        elapsed+=c.timeline_duration
        if c.transition!="cut":
            if c.transition==previous or elapsed-last<3500:c.transition="cut"
            else:last=elapsed
        previous=c.transition
    return out
