from dataclasses import dataclass
from itertools import count
from collections import deque

epochs = count(1)


@dataclass(frozen=True)
class PresentationEvent:
    epoch: int
    sequence: int
    kind: str
    world_time_s: float
    source_id: int = 0
    target_id: int = 0
    origin: tuple = ()
    target_pos: tuple = ()
    reason: str = ""
    realization: bool = False
    damage_source: str = ""


class Stream:
    critical = {"failed", "broken", "close", "overload", "relief"}

    def __init__(self, limit=256):
        self.epoch = next(epochs)
        self.q = deque(maxlen=limit)
        self.sequence = self.dropped = 0

    def emit(self, kind, t, **data):
        self.sequence += 1
        if len(self.q) == self.q.maxlen:
            self.dropped += 1
            for i, e in enumerate(self.q):
                if e.kind not in self.critical:
                    del self.q[i]
                    break
            else:
                if kind not in self.critical:
                    return
        self.q.append(PresentationEvent(self.epoch, self.sequence, kind, t, **data))

    def read(self, cursor=None):
        seq = cursor[1] if cursor and cursor[0] == self.epoch else 0
        batch = []
        for e in reversed(self.q):
            if e.sequence <= seq:
                break
            batch.append(e)
        return (self.epoch, self.sequence), batch[::-1]
