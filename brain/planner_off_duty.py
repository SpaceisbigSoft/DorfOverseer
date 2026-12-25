"""(0.110 6.2) Who is off duty: one answer, and the last word on it.

The squads' months off come from three places (planner_gear_train's turns, planner_leisure's war rests, the training
squad's own), each right by itself; the recreation burrow read a fourth. Here is the one list of the squads resting now
(`off_squads`) and `settle`, run over the cycle's finished proposals:
  * one routine a squad a cycle: training before a rest, then the most pressing;
  * nobody is sent to rest under an order, sheltering, or while the alarm is on or an enemy can reach the dwarves;
  * not every squad rests: with two or more, one of three soldiers or more goes on training (but in a fort too small to
    train, or so peaceful that none does: `all_may`).
Orders back to training always pass. The bridge asks the same of each soldier before a place in the burrow
(lua/ai-society-burrows.lua squad_free), so a place is never given to one on duty."""

from __future__ import annotations

from digest import _d, _l
from planner_gear_state import is_off, is_ready, on, resting

GUARD = 3
# what else an hour off gives a soldier (friends, drink and prayer: planner_leisure.company_short, from each squad's count)
OFF_NEEDS = ("MakeMerry", "Socialize", "TakeItEasy", "CraftObject")


def _count(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def _company(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]


def off_squads(s: dict, cfg: dict) -> dict:
    """{squad id: its members} of the squads off duty now, under no order."""
    return {q["id"]: _count(q.get("members")) for q in _company(s)
            if _count(q.get("members")) and not q.get("ai_orders") and not _count(q.get("orders"))
            and (is_off(q.get("routine")) or on(cfg, "gear_ready_on") and is_ready(q.get("routine")))}


def worst_need(s: dict) -> tuple[str, int]:
    """Which of OFF_NEEDS most soldiers badly miss, and how many; ("", 0) under a third of them (and under 5)."""
    needs, sol = _d(_d(s.get("needs")).get("needs")), _count(_d(s.get("dwarves")).get("in_squads"))
    n, name = max((_count(_d(needs.get(k)).get("badly_soldiers")), k) for k in OFF_NEEDS)
    return (name, n) if sol and n >= max(5, sol / 3) else ("", 0)


def settle(s: dict, cfg: dict, proposals: list, notes: list, danger: bool, all_may: bool = False,
           floor: int = 0) -> None:
    """The cycle's squad routines made one plan, in place. `floor`: the soldiers a real threat on the map asks for
    (planner_defence_floor): so many stay on duty at home."""
    squads = {q["id"]: q for q in _company(s)}
    asked = [p for p in proposals if _d(p.action).get("type") == "squad_routine"]
    if not asked:
        return

    def rests(p):
        return resting({"routine": p.action.get("routine")})
    best, drop = {}, {}
    for p in asked:
        sid = p.action.get("squad_id")
        old = best.get(sid)
        if old is None or (rests(p), p.priority) < (rests(old), old.priority):
            best[sid] = p
        if old is not None:
            drop[id(p if best[sid] is old else old)] = "another order for the squad goes first"
    going = [p for p in best.values() if rests(p) and p.action.get("squad_id") in squads
             and not resting(squads[p.action["squad_id"]])]
    for p in list(going):
        q = squads[p.action["squad_id"]]
        why = ("an enemy is about" if danger else "it is under an order" if q.get("ai_orders") or _count(q.get("orders"))
               else "it is sheltering" if q.get("sheltering") else "")
        if why:
            drop[id(p)] = why
            going.remove(p)
    if not all_may and len([q for q in squads.values() if _count(q.get("members"))]) > 1:
        back = {sid for sid, p in best.items() if not rests(p)}

        def trains(q, off):
            away = q.get("ai_orders") or _count(q.get("orders")) or q.get("sheltering")
            return q["id"] not in off and _count(q.get("members")) >= GUARD and (q["id"] in back or not resting(q) and not away)
        off = {p.action["squad_id"] for p in going}
        big = [p for p in going if _count(squads[p.action["squad_id"]].get("members")) >= GUARD]
        if big and not any(trains(q, off) for q in squads.values()):
            last = max(big, key=lambda p: (p.priority, _count(squads[p.action["squad_id"]].get("members"))))
            drop[id(last)] = "the others rest: one squad goes on training"
    going = [p for p in going if id(p) not in drop]
    if floor > 0 and going:
        off = {p.action["squad_id"] for p in going}
        left = sum(_count(q.get("members")) for q in squads.values() if q["id"] not in off and not resting(q)
                   and not (_count(q.get("orders")) and not q.get("ai_orders")))          # (a mission's, or the player's)
        for p in sorted(going, key=lambda p: -p.priority):
            if left >= floor:
                break
            drop[id(p)] = f"{floor} soldiers stay on duty while a threat is on the map"
            left += _count(squads[p.action["squad_id"]].get("members"))
    if drop:
        notes.append("off duty: " + "; ".join(f"{_d(squads.get(p.action.get('squad_id'))).get('name') or 'a squad'} not to "
                                              f"{p.action.get('routine')}, {drop[id(p)]}" for p in asked if id(p) in drop)[:300])
        proposals[:] = [p for p in proposals if id(p) not in drop]
