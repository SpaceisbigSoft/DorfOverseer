"""(0.111, 10.1) The few who stay unhappy for years.

Season reports of A, B, C and F, years 252 to 257 (one dwarf's DF stress / long-term stress in thousands, Q: on lighter
days):

    A  Shorast  38/2Q 32/5Q 36/8Q 32/11Q 38/14Q 37/17Q 58/20Q 96/25Q 99/30Q 98/35Q 99/40Q
    B  Alath    36/0 93/5 100/9Q 90/14Q 80/19Q 72/24Q 64/28Q 56/33Q 46/37Q 40/40Q 31/43Q
    B  Onul     31/3Q 37/6Q 38/9Q 36/12Q 34/14Q ... 37/24Q 36/26Q 36/29Q 37/32Q 34/35Q

3,000 to 5,000 more a season, whatever the lighter days gave: B's three held their places 795, 992 and 1,017 days, the
four places of a fort of 100 were never free, and whoever is on lighter days is kept out of the recreation burrow, the
only other care there is. Madness comes near from 50,000: in years 9 to 11 for all of them.
  * `turn`: lighter days that did not help in half a year (a season, while another waits for the place) end, and the
    burrow's turn comes; back on them after `health_turn_out_days`;
  * `coming`: who reaches 50,000 within a year, by the measured pace, said by name.
What weighs on them is read now too (section minds_why, lua/ai-minds-why.lua): the cure waits for what it says."""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on

__all__ = ["turned", "turn", "coming", "record", "stuck"]

DAY = 1200
YEAR = 336
PACE = 8                 # long-term stress a day: the plain unhappy gain 11, one who mends loses


def _int_or_blank(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _book(memory) -> dict:
    return _d(_d(_d(getattr(memory, "ext", None)).get("health")).get("turned"))


def turned(memory, now: int, cfg: dict) -> set:
    """The ids whose lighter days ended for want of help, not to go back yet."""
    if not health_on(cfg, "health_turn_on"):
        return set()
    out = int(cfg.get("health_turn_out_days", 84)) * DAY
    return {int(k) for k, t in _book(memory).items() if str(k).isdigit() and _int_or_blank(t) is not None and 0 <= now - t < out}


def stuck(r: dict, days: int, memory=None, cfg: dict | None = None, now: int = 0) -> bool:
    """This row of the section minds: `days` of it and still as unhappy, his long-term stress rising all the while.
    (0.112) By his stress itself where it is marked (`health_people_on`): the long-term one rises for the mending too."""
    if health_on(cfg, "health_people_on"):
        from planner_people_effect import still
        n = _int_or_blank(r.get("days"))
        return n is not None and n >= days and still(memory, r.get("id"), days, now) is True
    d, lt, lt0, cat = (_int_or_blank(r.get(k)) for k in ("days", "lt", "lt0", "cat"))
    return None not in (d, lt, lt0, cat) and d >= days and cat <= 1 and lt - lt0 >= PACE * d


def turn(s: dict, memory, cfg: dict, now: int, proposals: list) -> None:
    sec = _d(s.get("minds"))
    if not health_on(cfg, "health_turn_on") or sec.get("error") or not isinstance(sec.get("list"), list) or s.get("civ_alert"):
        return
    if {"needs", "minds"} & set(_d(s.get("_errors"))) or any(p.rule == "minds_turn" for p in proposals):
        return
    import planner_minds as pm
    if not pm.on(cfg, "homes_minds_quiet"):
        return
    rows = [r for r in sec["list"] if isinstance(r, dict) and _int_or_blank(r.get("id")) is not None]
    held = {r["id"] for r in rows} | turned(memory, now, cfg) | set(_l(sec.get("out")))     # (as planner_minds.quiet: no place for them)
    citizens = _int_or_blank(_d(s.get("dwarves")).get("total")) or 0
    places = max(1, min(int(cfg["homes_minds_quiet_max"]), int(citizens * float(cfg["homes_minds_quiet_share"]))))
    from planner_people_effect import places as roomy
    places = roomy(s, cfg, places)
    waits = [x for x in pm.quiet_rows(s, cfg) if x["id"] not in held] if len(rows) >= places else []
    need = int(cfg.get("health_turn_days", 168)) // (2 if waits else 1)
    late = [r for r in rows if stuck(r, need, memory, cfg, now)]
    if not late:
        return
    r = max(late, key=lambda r: (r["days"], -r["id"]))
    from planner_core import Proposal
    how = (f"(his stress stands at {r.get('stress_now', '?')})" if health_on(cfg, "health_people_on")
           else f"(long-term stress {r.get('lt0')} to {r.get('lt')})")
    proposals.append(Proposal("minds_turn", {"type": "mind_quiet", "unit_id": r["id"], "release": True},
                              f"{r.get('name') or r['id']}: {r['days']} lighter days have not helped {how}: they end, "
                              + (f"the place goes to {waits[0].get('name') or waits[0]['id']}, and " if waits else "")
                              + "the recreation burrow's turn comes", 4))


def record(a: dict, memory, now: int) -> None:
    if a.get("type") != "mind_quiet" or a.get("release") is not True or _int_or_blank(a.get("unit_id")) is None:
        return
    book = memory.ext.setdefault("health", {}).setdefault("turned", {})
    book[str(a["unit_id"])] = now
    for k in [k for k, t in book.items() if _int_or_blank(t) is None or not 0 <= now - t < YEAR * DAY]:
        del book[k]


def coming(s: dict, cfg: dict) -> str:
    """Who is a year or less from 50,000, by the pace measured for how unhappy he is."""
    if not health_on(cfg, "health_turn_on") or "needs" in _d(s.get("_errors")):
        return ""
    from planner_minds import BREAK, DRIFT
    rows = []
    for x in _l(_d(s.get("needs")).get("stressed")):
        if not isinstance(x, dict) or x.get("child") or x.get("stress") not in DRIFT:
            continue
        lt = _int_or_blank(x.get("longterm"))
        if lt is not None and lt + DRIFT[x["stress"]] * YEAR >= BREAK:
            rows.append((lt, str(x.get("name") or x.get("id"))))
    if not rows:
        return ""
    rows.sort(reverse=True)
    return (f"{len(rows)} citizen(s) within a year of where madness comes near (long-term stress {BREAK}): "
            + ", ".join(f"{n} ({lt // 1000} thousand)" for lt, n in rows[:4]))
