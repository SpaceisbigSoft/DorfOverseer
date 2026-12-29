"""(0.119 round 2, home) A squad in the field is not led on, further and further out.

28 Dec 2026, the armies games (scn-20261228153738-1ba6, army 7; scn-20261228153845-47a6, armies 4 and 9): squad 192 went out
at a group 17 tiles from the gate; two of it ran 80 tiles to their army, the list was made anew for those two, the squad ran
after them and four died there, 640 to 2,330 ticks after a recall that came too late. Squad 214 went at ten goblins 73 tiles
out and was sent on at one alone 100 tiles out. The odds looked good each time: they weigh one group, not the road.

While the army as a whole is too strong to go out at (planner_matchup.siege_army_off) a squad outside keeps to the ground it
was sent to: whoever is farther from every gate than its first target was (LEASH tiles at least) is put on no list of it, and
comes off its list SLACK tiles later; nobody left on it: it comes home. No limit for the first strike from the gate (they
pay: planner_army_round), an army they can beat, the all-out attack, the last way out, a great danger, one inside.

The record: memory.holdfast.sortie {squad id: {far, at {enemy id: tiles then}, t, out}}, written when the order is given
(note_sent): counted anew at each look while they gathered, the limit ran along with those who fled (review, 28 Dec). `out`: where
the squad was when the bridge last said; a report without the muster is no homecoming."""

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


def last_out(memory, s: dict, q: dict) -> bool:
    """is_out; where the report doesn't say, as it was last known."""
    from planner_holdfast import _hf
    out = is_out(s, q)
    return bool(_d(_d(_hf(memory).get("sortie")).get(str(q.get("id")))).get("out")) if out is None else out


def _far(gates: list, t: dict):
    from planner_army_round import _flat
    from planner_matchup import _pos
    p = _pos(t)
    return min(_flat(p, g) for g in gates) if p and gates else None


def note_sent(s: dict, memory, q: dict, kill) -> None:
    """The order as it is given: how far from the gates each of them is now. Given to a squad outside: its first one stands."""
    from planner_army_round import _gates
    from planner_core import abs_tick
    from planner_holdfast import _sub, _threats, holdfast
    book, th, gates, k = _sub(holdfast(memory), "sortie"), _threats(s), _gates(s), str(q["id"])
    if k in book and is_out(s, q) is not False:
        return
    was = _d(_d(book.get(k)).get("at"))               # (one more on the list while they gather: the others as they were)
    at = {str(i): was.get(str(i), _far(gates, th[i])) for i in kill if i in th}
    at = {i: d for i, d in at.items() if d is not None}
    if at:
        book[k] = {"far": max(at.values()), "at": at, "t": abs_tick(s), "out": bool(is_out(s, q))}


def note_sortie(s: dict, memory) -> None:
    """Each cycle (planner_holdfast.note_kill_orders): who is out, who is home again."""
    from planner_holdfast import _kill_set, _squads, _sub, holdfast
    book, seen = _sub(holdfast(memory), "sortie"), set()
    for q in _squads(s):
        k, out = str(q["id"]), is_out(s, q)
        kill = _kill_set(q) if q.get("ai_orders") else set()
        if kill or last_out(memory, s, q):
            seen.add(k)
        if kill and k not in book:
            note_sent(s, memory, q, kill)
        if k in book and out is not None:
            book[k]["out"] = out
    for k in [k for k in book if k not in seen]:
        del book[k]


