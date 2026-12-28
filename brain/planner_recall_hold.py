"""(0.119) After a recall, and a squad that isn't together. 28 Dec 2026, the armies game, battle 4 (scn-20261228010011):

  * squad 215 was called back at 0.1x ([03:22:20]) and sent at "a War Jabberer alone, 3.0x" four seconds later: one more
    dead. note_called_back: a squad called back for the odds rests `fight_regroup_ticks`, as one whose fight turned bad
    (planner_holdfast.regrouping: not for an all-out attack, nor when the enemy is inside and all must go).
  * the same squad came home from a raid strung out over 100 tiles, and was sent at 20 to 31 enemies as seven: 1.1x to 1.5x.
    together_view: for a new order a squad counts for its largest party (the bridge's muster.where[..].together: within 20
    tiles of each other, or all who are inside; a quarter of it on its way is no matter: ten with one man at work outside
    were 0.9 of a squad, five such squads no match for an army they beat at 1.1x). One already out on a kill order counts so only when half of it or less is
    together, and whether it is called back is judged by the whole squad (whole): a won fight that spreads is not broken off."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

GO_AGAIN = "they go again when the odds return"       # planner_holdfast._fall_back_one's words: how the recall is known


def note_called_back(p, r: dict, memory, now: int) -> None:
    """After acting: the squads a recall for the odds called back, from now."""
    a = p.action
    if p.rule != "squad_recall" or GO_AGAIN not in str(p.reason) or r.get("ok") is not True:
        return
    from planner_holdfast import _sub, holdfast
    book = _sub(holdfast(memory), "fell_back")
    for i in [a.get("squad_id"), *_l(a.get("squads"))]:
        if _int(i) is not None:
            book[str(i)] = now


def together_view(s: dict, q: dict) -> dict:
    """The squad with the power of its largest party; as it is when the bridge doesn't say or all are together."""
    w = _d(_d(_d(s.get("muster")).get("where")).get(str(q.get("id"))))
    near, n = _int(w.get("together")), max(_int(w.get("n")) or 0, _int(q.get("members")) or 0)
    if near is None or not 0 < near < n or near * 4 >= n * 3 or (q.get("kill_ids") and near * 2 > n):
        return q
    p = _d(q.get("power"))
    less = {k: round(p[k] * near / n, 1) for k in ("power", "melee_power", "ranged_power")
            if isinstance(p.get(k), (int, float)) and not isinstance(p.get(k), bool)}
    return dict(q, power=dict(p, **less), whole_power=p)


def whole(q: dict) -> dict:
    """The squad as the report has it."""
    return dict(q, power=q["whole_power"]) if "whole_power" in q else q
