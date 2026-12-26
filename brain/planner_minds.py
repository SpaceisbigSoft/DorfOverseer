"""(0.107.2 minds) What makes forts unhappy over the years, by DF's own record: the
stress census (thoughts of the last 28 days, strength over divider) in the 120-odd
season reports of the six forts of 5 Dec, 4.5 years each:

    clothes (Uncovered, NoShirt, NoShoes)               794   16-59 of 60-93 without trousers
    beds (LackBedroom, SleptRoughFloor, SleptDirt...)   808   (planner_comfort, 0.106)
    the dead (GhostHaunt, WitnessDeath, Death, Trauma)  610   + miasma 125; 3-5 a head, the
                                                              only thoughts that go with a jump
                                                              in the unhappy (correlation 0.5)
    too few cells and chains                            507   two office holders, never unhappy
    arguments                                           501
    unmet needs of every kind together                  459   0.2 a head: small

And the few who stay unhappy: DF's long-term stress rises by a fixed 11 a day for the
unhappy, 34 for the very unhappy, 57 for the miserable (118 season pairs), so C's Kosoth
went 1,391 -> 28,887 in eleven seasons, through as many stays in the recreation burrow
(4 of the run's 763 stays there ended with the dwarf recovered).

  thread_free      plant thread is what a plant weave takes: the cloth rule counted the
                   hospital's and silk thread, asked a weave the order check held ("0 plant
                   thread") each cycle for years, and never processed the 12-19 fibre plants
                   in store
  cloth_first      while many lack clothes that order goes as minds_cloth, outside the action
                   limit (it waited there cycle after cycle)
  silk_weave       silk thread past the mood kit's need woven for clothes too (E: 16 unused)
  slabs            blank slabs for the memorial orders already placed. With an order placed
                   for each dead (memorials_wanted 0) no rule asked for the blank any more
                   (B: two dead over a year, three seasons with 0 blanks and no order). One
                   that waits three days goes straight on the bench, before the blocks
  slab_goes        the order check: a slab is not held for want of a stone that lies there
                   but is spoken for by blocks (B's ghost: 15 stones, 65 "claimed")
  quiet            lighter days for the most stressed civilians (lua/ai-feat-homes.lua
                   mind_quiet), a rule of its own outside the action limit

Switches: homes_minds_* (config of the homes feature).
"""

from __future__ import annotations

from digest import _d, _l
from util import is_int as _num
from planner_core import (Proposal, TICKS_PER_DAY, _has_shop, abs_tick, player_rules, queued, stone_short)

__all__ = ["CONFIG", "on", "thread_free", "cloth_first", "silk_weave", "slabs", "slab_goes", "quiet", "quiet_rows"]

CONFIG = {
    "homes_minds": True,               # the whole file
    "homes_minds_cloth": True,
    "homes_minds_slabs": True,
    "homes_minds_slab_days": 3,        # a blank waited for this long goes straight on the bench
    "homes_minds_quiet": True,
    "homes_minds_quiet_longterm": 1000,   # very unhappy with this much long-term stress (a month of it)...
    "homes_minds_quiet_share": 0.05,   # ...at most this share of the citizens at once (one at least)
    "homes_minds_quiet_max": 4,
    "homes_minds_longterm": 5000,      # the stress care's bedroom, squad and wishes from here (very unhappy)
}

# long-term stress a day, measured: 26, 10 and 82 season pairs of the 5 Dec forts
DRIFT = {"miserable": 57, "very_unhappy": 34, "unhappy": 11}
BREAK = 50000                          # DF: madness comes near from here (planner_insane)


def on(cfg: dict, key: str = "homes_minds") -> bool:
    c = _d(cfg)
    return bool(c.get("homes_on") and c.get("homes_minds") and c.get(key))


# --- cloth ------------------------------------------------------------------------------

def thread_free(s: dict, cfg: dict, weave: str) -> int | None:
    """The free thread this weave can take (the hospital's not counted); None: unread or off."""
    if not on(cfg, "homes_minds_cloth"):
        return None
    n = _d(_d(s.get("supplies")).get("thread_kinds")).get("yarn" if weave == "weave_yarn_cloth" else "plant")
    return n if _num(n) else None


CLOTH_STEPS = ("process_plants", "weave_plant_cloth", "weave_yarn_cloth", "shear_creature", "spin_thread")


