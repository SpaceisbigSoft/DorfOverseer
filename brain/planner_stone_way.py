"""A passage to stone, ore and gems in a cut-off pocket of the fort (0.111).

Fort A, 25 Dec: 24 magnetite, 9 siltstone and 7 rough jaspers in one old gallery nobody could walk to any more. The bridge
names such pockets (stock_word.pockets); with `orders_way_min` goods in one, a passage of at most 12 tiles of safe rock is
asked for (lua/ai-stone-way.lua, which refuses water, caverns, the sky, anything built or alive in or beside it).
One at a time; a pocket refused or dug to and still cut off is left for `orders_way_again_days`. Not under the alarm, nor
without a miner, nor while much digging waits. `orders_way_on` False: none.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "stone_way"
CONFIG = {"orders_way_on": True, "orders_way_min": 8, "orders_way_again_days": 112}
NEAR = 12                   # a pocket is the same one while the thing named lies within so many tiles (its group's number changes)
GAP_DAYS = 14               # one passage is dug before the next is asked for


def _tried(memory, p: dict, now: int, days: int) -> bool:
    for r in _l(_d(_d(getattr(memory, "ext", None)).get(BOOK)).get("tried")):
        if (0 <= now - (_int(_d(r).get("tick")) or 0) < days * TICKS_PER_DAY and r.get("z") == p["z"]
                and abs(r["x"] - p["x"]) <= NEAR and abs(r["y"] - p["y"]) <= NEAR):
            return True
    return False


def way_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    m, cfg = ctx.memory, ctx.cfg
    c = {k: _d(cfg).get(k, v) for k, v in CONFIG.items()}
    lb = _d(s.get("labor"))
    if (m is None or c["orders_way_on"] is False or s.get("civ_alert") is True or not _int(lb.get("miners"))
            or (_int(lb.get("dig")) or 0) >= int(_d(cfg).get("quarry_when_dig_below", 20))):
        return
    now = abs_tick(s)
    last = _int(_d(m.ext.get(BOOK)).get("dug"))
    if last is not None and 0 <= now - last < GAP_DAYS * TICKS_PER_DAY:
        return
    for p in _l(_d(s.get("stock_word")).get("pockets")):
        if not isinstance(p, dict) or any(_int(p.get(k)) is None for k in ("x", "y", "z", "n")):
            continue
        if p["n"] < c["orders_way_min"] or _tried(m, p, now, int(c["orders_way_again_days"])):
            continue
        ore, rough = _int(p.get("ore")) or 0, _int(p.get("rough")) or 0
        what = ", ".join(f"{n} {w}" for n, w in ((ore, "ore"), (rough, "rough gems"), (p["n"] - ore - rough, "other stone")) if n > 0)
        proposals.append(Proposal("stone_way", {"type": "stone_way", "x": p["x"], "y": p["y"], "z": p["z"]},
                                  f"{p['n']} boulders and gems ({what}) lie where no dwarf can walk to: dig a short way to them", 6))
        return


def record(action: dict, reply: dict, memory, now: int) -> None:
    r = _d(reply)
    if action.get("type") != "stone_way" or action.get("dry_run") or r.get("dry_run") or memory is None:
        return
    if r.get("ok") is not True and not r.get("rejected"):
        return                                          # (an error, not a no: asked again)
    book = memory.ext.setdefault(BOOK, {})
    book["tried"] = [*_l(book.get("tried")), {"x": action["x"], "y": action["y"], "z": action["z"], "tick": now}][-20:]
    if r.get("ok") is True:
        book["dug"] = now
