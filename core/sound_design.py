"""Original synthesized sound effects; no external copyrighted audio required."""
from array import array
from pathlib import Path
import math, random, wave, sys

RATE=16000

def synth(kind):
    rng=random.Random(27+sum(map(ord,kind)))
    duration={'impact':.28,'whoosh':.32,'kill':.22}.get(kind,.22)
    out=array('h');phase=0
    for i in range(round(RATE*duration)):
        t=i/RATE;f=t/duration
        if kind=='whoosh':
            phase+=2*math.pi*(220+1400*f)/RATE
            value=(.6*rng.uniform(-1,1)+.4*math.sin(phase))*math.sin(math.pi*f)**2
        elif kind=='impact':
            phase+=2*math.pi*(100-55*f)/RATE
            value=(.85*math.sin(phase)+.15*rng.uniform(-1,1))*math.exp(-8*f)
        else:
            phase+=2*math.pi*(740+420*f)/RATE
            value=(.7*math.sin(phase)+.2*math.sin(2*phase))*math.exp(-5*f)
        envelope=min(1,t/.008,(duration-t)/.012)
        out.append(round(18000*value*max(0,envelope)))
    return out

def cue_points(clips):
    """Timeline times account for speed and overlapping transitions."""
    cues=[];elapsed=0;last=-10000
    for i,c in enumerate(clips):
        event=getattr(c,'event_ms',-1)
        if c.start<=event<c.end and elapsed+(event-c.start)/c.speed-last>=900:
            last=round(elapsed+(event-c.start)/c.speed);cues.append((last,'impact' if c.effect=='punch' else 'kill'))
        candidate=getattr(c,'audio_event_ms',-1)
        if c.start<=candidate<c.end and elapsed+(candidate-c.start)/c.speed-last>=900:
            last=round(elapsed+(candidate-c.start)/c.speed);cues.append((last,'impact'))
        overlap=c.transition_ms if i<len(clips)-1 and c.transition!='cut' else 0
        elapsed+=c.timeline_duration-overlap
        if overlap and c.transition not in ('fade','dissolve','fadeblack') and elapsed-last>=900:
            cues.append((elapsed,'whoosh'));last=elapsed
    return cues

def load_effect(kind):
    # Optional user-owned override, mono 16-bit PCM at 16 kHz, at most 2 seconds.
    p=Path.home()/'SBEditor'/'sfx'/(kind+'.wav')
    if p.is_file():
        try:
            with wave.open(str(p),'rb') as f:
                if f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==RATE:
                    out=array('h');out.frombytes(f.readframes(RATE*2))
                    if sys.byteorder!='little':out.byteswap()
                    if out:return out
        except (OSError,wave.Error,EOFError):pass
    return synth(kind)

def render_cues(path,cues,duration_ms):
    count=max(1,round(duration_ms*RATE/1000));track=array('h',[0])*count
    for t,kind in cues:
        effect=load_effect(kind);start=max(0,round(t*RATE/1000))
        for i,v in enumerate(effect[:max(0,count-start)]):track[start+i]=max(-32768,min(32767,track[start+i]+v))
    if sys.byteorder!='little':track.byteswap()
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(RATE);f.writeframes(track.tobytes())
    return Path(path)
