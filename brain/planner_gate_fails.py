"""(0.109.2) The refusals of an entrance's own works, kept with the entrance.

Memory.gate_failures (and its dates, gate_failure_ticks, and the doubled waits,
repeat_book "retry_fails") are keyed by the entrance's spot "x,y,z": the gate's
own, "traps:", "gatehouse:" and "cut:". The spot is the first tile of the opening,
and that tile moves: walls go up, and since 0.105.148 the scan names the lowest z, y, x
of an opening where it named the first one walked to. A key on the old tile was
read by nothing any more (each reader asks for the exact spot): the refused
work was asked again at once with its wait begun anew, and the key stayed in the
save for good.

rekey(): once the entrances are scanned, a key no entrance has, beside exactly one
entrance (3 tiles, the same level), goes to that entrance's spot (dropped when
that has its own); any key FORGET_DAYS old is dropped. A refusal over water is
for that tile only (planner_gates._near_spot) and is not moved. "wings:" (the
gatehouse's spot) and "lever:" keys only age.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY
from planner_retry_wait import RETRY_BOOK, RETRY_FORGET_DAYS

__all__ = ["rekey", "FORGET_DAYS"]

FORGET_DAYS = RETRY_FORGET_DAYS
PREFIXES = ("traps:", "gatehouse:", "cut:")
NEAR = 3


def _split(key: str):
    """(prefix, (x, y, z)) of an entrance's key, else None."""
    pre = next((p for p in PREFIXES if key.startswith(p)), "")
    try:
        x, y, z = (int(v) for v in key[len(pre):].split(","))
    except ValueError:
        return None
    return pre, (x, y, z)


def rekey(s: dict, memory, now: int) -> int:
    """How many keys were moved or dropped."""
    fails, ticks = getattr(memory, "gate_failures", None), getattr(memory, "gate_failure_ticks", None)
    if not isinstance(fails, dict) or not isinstance(ticks, dict) or not isinstance(now, int):
        return 0
    spots = [(e.get("x"), e.get("y"), e.get("z")) for e in _l(_d(s.get("entrances")).get("entrances"))
             if isinstance(e, dict) and all(isinstance(e.get(k), int) for k in "xyz")]
    waits = _d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK))
    n = 0
    for key in list(fails):
        at = ticks.get(key)
        if isinstance(at, int) and now - at >= FORGET_DAYS * TICKS_PER_DAY:
            new = None
        else:
            got = _split(str(key))
            if not got or got[1] in spots or "liquid" in str(fails[key]):
                continue
            pre, (x, y, z) = got
            near = [q for q in spots if q[2] == z and abs(q[0] - x) <= NEAR and abs(q[1] - y) <= NEAR]
            if len(near) != 1:
                continue
            new = pre + ",".join(str(v) for v in near[0])
        for book in (fails, ticks, waits):
            if key in book:
                v = book.pop(key)
                if new is not None and book.get(new) is None:
                    book[new] = v
        n += 1
    return n
