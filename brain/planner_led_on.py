"""(0.119 round 2, home) A squad in the field is not led on, further and further out.

28 Dec 2026, the armies games (scn-20261228153738-1ba6, army 7; scn-20261228153845-47a6, armies 4 and 9): squad 192 went out
at a group 17 tiles from the gate; two of it ran 80 tiles to their army, the list was made anew for those two, the squad ran
after them and four died there, 640 to 2,330 ticks after a recall that came too late. Squad 214 went at ten goblins 73 tiles
out and was sent on at one alone 100 tiles out. The odds looked good each time: they weigh one group, not the road.

While the army as a whole is too strong to go out at (planner_matchup.siege_army_off) a squad outside keeps to the ground it
was sent to: whoever is farther from every gate than its first target was (LEASH tiles at least) is put on no list of it, and
comes off its list SLACK tiles later; nobody left on it: it comes home. No limit for the first strike from the gate (they
pay: planner_army_round), an army they can beat, the all-out attack, the last way out, a great danger, one inside.

The record: memory.holdfast.sortie {squad id: {far, t}}, written while the squad is still inside (note_sortie)."""

from __future__ import annotations

from dataclasses import replace

from digest import _d, _l
from util import int_or_none as _int

LEASH = 40
SLACK = 10


def is_out(s: dict, q: dict) -> bool | None:
    """Half of the squad or more is outside; None: the bridge doesn't say."""
    w = _d(_d(_d(s.get("muster")).get("where")).get(str(q.get("id"))))
    n, out = _int(w.get("n")), _int(w.get("out"))
    return 2 * out >= n if n and out is not None else None


def _far(gates: list, t: dict):
    from planner_army_round import _flat
    from planner_matchup import _pos
    p = _pos(t)
    return min(_flat(p, g) for g in gates) if p and gates else None


def note_sortie(s: dict, memory) -> None:
    """How far from the gates each squad was sent (bookkeeping, planner_holdfast.note_kill_orders)."""
    from planner_army_round import _gates
    from planner_core import abs_tick
    from planner_holdfast import _kill_set, _squads, _sub, _threats, holdfast
    book, th, gates, seen = _sub(holdfast(memory), "sortie"), _threats(s), _gates(s), set()
    for q in _squads(s):
        k, out = str(q["id"]), is_out(s, q)
        kill = _kill_set(q) if q.get("ai_orders") else set()
        if kill or out:
            seen.add(k)
        if kill and (not out or k not in book):
            far = [d for d in (_far(gates, th[i]) for i in kill if i in th) if d is not None]
            if far:
                book[k] = {"far": max(far), "t": abs_tick(s)}
    for k in [k for k in book if k not in seen]:
        del book[k]


def keep_near(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    """The last look at the kill orders of squads outside, given now or standing."""
    from planner_army import fall_back
    from planner_army_round import _gates
    from planner_core import Proposal
    from planner_holdfast import GO_AGAIN, _asked, _hf, _inside_ids, _kill_set, _players, _squads, _threats
    from planner_lastout import mine as lastout
    from planner_matchup import all_out, siege_army_off
    book, gates = _d(_hf(memory).get("sortie")), _gates(s)
    if not book or not gates or not siege_army_off(memory):
        return proposals
    th, inside, asked = _threats(s), _inside_ids(s), _asked(proposals)
    squads = {q["id"]: q for q in _squads(s)}

    def near(q: dict, kill: list):
        """Those of the list it may go on after; None: nothing to change."""
        r = _d(book.get(str(q["id"])))
        if (not is_out(s, q) or _int(r.get("far")) is None or _players(q)
                or lastout(memory, frozenset(kill)) or any(_d(th.get(i)).get("great_danger") for i in kill)):
            return None
        lim, had = max(LEASH, r["far"]), _kill_set(q)
        off = {i for i in kill if i in th and i not in inside and th[i].get("invader")
               and (_far(gates, th[i]) or 0) > lim + (SLACK if i in had else 0)}
        if not off or all_out(s, memory, cfg, 99.0, kill):
            return None
        return [i for i in kill if i not in off and i in th]

    out, home = [], []
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        q = squads.get(a.get("squad_id"))
        kill = [i for i in _l(a.get("kill")) if _int(i) is not None]
        left = near(q, kill) if q and kill and a.get("type") == "squad_orders" else None
        if left is None:
            out.append(p)
        elif not left:
            home.append(q["id"])
        elif set(left) != _kill_set(q) & set(th):         # (the same list again is no order)
            out.append(replace(p, action=dict(a, kill=left)))
    for i, q in squads.items():
        kill = sorted(_kill_set(q) & set(th))
        if i in asked or not kill or not q.get("ai_orders") or q.get("sheltering") or q.get("guarding") or q.get("hunting") is not None:
            continue
        left = near(q, kill)
        if left:
            out.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": left},
                                f"{q.get('name') or 'the squad'} lets those go who ran far out, and goes on after the others", 0))
        elif left is not None:
            home.append(i)
    if home:
        notes.append(f"{len(home)} squad(s) outside not led further out than they were sent: they come home")
    return out + fall_back(s, cfg, home, "those left on their list ran farther from the gates than the squad was sent, and the army "
                                         f"is too strong to follow them to it: the squads come home; {GO_AGAIN}", out)
