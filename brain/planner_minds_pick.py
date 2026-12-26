"""(0.118 minds) The very unhappy dig: what truly takes stress off a dwarf, by DF's own sums.

The seventh and eighth games keep each week's movers with DF's total_distress_gain and total_eustress_gain (492 rows of
lua/ai-minds-moves.lua; their difference is the stress to the unit, but for what he came with):

  * a bad memory of his first year that comes back costs 100 times its strength over divider, at once: 5,000 for a death
    seen, a wound or a trauma of 50 (16 of the 18 weeks with one), every two or three weeks. In the weeks read, older ones cost far less;
  * an ordinary life eases 100 to 160 a day. Of B's eight worst five had felt nothing bad for 200 to 670 days: they are not
    kept unhappy, they were left with 23,000 to 50,000 after one fight, and that takes most of a year;
  * a job done satisfies ("at work"), and one soon after another counts three points more each time, up to 100: 6.25 stress
    a point. Thirty in a row are 10,000, each further one 625. That sum with the ordinary life fits 8 of the 10 weeks read at
    27 points and more; the other two eased more. Only digging, tile after tile, makes such rows: 27 points and more in 13 of 25 weeks of the digging crew
    (lua/ai-feat-dig_crew.lua), in 4 of 84 of everybody else's.
    Two of a founding's seven after the same fight: the miner 41,560 to under 0 in 200 days, five returns of the memory
    counted; the leader who did not dig 12,000 to 34,000. Fort 7ef3's leader: 6,000 to 44,000.
  Not proven: that one who is no miner by trade makes such rows. The trial of each (28 days) says it.

So the crew, which digs and does nothing else, gives half of its places, two at most, to the very unhappy, the worst first
(`pick`). He whom 28 days of it did not help by 2,000 goes back to his own work and is not asked again for a season.
"""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on
from util import int_or_none as _int

__all__ = ["menders", "seats", "candidates", "pick"]

DAY = 1200
JUDGE, STEP, REST = 28, 2000, 84


def _crew(s: dict) -> dict:
    """The section dig_crew of a bridge that knows menders ({} otherwise)."""
    c = _d(s.get("dig_crew"))
    return c if c.get("mends") is True and not c.get("error") and "dig_crew" not in _d(s.get("_errors")) else {}


def menders(s: dict) -> list:
    return [r for r in _l(_crew(s).get("mend")) if isinstance(r, dict) and _int(r.get("id")) is not None]


def seats(s: dict, cfg: dict) -> int:
    """Half of the crew, so many at most; none in a crew of one (a young fort's only digger)."""
    size = _int(_crew(s).get("size")) or 0
    return min(int(cfg.get("health_pick_max", 2)), size // 2)


def candidates(s: dict, memory, cfg: dict, now: int) -> list:
    """The very unhappy who could dig, the heaviest first. (A doctor keeps his labours at the sick there.)"""
    from planner_minds import quiet_rows
    book = _d(_d(_d(getattr(memory, "ext", None)).get("health")).get("pick"))
    rows = []
    for x in quiet_rows(s, cfg):
        t = _int(_d(book.get("rest")).get(str(x["id"])))
        if _int(x.get("stress_now")) is not None and not (t is not None and 0 <= now - t < REST * DAY):
            rows.append(x)
    return sorted(rows, key=lambda x: (-x["stress_now"], x["id"]))


def pick(s: dict, memory, cfg: dict, now: int, proposals: list) -> None:
    crew = _crew(s)
    if not crew:
        return
    from planner_core import Proposal, _refused_wait
    here = menders(s)
    if not health_on(cfg, "health_pick_on"):
        if here:
            proposals.append(Proposal("minds_pick", {"type": "dig_crew", "mend_end": here[0]["id"]}, "health_pick_on is off: back to their own work", 3))
        return
    for r in here:
        was, is_, days = _int(r.get("was")), _int(r.get("stress")), _int(r.get("days"))
        if None not in (was, is_, days) and days >= JUDGE and (was - is_) * JUDGE < STEP * days:
            proposals.append(Proposal("minds_pick", {"type": "dig_crew", "mend_end": r["id"]},
                                      f"{r.get('name') or r['id']}: {days} days of digging changed their stress from {was} to {is_}: "
                                      "back to their own work", 3))
            return
    if "needs" in _d(s.get("_errors")) or s.get("civ_alert") is not False or len(here) >= seats(s, cfg) or not (_int(crew.get("waiting")) or 0):
        return                                   # (nothing to dig: nothing to mend by)
    if any(_d(p.action).get("type") == "dig_crew" for p in proposals):
        return                                   # (its size changes first)
    held = {r["id"] for r in here}
    for x in candidates(s, memory, cfg, now):
        if x["id"] in held:
            continue
        p = Proposal("minds_pick", {"type": "dig_crew", "mend": x["id"]},
                     f"{x.get('name') or x['id']} is {str(x.get('stress')).replace('_', ' ')} (stress {x['stress_now']}): a place in the "
                     "digging crew. One finished job after another is what eases stress most, and only digging gives such rows", 3)
        if _refused_wait(memory, p, now) is None:
            proposals.append(p)
            return


def record(a: dict, memory, now: int) -> None:
    """An answer that was ok: who was no better for it rests from it."""
    uid = _int(a.get("mend_end")) if a.get("type") == "dig_crew" else None
    if uid is None:
        return
    book = memory.ext.setdefault("health", {}).setdefault("pick", {})
    rest = {k: t for k, t in _d(book.get("rest")).items() if _int(t) is not None and 0 <= now - t < REST * DAY}
    book["rest"] = {**rest, str(uid): now}


def journal(s: dict, memory) -> list:
    """How each stay ended, once: the proof whether digging mends."""
    crew = _crew(s)
    if not crew:
        return []
    book, out = memory.ext.setdefault("health", {}).setdefault("pick", {}), []
    told = _int(book.get("told"))
    rows = [r for r in _l(crew.get("mended")) if isinstance(r, dict) and _int(r.get("at")) is not None]
    for r in rows:
        if told is None or r["at"] > told:
            out.append({"kind": "care", "what": "person: digging with the crew", "who": r.get("name"), "unit": r.get("id"), "before": r.get("was"),
                        "after": r.get("stress"), "days": r.get("days"), "verdict": r.get("why")})
    if rows:
        book["told"] = max(r["at"] for r in rows)
    return out