def keep_near(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    """The last look at the kill orders of squads outside, given now or standing."""
    from planner_army import fall_back
    from planner_army_round import _gates
    from planner_core import Proposal
    from planner_holdfast import (GO_AGAIN, _asked, _hf, _inside_ids, _kill_set, _orders, _players, _ratio, _squads, _threats,
                                  army_facing, retreating_ids)
    from planner_lastout import mine as lastout
    from planner_matchup import all_out, siege_army_off, strike_bar
    book, gates = _d(_hf(memory).get("sortie")), _gates(s)
    if not book or not gates or not siege_army_off(memory):
        return proposals
    th, inside, asked = _threats(s), _inside_ids(s), _asked([p for p in proposals if _orders(p)])
    squads = {q["id"]: q for q in _squads(s)}

    def near(q: dict, kill: list):
        """Those of the list it may go on after; None: nothing to change."""
        r = _d(book.get(str(q["id"])))
        if (not last_out(memory, s, q) or _int(r.get("far")) is None or _players(q)
                or lastout(memory, frozenset(kill)) or any(_d(th.get(i)).get("great_danger") for i in kill)):
            return None
        at, had = _d(r.get("at")), _kill_set(q)
        off = {i for i in kill if i in th and i not in inside and th[i].get("invader")
               and (_far(gates, th[i]) or 0) > max(LEASH, at.get(str(i), r["far"])) + (SLACK if i in had else 0)}
        if not off or all_out(s, memory, cfg, 99.0, kill):
            return None
        return [i for i in kill if i not in off and (i in th or i in inside)]

    def goes_on(q: dict) -> list | None:
        """A new order led it too far: what it has already and may go on with. None: all of it."""
        had = sorted(i for i in _kill_set(q) if i in th or i in inside)
        left = near(q, had) if had else []
        some = had if left is None else left
        rows = army_facing(s, memory, cfg, [th[i] for i in some if i in th and i not in inside])
        on = [x for x in squads.values() if x.get("ai_orders") and _kill_set(x) & set(some)]
        if rows and _ratio(rows, on, memory) < 0.75 * strike_bar(rows, cfg, retreating_ids(memory, cfg))[0]:
            some = [i for i in some if i in inside]       # (against those outside it can't hold its own: those inside alone)
        return None if had and set(some) == set(had) else some

    out, home, lost = [], [], []
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        q = squads.get(a.get("squad_id"))
        kill = [i for i in _l(a.get("kill")) if _int(i) is not None]
        left = near(q, kill) if q and kill and a.get("type") == "squad_orders" else None
        if left is None:
            out.append(p)
            continue
        lost.append(frozenset(kill))
        if not left:
            stay = goes_on(q)
            if stay:
                out.append(replace(p, action=dict(a, kill=stay)))
            elif stay is not None:
                home.append(q["id"])
        elif set(left) != _kill_set(q) & set(th):         # (the same list again is no order)
            out.append(replace(p, action=dict(a, kill=left)))
    out = _still_enough(s, memory, cfg, out, set(lost), squads, asked | set(home), th, inside, notes)
    for i, q in squads.items():
        kill = sorted(_kill_set(q) & (set(th) | inside))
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


def _still_enough(s, memory, cfg, out, lost, squads, asked, th, inside, notes) -> list:
    """A strike judged with a squad that is not led out to it any more: the others go only if they are enough by themselves."""
    from planner_army_round import facing, lone_green
    from planner_holdfast import _kill_set, _ratio, retreating_ids
    from planner_matchup import go_bar
    from planner_recall_hold import together_view
    army = [t for i, t in th.items() if t.get("invader") and i not in inside and not str(t.get("layer") or "").startswith("Cavern")]
    for key in lost:
        ps = [p for p in out if isinstance(p.action, dict) and p.action.get("type") == "squad_orders" and p.action.get("squad_id") in squads
              and _l(p.action.get("kill")) and frozenset(p.action["kill"]) == key]
        group = [th[i] for i in sorted(key) if i in th]
        if not ps or not group or key & inside:
            continue
        go = [together_view(s, squads[p.action["squad_id"]]) for p in ps]
        on = [q for i, q in squads.items() if i not in asked and q.get("ai_orders") and _kill_set(q) & key]
        met = facing(s, memory, cfg, group, army, on + go)
        r, bar = _ratio(met, on + go, memory), go_bar(met, cfg, retreating_ids(memory, cfg))[0]
        if r < bar or lone_green(go, on, squads.values(), cfg):
            out = [p for p in out if not any(p is x for x in ps)]
            notes.append(f"{len(ps)} squad(s) not sent out alone ({r:.1f}x, {bar:g}x needed): those meant to go with them are not led so far out")
    return out
