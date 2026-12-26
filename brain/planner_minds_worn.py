"""(0.118 care) Which soldiers go home before they are miserable: the few whom one fight broke, and the few whom the squad wears down.

By DF's own sums, seventh and eighth games, copies of fort B (137 weekly rises of its soldiers):
  * a fight: 18 of them in a week of alarm, 17,440 in the middle, 56,720 at most. Two to six of 51 to 66 soldiers each time;
    four stood unhappy or worse after it. In a squad nothing mends them: of 68 pairs "plain unhappy in a squad, a season later" not
    one was off the list, of 153 at their own work 51 were (planner_people_effect);
  * unmet needs with no fight: 86 rises, 2,560 in the middle, and 65 of the 86 were five men's (Eral 22, Zaneg 15). The other sixty
    bear the same constant training. Eral went from -14,783 to 9,387 in one season so.
So not fewer drills for everybody: these men out of the squad, once the alarm is down, to their own work and hall, and not
drafted again until content (as each whom `stress_release` lets go). The rule till now waited for "miserable" or half a year.

`note` reads each new week of the section minds_moves once; `soldiers` names who goes (planner_comfort.danger_release asks: one a
day, never with an enemy about, under an order, a leader, or below the guard); a tenth of the soldiers in four weeks at most.
ext["health"]["worn"] = {day, f: {id: [day, stress]}, n: {id: [stress, days...]}, sent: [ticks]}"""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on
from util import int_or_none as _int

__all__ = ["note", "soldiers", "record"]

DAY = 1200
FIGHT, UNHAPPY = 10000, 10000           # one week's rise; DF's "unhappy" begins here
NEEDS, WEEKS, WITHIN = 2000, 3, 42      # a rise by needs alone, so many weeks of the last so many days
LEFT = 0                                # ...and his stress no longer under this
REMEMBER = 28                           # days a fight's rise is good for
SHARE = 10
PLAIN = {"NeedsUnfulfilled", "SleptRoughFloor", "LackChairs", "LackTables", "SunIrritated", "SunNausea"}


def _worn(memory, make: bool = False) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return {}
    return ext.setdefault("health", {}).setdefault("worn", {}) if make else _d(_d(ext.get("health")).get("worn"))


def _by_needs(r: dict) -> bool:
    """Nothing but unmet needs and small comforts weighed on him this week: by DF's own sums, else by what he felt."""
    sums = [x for x in _l(r.get("sums")) if isinstance(x, dict) and (_int(x.get("v")) or 0) > 0]
    if sums:
        needs = sum(x["v"] for x in sums if x.get("t") == "NeedsUnfulfilled")
        return 2 * needs > sum(x["v"] for x in sums)
    bad = [x for x in _l(r.get("bad")) if isinstance(x, dict)]
    return bool(bad) and all(x.get("t") in PLAIN for x in bad) and any(x.get("t") == "NeedsUnfulfilled" for x in bad)


def note(s: dict, memory, cfg: dict) -> None:
    sec = s.get("minds_moves")
    if not health_on(cfg, "health_worn_on") or not isinstance(sec, dict) or sec.get("error") or "minds_moves" in _d(s.get("_errors")):
        return
    day = _int(sec.get("day"))
    if day is None:
        return
    b = _worn(memory, True)
    if b.get("day") == day:
        return
    if (_int(b.get("day")) or 0) > day:          # an older save
        b.clear()
    b["day"] = day
    fights = {k: v for k, v in _d(b.get("f")).items() if day - v[0] <= REMEMBER}
    needs = {k: v[:1] + [d for d in v[1:] if day - d < WITHIN] for k, v in _d(b.get("n")).items()}
    loud = s.get("civ_alert") is True
    for r in _l(sec.get("up")):
        if not isinstance(r, dict) or r.get("who") != "soldier" or _int(r.get("id")) is None:
            continue
        moved, stress = _int(r.get("moved")) or 0, _int(r.get("stress"))
        if stress is None:
            continue
        k, plain = str(r["id"]), _by_needs(r)
        if moved >= FIGHT and stress >= UNHAPPY and (loud or not plain or moved >= 2 * FIGHT):
            fights[k] = [day, stress]
        elif moved >= NEEDS and plain and not loud:
            needs[k] = [stress, *_l(needs.get(k))[1:], day]
    b["f"], b["n"] = fights, {k: v for k, v in needs.items() if len(v) > 1}


def soldiers(s: dict, memory, cfg: dict, now: int) -> list:
    """[{id, name, stress, worn: 'fight' | 'needs', why}], a fight's first, the heaviest first."""
    if not health_on(cfg, "health_worn_on"):
        return []
    b, day = _worn(memory), now // DAY
    n = _int(_d(s.get("military")).get("soldiers")) or 0
    if sum(1 for t in _l(b.get("sent")) if isinstance(t, int) and 0 <= now - t < 28 * DAY) >= max(1, n // SHARE):
        return []
    named = {x.get("id"): x for x in _l(_d(s.get("needs")).get("stressed")) if isinstance(x, dict)}

    def may(uid):                       # (whom the list of the worst does not name: the game refuses a leader itself)
        return uid not in named or named[uid].get("squad") is True and not named[uid].get("leader")
    out = []
    for k, (d, was) in sorted(_d(b.get("f")).items(), key=lambda e: (-e[1][1], e[0])):
        if 0 <= day - d <= REMEMBER and may(int(k)):
            out.append({"id": int(k), "name": _d(named.get(int(k))).get("name"), "stress": "unhappy", "worn": "fight",
                        "why": f"one fight left a stress of {was}, and in a squad it stays"})
    for k, (last, *days) in sorted(_d(b.get("n")).items()):
        if len(days) >= WEEKS and last >= LEFT and 0 <= day - days[-1] <= 14 and may(int(k)):
            out.append({"id": int(k), "name": _d(named.get(int(k))).get("name"), "stress": "fine", "worn": "needs",
                        "why": f"stress grew in {len(days)} of the last {WITHIN // 7} weeks by what is missed in the squad alone"})
    return out


def record(a: dict, memory, now: int) -> None:
    """The game let him go: off the list, and counted."""
    if a.get("type") not in ("stress_release", "squad_release", "squad_swap") or not _worn(memory):
        return
    b, k = _worn(memory, True), str(a.get("unit_id"))
    for part in ("f", "n"):
        _d(b.get(part)).pop(k, None)
    if a.get("worn"):
        b["sent"] = [t for t in _l(b.get("sent")) if isinstance(t, int) and 0 <= now - t < 28 * DAY] + [now]
