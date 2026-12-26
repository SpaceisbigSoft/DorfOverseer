"""(0.114 siegeway) Traps the enemy has seen spring stand elsewhere before the next siege.

DF 53: those who got away remember them, and plan their next way round them (the wiki; the release notes of 53.01). Read from
the siege's own summary: more came than died or sit in a cage. Then, in quiet times, the sprung ones behind the gates are put
on other floor behind the same gate, three at a time; the old one is taken down only once the new one is armed (lua/ai-trap-moves.lua).
None got away: they are left, and forgotten as known.

`defence_trapmoves_on`: ON; nobody walks farther than the floor behind the gate, and only with no danger about."""
from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from util import is_int as _is

CONFIG = {"defence_trapmoves_on": True, "defence_trapmove_cooldown_ticks": TICKS_PER_DAY}
HELD_ROWS = 20
GIVE_UP = 56 * TICKS_PER_DAY        # full cages nobody empties, no floor: enough


def over(memory, summary: dict) -> None:
    """The siege's summary as it goes to the journal: who got away (as far as the counts tell)?"""
    n, kills = summary.get("invaders"), summary.get("kills")
    if summary.get("what") != "siege_summary" or not _is(n) or not _is(kills) or not _is(summary.get("until")):
        return
    m = memory.ext.setdefault("defence", {})
    # those who sat in the cages when it began are no catch of this siege; not known how many: none counts as caught
    since = summary.get("since")
    before = [n_ for t, n_ in _l(m.get("traps_held")) if _is(since) and t <= since]
    old = _d(m.get("traps_known"))                  # an earlier siege's, not dealt with yet: they remember too
    m["traps_known"] = {"away": max(0, n - kills), "tick": summary["until"], "before": before[-1] if before else None,
                        **({"earlier": True} if old.get("earlier") or (old.get("away") or 0) > (old.get("caught") or 0) else {})}


def _held(m: dict, now: int, held: int) -> None:
    """When the number of traps with somebody in them changed, and to what."""
    book = [r for r in _l(m.get("traps_held")) if r[0] <= now]          # (an older save)
    if not book or book[-1][1] != held:
        book.append([now, held])
    m["traps_held"] = book[-HELD_ROWS:]


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_defence import section
    from planner_siege_lane import lane_quiet
    m, t = ctx.memory.ext.setdefault("defence", {}), _d(section(s).get("trap_moves"))
    if _is(abs_tick(s)) and _is(t.get("held")):
        _held(m, abs_tick(s), t["held"])
    k = _d(m.get("traps_known"))
    if not ctx.cfg.get("defence_trapmoves_on") or not k or not t or not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    now, sprung = abs_tick(s), t.get("sprung") if _is(t.get("sprung")) else 0
    if not sprung or not _is(now) or not 0 <= now - k["tick"] < GIVE_UP:
        m.pop("traps_known", None)
        return
    if "caught" not in k:
        k["caught"] = max(0, t["held"] - k["before"]) if _is(t.get("held")) and _is(k.get("before")) else 0
    away = k["away"] - k["caught"]
    if away <= 0 and not k.get("earlier"):
        proposals.append(Proposal("defence_trapmove", {"type": "defence_traps", "move": True, "forget": True},
                                  f"nobody got away from the last siege: its {sprung} sprung trap(s) stay where they are", 6))
        return
    proposals.append(Proposal("defence_trapmove", {"type": "defence_traps", "move": True, "n": 3},
                              f"{f'{away} of the last siege' if away > 0 else 'some of the siege before the last'} got away and know the {sprung} trap(s) that sprang: "
                              "they are put on other floor behind the same gate", 6))


def told(entries: list, memory) -> None:
    for e in _l(entries):
        if isinstance(e, dict):
            over(memory, e)
