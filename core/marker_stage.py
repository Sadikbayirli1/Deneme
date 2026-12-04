"""Read-only counter scan presentation. Only confirmed OCR +1 events become marks."""
from collections import deque


class MarkerStage:
    def __init__(self, total):
        self.total = max(1, int(total))
        self.frontier = 0
        self.seen = set()
        self.pending = deque()
        self.marks = []
        self.complete = False
        self.paused = False

    def ingest(self, position, events):
        self.frontier = max(self.frontier, min(self.total, int(position)))
        for t, before, after in sorted(events):
            event = (int(t), int(before), int(after))
            if not (0 <= t < self.total and 0 <= before < after <= 100 and after == before + 1):
                continue
            if event not in self.seen:
                self.seen.add(event)
                self.pending.append(event)

    def finish(self, events):
        self.ingest(self.total, events)
        self.complete = True

    def step(self):
        if self.paused or not self.pending:
            return None
        event = self.pending.popleft()
        self.marks.append(event)
        return event

    @property
    def ready(self):
        return self.complete and not self.pending
