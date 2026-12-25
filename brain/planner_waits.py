"""(0.110 3.10) The rules that never acted in the night runs of 24 Dec 2026 (207 of 526), and what each waits for.

WAITS[rule] = (why, what it waits for, the test that wakes it): `why` is one of
  occasion   the danger or lack it is for did not come
  settled    all is as it wants already (a mode message, a labour everybody has)
  gated      another step must come first (a cavern way, a finished waterwork, an engine)
  character  another preset's: all four forts were War-hold
  map        this site can't have it
  off        its switch is off
  shadowed   another rule gets there first
  held       proposed, and held by the cycle's limits
  dead       can't come true in an unattended fort with this bridge: kept for an older bridge or for the player
The test is tests/test_<name>.py, seen to make the brain propose the rule (every file run with Proposal recorded,
25 Dec); "" where no test does yet: UNTESTED names those, tests/test_110_idle_waits.py lets the list only shrink.

OCCASION: for dangers a report shows plainly, whether the occasion is there. watch_rule says so when one stands
for days and its rule asks nothing: a rule gone silent is found in the first night, not by a count years later."""

from __future__ import annotations

from digest import _d, _l
from util import is_int, is_num

DAY = 1200
SILENT_DAYS = 3


def _n(v) -> int:
    return v if is_int(v) else 0


def _reach(s) -> int:
    return _n(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"))


def _fire(s, cfg):
    f = _d(_d(s.get("threats")).get("fire"))
    return _n(f.get("fires")) > 0 and any(is_num(_d(x).get("near")) and x["near"] <= cfg.get("fire_guard_near", 40)
                                          for x in _l(f.get("spots")))


def _raising(s, cfg):
    u = _d(_d(s.get("threats")).get("undead"))
    return (bool(u.get("reanimating")) and _n(u.get("surface_corpses")) >= cfg.get("reanimate_corpses", 5)
            and not _n(u.get("undead")) and not _reach(s))


def _caught(s, cfg):
    p = _d(_d(s.get("threats")).get("prisoners"))
    return _n(p.get("caged")) > 0 and not p.get("cage_rooms")


def _dogs(s, cfg):
    return _n(_d(_d(_d(s.get("society")).get("animals")).get("gate")).get("free")) > 0 and not _reach(s)


def _tombs_shut(s, cfg):
    d = _d(s.get("dead"))
    return _n(d.get("unburied")) > 0 and _n(d.get("free_tombs_no_citizens")) > 0


def _walled_in(s, cfg):
    for c in _l(_d(_d(s.get("env_hazards")).get("cave_ins")).get("list")):
        c = _d(c)
        if _n(c.get("ago")) >= 2 * DAY and any(is_int(_d(t).get("x")) for t in _l(c.get("trapped"))) and not _reach(s):
            return True
    return False


OCCASION = {"fire_guard": _fire, "reanimation": _raising, "prisoners": _caught, "gate_dogs": _dogs, "burial": _tombs_shut,
            "cave_in_dig_out": _walled_in}


def watch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The occasions that stand while their rule is silent (memory.ext["idle"]["since"]: rule -> tick)."""
    if not ctx.cfg.get("idle_waits_on", True):
        return
    book = ctx.memory.ext.setdefault("idle", {}).setdefault("since", {})
    asked = {p.rule for p in proposals}
    for rule, there in OCCASION.items():
        try:
            yes = there(s, ctx.cfg)
        except Exception:  # noqa: BLE001  (an odd report: no word on it)
            yes = False
        fired = _d(getattr(ctx.memory, "last_fired", None)).get(rule)
        if not yes or rule in asked:
            book.pop(rule, None)
            continue
        at = book.get(rule)
        if not is_int(at) or at > ctx.now:
            at = ctx.now
        if is_int(fired) and at < fired <= ctx.now:
            at = fired
        book[rule] = at
        days = (ctx.now - at) // DAY
        rest = 2 * _n(ctx.cfg.get(f"{rule}_cooldown_ticks")) // DAY
        if days >= max(SILENT_DAYS, rest):
            notes.append(f"rule {rule} is silent though what it waits for has been there {days} days "
                         f"({WAITS.get(rule, ('', '?', ''))[1]})")


WAITS: dict[str, tuple] = {}
UNTESTED: set = set()
