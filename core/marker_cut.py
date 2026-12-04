"""Second marker OTO stage: explicit ±1s windows, no source writes."""
from collections import deque
from dataclasses import dataclass
from core.edit_model import Segment
from core.selection_policy import merge, subtract

WINDOW_MS = 1000

@dataclass(frozen=True)
class CutAction:
    kind: str
    target: int
    span: tuple[int, int] | None = None

class MarkerCutStage:
    """All cuts precede all removals. Only the finished plan is committed."""
    def __init__(self, total, marks, boundaries=()):
        self.total = int(total)
        self.marks = sorted({(t,a,b) for t,a,b in marks
                             if 0 <= t < self.total and 0 <= a < b <= 100 and b == a + 1})
        edges = [0, *sorted({x for x in boundaries if 0 < x < self.total}), self.total]
        self.windows = []
        for t, _, _ in self.marks:
            lo,hi = next((a,b) for a,b in zip(edges,edges[1:]) if a <= t < b)
            self.windows.append((max(lo,t-WINDOW_MS),min(hi,t+WINDOW_MS)))
        self.kept = merge(self.windows)
        if len(self.kept) > 1000 or any(b-a < 100 for a,b in self.kept):
            raise ValueError('Kill pencereleri model sınırını aşıyor; kurgu değiştirilmedi.')
        self.gaps = subtract([(0,self.total)],self.kept) if self.marks else []
        self.cuts = []
        self.removed = []
        self.pending = deque(CutAction('split', t) for t in sorted({x for a,b in self.windows for x in (a,b) if 0<x<self.total}))
        self.pending.extend(CutAction('remove', (a+b)//2, (a,b)) for a,b in self.gaps)
        self.action_count = len(self.pending)

    def step(self):
        if not self.pending:
            return None
        action = self.pending.popleft()
        if action.kind == 'split':
            self.cuts.append(action.target)
        else:
            self.removed.append(action.span)
        return action

    @property
    def done(self):
        return not self.pending

    def result(self):
        if not self.done:
            raise ValueError('Bölme ve çıkarma henüz tamamlanmadı.')
        if not self.marks:
            return None
        return [Segment(a,b,event_ms=next(t for t,_,_ in self.marks if a<=t<b)) for a,b in self.kept]

    def report(self):
        return [f'İşaret montajı: {len(self.marks)} doğrulanmış kill, ±1 sn, {len(self.kept)} kalan klip.',
                f'{len(self.cuts)} bölme noktası; {len(self.removed)} çıkarılan aralık. Fallback kullanılmadı.',
                'OCR tarafından işaretlenmeyen kill bulunabilir. Ölüm ve semantik görüntü analizi bu ayrı modda yapılmadı.',
                *[f'OLAY KANITI | {t} | Sayaç {a} → {b}; ±1 sn işaret penceresi korundu.' for t,a,b in self.marks],
                *[f'ARALIK DIŞARIDA | {a} | {b} | Doğrulanmış sarı işaretlerin ±1 sn penceresi dışında; gerçek kill olmadığı kesin değil.' for a,b in self.removed]]