def cloth_first(s: dict, cfg: dict, citizens: int, proposals: list) -> None:
    """The cloth rule's step for clothes ahead of the chores, once in three days. Not while
    drink is short: the fibre plants are the still's too."""
    if not on(cfg, "homes_minds_cloth"):
        return
    from planner_comfort import clothes_short
    from planner_industry import drink_known_short
    lack, cloth = clothes_short(s, cfg), _d(s.get("stocks")).get("cloth")
    if not lack or not _num(cloth) or cloth >= citizens or drink_known_short(s, cfg):
        return
    for p in proposals:
        if p.rule == "cloth" and p.action.get("recipe") in CLOTH_STEPS:
            p.rule, p.priority = "minds_cloth", min(p.priority, 4)
            p.reason += f"; {lack} citizens lack shoes, trousers or a shirt"
            return


def silk_weave(s: dict, cfg: dict, citizens: int, proposals: list) -> None:
    if not on(cfg, "homes_minds_cloth") or {"supplies", "orders", "needs"} & set(_d(s.get("_errors"))):
        return
    from planner_comfort import clothes_short
    n = _d(_d(s.get("supplies")).get("thread_kinds")).get("silk")
    lack, cloth = clothes_short(s, cfg), _d(s.get("stocks")).get("cloth")
    if not lack or not _num(n) or n < 1 or not _num(cloth) or cloth >= citizens \
            or not _has_shop(_d(s.get("buildings")), "Loom") or queued(s, {"weave_silk_cloth"}) \
            or any(p.action.get("recipe") == "weave_silk_cloth" for p in proposals):
        return
    n = min(n, int(cfg.get("cloth_batch_max", 20)))
    proposals.append(Proposal("minds_silk", {"type": "work_order", "recipe": "weave_silk_cloth", "amount": n},
                              f"{lack} citizens lack shoes, trousers or a shirt, {cloth} cloth in the fort and {n} "
                              "silk thread lies unused: woven for the tailor", 5, True))


# --- the dead ---------------------------------------------------------------------------

def _bench_waits(s: dict, memory, cfg: dict, p) -> bool:
    """(0.107.4) The game refused the bench job lately and select() holds it: the manager's
    order stays the way then (it was taken out for a step that never went)."""
    from planner_core import _refused_wait
    import planner_refusal_streak as streak
    now = abs_tick(s)
    return (_refused_wait(memory, p, now, s.get("bridge_version")) is not None
            or streak.wait(memory, p, s, now, cfg) is not None)


def slabs(s: dict, memory, cfg: dict, proposals: list) -> None:
    if not on(cfg, "homes_minds_slabs") or {"supplies", "orders", "dead"} & set(_d(s.get("_errors"))):
        return
    su, d, book = _d(s.get("supplies")), _d(s.get("dead")), memory.ext.setdefault("homes", {})
    blank, now = su.get("slabs"), abs_tick(s)
    placed = d.get("memorial_orders")
    stale = su.get("memorial_orders_stale")
    open_ = max(0, placed - (stale if _num(stale) else 0)) if _num(placed) else 0
    ghosts = su.get("ghosts_unslabbed")
    missing = min(5, max(open_, ghosts if _num(ghosts) else 0)) - (blank if _num(blank) else 99)
    if missing <= 0 or not _has_shop(_d(s.get("buildings")), "Masons") \
            or not player_rules(s).get("engrave_slabs", True) or stone_short(s, 1):
        if missing <= 0:
            book.pop("slab_since", None)
        return
    since = book.get("slab_since")
    if not _num(since) or since > now:
        since = book["slab_since"] = now
    days = (now - since) // TICKS_PER_DAY
    who = f"{max(open_, ghosts or 0)} of the fort's dead wait for a memorial slab and {blank} blank one(s) are in store"
    bench = Proposal("minds_slab", {"type": "bench_jobs", "kind": "slab", "count": missing,
                                    "make_room": True, "first": True},
                     f"{who}, {days} days now: {missing} straight on the mason's bench, before the "
                     "blocks (an unlaid ghost frightens the whole fort)", 2)
    if days >= int(cfg["homes_minds_slab_days"]) and not _bench_waits(s, memory, cfg, bench):
        proposals[:] = [p for p in proposals if p.action.get("recipe") != "stone_slab"
                        and not (p.action.get("type") == "bench_jobs" and p.action.get("kind") == "slab")]
        proposals.append(bench)
    elif not queued(s, {"stone_slab"}):
        same = [p for p in proposals if p.action.get("recipe") == "stone_slab"]
        if any(int(p.action.get("amount") or 0) >= missing and p.priority <= 3 for p in same):
            return
        proposals[:] = [p for p in proposals if not any(p is q for q in same)]
        proposals.append(Proposal("minds_slab", {"type": "work_order", "recipe": "stone_slab", "amount": missing},
                                  f"{who}: {missing} made", 2, True))


