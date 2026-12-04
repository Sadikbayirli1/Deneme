"""Non-destructive, time-based clip editing model (milliseconds)."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from copy import deepcopy

from effects import EFFECTS, TRANSITIONS
VALID_EFFECTS = set(EFFECTS)
VALID_TRANSITIONS = set(TRANSITIONS)
VALID_MOTIONS = {'none','zoom_in','zoom_out'}

@dataclass
class Segment:
    start: int
    end: int
    effect: str = 'none'
    transition: str = 'cut'
    transition_ms: int = 400
    speed: float = 1.0
    motion: str = 'none'
    kill_badge: bool = False
    muted_ranges: list = None
    audio_fade: bool = False
    audio_cuts: list = None
    event_ms: int = -1
    audio_event_ms: int = -1
    crop_x: float = .5
    color_effect: str = 'none' 

    def __post_init__(self):
        if self.muted_ranges is None: self.muted_ranges=[]
        if self.audio_cuts is None:self.audio_cuts=[]

    @property
    def duration(self) -> int:
        return self.end - self.start

    @property
    def timeline_duration(self) -> int:
        return round(self.duration / self.speed)

    def validate(self, source_ms: int | None = None):
        if type(self.start) is not int or type(self.end) is not int or self.start < 0 or self.duration < 100:
            raise ValueError('Klip başlangıç/bitiş aralığı hatalı (en az 0,1 sn).')
        if source_ms is not None and self.end > source_ms + 250:
            raise ValueError('Klip video süresini aşıyor.')
        if self.effect not in VALID_EFFECTS or self.transition not in VALID_TRANSITIONS:
            raise ValueError('Klip efekti veya geçiş türü tanınmıyor.')
        if self.motion not in VALID_MOTIONS or not 0.25 <= float(self.speed) <= 4:
            raise ValueError('Hareket veya hız geçersiz.')
        if type(self.transition_ms) is not int or not 150 <= self.transition_ms <= 2000:
            raise ValueError('Geçiş süresi 0,15–2 saniye olmalı.')
        if not isinstance(self.muted_ranges,list) or any(not isinstance(r,(list,tuple)) or len(r)!=2 or any(type(x) is not int for x in r) or r[0]<0 or r[1]<=r[0] for r in self.muted_ranges): raise ValueError("Ses aralığı geçersiz.")
        if not isinstance(self.audio_cuts,list) or any(type(x) is not int or x<0 for x in self.audio_cuts):raise ValueError("Ses kesim noktası geçersiz.")
        if any(type(v) is not int or v < -1 for v in (self.event_ms,self.audio_event_ms)):raise ValueError('Olay zamanı geçersiz.')
        if not 0<=self.crop_x<=1 or self.color_effect not in VALID_EFFECTS:raise ValueError('Kadraj veya renk geçersiz.')
        return self


class EditModel:
    def __init__(self):
        self.total = 0
        self.clips: list[Segment] = []
        self.selected = -1
        self._undo: list[dict] = []
        self._redo: list[dict] = []

    def load(self, total: int):
        self.total = max(0, int(total))
        self.clips = [Segment(0,self.total)] if self.total >= 100 else []
        self.selected = 0 if self.clips else -1
        self._undo.clear(); self._redo.clear()

    def to_dict(self):
        return {'version':1,'total':self.total,'duration_ms':self.total,'clips':[asdict(c) for c in self.clips], 'selected':self.selected}

    def snapshot(self):
        return deepcopy(self.to_dict())

    def restore(self, data, total: int | None = None):
        if not isinstance(data, dict) or not isinstance(data.get('clips'), list):
            raise ValueError('Proje klip bilgisi bozuk.')
        if len(data['clips']) > 1000:
            raise ValueError('En fazla 1000 klip destekleniyor.')
        new_total = self.total if total is None else int(total)
        clips = [Segment(**raw).validate(new_total or None) for raw in data['clips']]
        self.total = new_total
        self.clips = clips
        self.selected = max(-1, min(int(data.get('selected',0)),len(clips)-1))
        self._undo.clear(); self._redo.clear()

    def _change(self, clips, selected=None):
        if len(clips)>1000: raise ValueError('En fazla 1000 klip desteklenir.')
        for c in clips: c.validate(self.total or None)
        if [asdict(c) for c in clips] == [asdict(c) for c in self.clips]: return False
        self._undo.append(self.snapshot())
        self._undo = self._undo[-80:]
        self._redo.clear()
        self.clips = deepcopy(clips)
        self.selected = max(-1,min(self.selected if selected is None else selected,len(clips)-1))
        return True

    def undo(self):
        if not self._undo: return False
        self._redo.append(self.snapshot())
        data = self._undo.pop()
        self.clips=[Segment(**d) for d in data['clips']];self.selected=data['selected']
        return True

    def redo(self):
        if not self._redo:return False
        self._undo.append(self.snapshot())
        data=self._redo.pop()
        self.clips=[Segment(**d) for d in data['clips']];self.selected=data['selected']
        return True

    def split(self, index:int, source_ms:int):
        if not 0<=index<len(self.clips):return False
        c=self.clips[index]
        if source_ms <= c.start+99 or source_ms >= c.end-99:return False
        a=deepcopy(c); a.end=int(source_ms);a.transition='cut'
        b=deepcopy(c);b.start=int(source_ms)
        for part in (a,b):
            if not part.start<=part.event_ms<part.end:part.event_ms=-1;part.kill_badge=False
            if not part.start<=part.audio_event_ms<part.end:part.audio_event_ms=-1
        nxt=self.clips.copy();nxt[index:index+1]=[a,b]
        return self._change(nxt,index+1)

    def delete(self,index:int):
        if not 0<=index<len(self.clips):return False
        nxt=self.clips.copy();nxt.pop(index)
        return self._change(nxt,min(index,len(nxt)-1))

    def reorder(self,index:int,target:int):
        if not (0<=index<len(self.clips) and 0<=target<len(self.clips)):return False
        nxt=self.clips.copy();nxt.insert(target,nxt.pop(index))
        return self._change(nxt,target)

    def trim(self,index:int,start:int,end:int):
        if not 0<=index<len(self.clips):return False
        nxt=deepcopy(self.clips);nxt[index].start=int(start);nxt[index].end=int(end)
        return self._change(nxt,index)

    def modify(self,index:int,**values):
        if not 0<=index<len(self.clips):return False
        nxt=deepcopy(self.clips)
        for key,value in values.items():
            if not hasattr(nxt[index],key) or key in {'duration','timeline_duration'}:
                raise ValueError('Bilinmeyen klip ayarı: '+key)
            setattr(nxt[index],key,value)
        return self._change(nxt,index)

    def remove_range(self,start:int,end:int):
        """Delete on the EDITED timeline, respecting clip order and speed."""
        if not (0 <= start < end <= self.timeline_total) or end-start<100:
            raise ValueError('Montaj aralığı geçersiz (en az 0,1 saniye).')
        nxt=[];offset=0
        for c in self.clips:
            length=c.timeline_duration
            lo=max(0,start-offset)
            hi=min(length,end-offset)
            if lo >= hi:
                nxt.append(deepcopy(c))
            else:
                if lo>=100:
                    a=deepcopy(c);a.end=c.start+round(lo*c.speed)
                    a.transition='cut'
                    if a.duration>=100:nxt.append(a)
                if length-hi>=100:
                    b=deepcopy(c);b.start=c.start+round(hi*c.speed)
                    if b.duration>=100:nxt.append(b)
            offset+=length
        return self._change(nxt,min(self.selected,len(nxt)-1))

    @property
    def timeline_total(self):
        return sum(c.timeline_duration for c in self.clips)

    def at_timeline(self, timeline_ms:int):
        pos=0
        for i,c in enumerate(self.clips):
            length=c.timeline_duration
            if timeline_ms < pos+length or i==len(self.clips)-1:
                elapsed=max(0,min(length,timeline_ms-pos))
                return i,max(c.start,min(c.end,c.start+round(elapsed*c.speed)))
            pos+=length
        return -1,0

    def to_timeline(self,index:int,source_ms:int):
        return sum(c.timeline_duration for c in self.clips[:index])+round((source_ms-self.clips[index].start)/self.clips[index].speed)
