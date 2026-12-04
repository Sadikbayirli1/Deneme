"""Conservative non-kill editing: preserve existing order, trim quiet edges only."""
from copy import deepcopy
from math import ceil, isfinite

def enabled(settings):
    return bool(settings.get('safe_fallback', True))

def quiet_edges(clips, signals, settings):
    out=deepcopy(clips);step=250
    threshold=10**(float(settings.get('threshold',-32))/20)
    minimum=max(1000,ceil(float(settings.get('silence',.65))*1000/step)*step)
    removed=0
    for c in out:
        if c.duration<5000 or c.speed!=1 or c.event_ms>=0 or c.audio_event_ms>=0 or c.muted_ranges or c.audio_cuts or c.transition!='cut':continue
        lo=ceil(c.start/step);hi=c.end//step
        if hi<=lo or min(len(signals.motion),len(signals.audio))<hi:continue
        def quiet(i):
            m,a=signals.motion[i],signals.audio[i]
            return isfinite(m) and isfinite(a) and 0<=m<.012 and 0<=a<threshold
        if not any(not quiet(i) for i in range(lo,hi)):continue
        left=lo
        while left<hi and quiet(left):left+=1
        right=hi
        while right>left and quiet(right-1):right-=1
        budget=min(3000,c.duration//5,c.duration-3000)
        start_trim=min(budget,max(0,(left-lo)*step-500)) if (left-lo)*step>=minimum else 0
        end_trim=min(budget-start_trim,max(0,(hi-right)*step-500)) if (hi-right)*step>=minimum else 0
        c.start+=start_trim;c.end-=end_trim;removed+=start_trim+end_trim
    return out,removed