def slab_goes(s: dict, cfg: dict, action: dict, chk: dict) -> bool:
    """A memorial's blank slab held only because the AI's other orders speak for the stone."""
    n = action.get("amount")
    return bool(on(cfg, "homes_minds_slabs") and action.get("recipe") == "stone_slab"
                and chk.get("missing") == "inputs" and _num(chk.get("have")) and _num(n) and 0 < n <= chk["have"])


# --- the most stressed ------------------------------------------------------------------

def quiet_rows(s: dict, cfg: dict) -> list:
    """The civilians for lighter days, the nearest to breaking first: the miserable, then
    the very unhappy by long-term stress. A soldier leaves the squad first (danger_release)."""
    from planner_killers import held_killer_ids
    held = held_killer_ids(s) | {_d(r).get("id") for r in _l(_d(s.get("dig_crew")).get("mend"))}      # (0.118) who mends in the digging crew
    out = []
    for x in _l(_d(s.get("needs")).get("stressed")):
        if not isinstance(x, dict) or not _num(x.get("id")) or x.get("squad") or x.get("child") or x["id"] in held:
            continue
        lt = x.get("longterm") if _num(x.get("longterm")) else 0
        if x.get("stress") == "miserable" or (x.get("stress") == "very_unhappy"
                                              and lt >= int(cfg["homes_minds_quiet_longterm"])):
            out.append(dict(x, longterm=lt))

    def left(x):                       # days until DF's long-term stress is where madness comes near
        return (BREAK - x["longterm"]) / DRIFT[x["stress"]]
    return sorted(out, key=lambda x: (left(x), x["id"]))


def quiet(s: dict, memory, cfg: dict, citizens: int, proposals: list) -> None:
    sec = s.get("minds")
    if not isinstance(sec, dict) or "error" in sec or not isinstance(sec.get("list"), list):
        return                         # unread, or a bridge without it
    held = {r.get("id") for r in sec["list"] if isinstance(r, dict)}
    if not on(cfg, "homes_minds_quiet"):
        if held:
            proposals.append(Proposal("minds_quiet", {"type": "mind_quiet", "release": True},
                                      "the lighter days are switched off: everyone back to all work", 3))
        return
    if {"needs", "dwarves"} & set(_d(s.get("_errors"))):
        return
    most = max(1, min(int(cfg["homes_minds_quiet_max"]), int(citizens * float(cfg["homes_minds_quiet_share"]))))
    from planner_people_effect import places
    most = places(s, cfg, most)                      # (0.112) each of the miserable
    if len(held) >= most:
        return
    from planner_core import _refused_wait
    from planner_stress_years import turned
    held |= turned(memory, abs_tick(s), cfg)        # (0.111) half a year of it did not help him: the burrow's turn
    held |= set(_l(sec.get("out")))                 # (0.112) or the game keeps him off them: his mark was cleared lately
    for x in quiet_rows(s, cfg):
        if x["id"] in held:
            continue
        years = (BREAK - x["longterm"]) / DRIFT[x["stress"]] / 336
        why = "; ".join(str(w) for w in _l(x.get("why"))[:3])
        p = Proposal("minds_quiet", {"type": "mind_quiet", "unit_id": x["id"], "max": most},
                     f"{x.get('name') or x['id']} is {x['stress'].replace('_', ' ')}, long-term stress "
                     f"{x['longterm']} and rising {DRIFT[x['stress']]} a day ({max(0.0, years):.1f} year(s) to "
                     f"{BREAK})" + (f", over {why}" if why else "")
                     + ": lighter days, no hauling and no bodies, his own craft, bed and hall kept", 2)
        if _refused_wait(memory, p, abs_tick(s)) is None:
            proposals.append(p)
            return


def journal_line(s: dict, memory, cfg: dict) -> list[dict]:
    """How the lighter days ended, once each (the proof whether they help)."""
    return [{"quiet_ended": r} for r in _l(_d(s.get("minds")).get("ended")) if isinstance(r, dict)][:4]
