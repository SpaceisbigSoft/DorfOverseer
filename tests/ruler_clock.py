"""How long a call really held its caller up: the wall clock less the time this thread stood ready to run
while a busy machine ran something else (Linux counts it for each thread). A call that waits, for a lock, a file,
a process or a sleep, still shows in full. No test itself."""

from __future__ import annotations

import time

LIMIT_S = 0.05 if __import__("os").path.exists("/proc/thread-self/schedstat") else 0.5     # (no count of it: a wider limit)


def _queued() -> float:
    try:
        with open("/proc/thread-self/schedstat", encoding="ascii") as f:
            return int(f.read().split()[1]) / 1e9
    except (OSError, ValueError, IndexError):
        return 0.0


class Held:
    """with Held() as h: ...    then h.s, the seconds."""

    def __enter__(self):
        self._q, self._t = _queued(), time.perf_counter()
        return self

    def __exit__(self, *_exc):
        wall = time.perf_counter() - self._t
        self.s = max(0.0, wall - (_queued() - self._q))
