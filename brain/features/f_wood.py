"""(0.106) Logs a dwarf can walk to, all year (with lua/ai-feat-wood.lua).

Six forts, 5 Dec 2026, 1,650 days each: 60 seasons began with three or more
felling jobs open; in 34 of them not one tree fell. The report counted an axe
out of soldiers' hands at each of those starts, and one to five civilians with
the labour, nearly always at some other job; half of all trees fell in winter,
when there is little left to gather. A new cutter made no difference (trees
fell in 12 of 28 seasons with one, in 32 of 73 without). So (inferred: no log
says what each cutter did) the cutters were not missing, they were outbid by
the work everybody does. The rules, in the order they act:

  wood_focus    while logs in reach are under the floor (planner_labor.wood_need)
                and trees are marked: the cutters do only the work details they
                were picked for. Off at wood_focus_off times the floor, when no
                tree is marked, in an alarm, or when wood_focus_max_days brought no tree
                down (then not again for wood_focus_rest_days).
                (0.110, arrivals_birds_on: 58 of 178 changes in the night of 24 Dec went back within
                28 days, 76 of them "no tree is marked", the last mark felled before the next was made)
                on at wood_focus_from of the floor, off only after wood_focus_empty_days with no
                mark, and after it is off not again for wood_focus_gap_days, but at a third of the floor.
  fell_near     the nearest reachable trees marked until wood_near_marks of
                them are open; autochop picks over the whole map. No mark is
                lifted: whose it is can't be told.
  wood_crew     a cutter who can't cut (mad, caged, a miner or hunter too)
                replaced; one more after wood_stall_days without a tree felled.
  wood_opts     (planner_labor, always run) tells the bridge wood_on.
  wood_axe      an axe forged while fewer than wood_axes_min are in the
                cutters' hands or free where they can walk.
  wood_axe_back (0.107.4) none for them, the squads hold them all (in an alarm they
                take the last) and the fort can't make one: once no danger is left,
                a soldier's goes back, however much wood there is.

A stall is counted in days with trees marked, wood short, no alarm and the
game's count of felled trees unchanged; it is said in the notes from
wood_stall_days on. Nothing here sends anyone out under an alarm, and an alarm
that could not be read counts as one.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, _has_shop, abs_tick, queued
from planner_labor import trees_this_year, wood_need

DAY = 1200
AXE_METALS = ("IRON", "BRONZE", "COPPER", "STEEL")      # the soldiers' steel last

CONFIG = {
    "wood_on": True,
    "wood_floor_min": 20,            # logs in reach, at least
    "wood_floor_beds": 20,           # ...and one for each dwarf without a bed, up to this
    "wood_floor_fuel": 10,           # ...and these while a wood furnace stands and fuel is low
    "wood_fuel_low": 10,
    "wood_floor_mood": 3,            # ...and a mood's
    "wood_near_marks": 3,            # near trees kept marked while wood is short
    "wood_near_all": 12,             # ...and never more open near the fort than this, those near a danger or cut off counted
    "wood_focus_off": 1.5,           # the cutters freed for other work at this many floors
    "wood_focus_max_days": 28,       # ...or after this long with no tree felled
    "wood_focus_rest_days": 28,
    "wood_focus_from": 0.75,         # (0.110) on under this part of the floor
    "wood_focus_empty_days": 5,      # ...off once no tree has been marked this long
    "wood_focus_gap_days": 28,       # ...and not on again sooner than this
    "wood_focus_hold_s": 120,        # real seconds between two flips
    "wood_stall_days": 14,
    "wood_axes_min": 2,
    "wood_axe_back_on": True,
    "wood_axe_back_cooldown_ticks": 3 * DAY,
    "fell_near_cooldown_ticks": 2 * DAY,
    "wood_focus_cooldown_ticks": DAY,
    "wood_crew_cooldown_ticks": 14 * DAY,
    "wood_axe_cooldown_ticks": 14 * DAY,
    "wood_opts_cooldown_ticks": 100,
}


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def section(s: dict) -> dict:
    """The bridge's `wood` section, {} when it is missing or could not be read."""
    w = s.get("wood")
    return w if isinstance(w, dict) and w and "error" not in w else {}


def calm(s: dict) -> bool:
    """No alarm, read as such (not known: not calm)."""
    return s.get("civ_alert") is False and "civ_alert" not in _d(s.get("_errors"))


def _citizens(s: dict) -> int:
    return int(_d(s.get("dwarves")).get("total") or 0)


def note_cycle(s: dict, memory, cfg: dict) -> None:
    """The stall clock: `at`, the tick from which nothing has fallen."""
    w = section(s)
    ext = memory.ext.setdefault("wood", {})
    felled = _int(w.get("trees_removed"))
    if felled is None:
        ext.pop("at", None)                      # unread: counted afresh from the next good read
        ext.pop("focus_at", None)
        return
    now = abs_tick(s)
    at = _int(ext.get("at")) if ext.get("calm") else None       # (the days up to the first calm report: not seen)
    ext["calm"] = calm(s)
    wood, floor = wood_need(s, _citizens(s), cfg)
    if at is None or now < at or ext.get("felled") != felled or not _int(w.get("open")) or wood >= floor:
        ext["at"] = now
    ext["felled"] = felled
    if not w.get("focus"):
        ext.pop("focus_at", None)
        ext.pop("focus_felled", None)
    elif "focus_at" not in ext or ext.get("focus_felled") != felled:
        ext["focus_at"], ext["focus_felled"] = now, felled


def _steady(s: dict, cfg: dict, ext: dict, on: bool, marked: int, short: int, floor: int, wood: int) -> tuple[int, int]:
    """(0.110) (marked, short) as the focus should see them: two thresholds and a gap, so the last tree felled
    before the next is marked, or a log more or less, changes nothing."""
    now = abs_tick(s)
    if on:
        if marked:
            ext.pop("focus_empty", None)
            return marked, short
        at = _int(ext.get("focus_empty"))
        if at is None or now < at:
            at = ext["focus_empty"] = now
        return (0 if now - at >= cfg["wood_focus_empty_days"] * DAY else 1), short
    ext.pop("focus_empty", None)
    off = _int(ext.get("focus_off"))
    recent = off is not None and 0 <= now - off < cfg["wood_focus_gap_days"] * DAY
    return marked, short if wood < floor * (1 / 3 if recent else cfg["wood_focus_from"]) else 0


def stalled_days(s: dict, memory) -> int:
    if _int(section(s).get("trees_removed")) is None or not calm(s):
        return 0
    at = _int(_d(getattr(memory, "ext", {}).get("wood")).get("at"))
    return max(0, (abs_tick(s) - at) // DAY) if at is not None else 0


def _focus(s, ctx, w, short, floor, wood, proposals, notes) -> None:
    from planner_switch import Switch
    cfg, now = ctx.cfg, abs_tick(s)
    ext = _d(ctx.memory.ext.get("wood"))
    on = int(w.get("focus") or 0) > 0
    picked = w.get("mode") == "OnlySelectedDoesThis"     # (else every dwarf would be marked)
    marked, fit = int(w.get("open") or 0), [c for c in _l(w.get("cutters")) if not _d(c).get("unfit")]
    if ctx.cfg.get("arrivals_birds_on", True):
        marked, short = _steady(s, cfg, ctx.memory.ext.setdefault("wood", {}), on, marked, short, floor, wood)
    since = _int(ext.get("focus_at"))
    fruitless = on and since is not None and now - since >= cfg["wood_focus_max_days"] * DAY
    rest = _int(ext.get("rest"))
    resting = rest is not None and 0 <= now - rest < cfg["wood_focus_rest_days"] * DAY
    if on and (fruitless or marked == 0 or wood >= floor * cfg["wood_focus_off"] or not fit
               or not picked or s.get("civ_alert") is True):
        want = False
    elif not on and short > 0 and marked > 0 and fit and picked and calm(s) and not resting:
        want = True
    else:
        want = None
    sw = Switch(ctx.memory, "wood_focus", hold_s=cfg["wood_focus_hold_s"], cfg=cfg)
    sw.decide(want, s, observed=on)
    if not sw.act(on):
        # a cutter named since: marked like the others
        if on and want is None and calm(s) and (w.get("focus_stale") or any(not _d(c).get("focus") for c in fit)):
            proposals.append(Proposal("wood_focus", {"type": "wood_focus", "on": True},
                                      "the woodcutters have changed since they were put on felling alone: "
                                      "the new ones too, the old ones back to all their work", 4))
        return
    if sw.state:
        why = (f"{wood} logs in reach, {floor} wanted, {marked} tree(s) marked and the {len(fit)} woodcutter(s) "
               "take other work first: only the work they were picked for until the logs are in")
    else:
        why = ("the woodcutters back to all their work: "
               + (f"no tree felled in {cfg['wood_focus_max_days']} days of felling alone" if fruitless
                  else "the alarm is up" if s.get("civ_alert") is True else "no tree is marked" if marked == 0 else "no woodcutter is fit for it" if not fit
                  else "their work detail is not only the picked ones'" if not picked
                  else f"{wood} logs in reach"))
    action = {"type": "wood_focus", "on": bool(sw.state)}
    if fruitless and not sw.state:
        action["fruitless"] = True
    proposals.append(Proposal("wood_focus", action, why, 3 if sw.state else 4))
    sw.expect("wood_focus", {"type": "wood_focus", "on": bool(sw.state)})


def can_forge_axe(s, cfg) -> bool:
    """An axe is on order at a forge, or one can be made now: forge, fuel, a smith and a bar no order claims."""
    from order_check import order_feasible
    if queued(s, {"metal_battle_axe"}) and _has_shop(_d(s.get("buildings")), "MetalsmithsForge"):
        return True
    bars = _d(_d(_d(s.get("military")).get("gear")).get("bars"))
    return any((_int(bars.get(m)) or 0) > 0 and order_feasible(
        "metal_battle_axe", s, {"material": f"INORGANIC:{m}"}, cfg)["ok"] for m in AXE_METALS)


def _axe_back(s, w, cfg, proposals, notes) -> bool:
    """The woodcutters' last axe went to a soldier in the alarm, and nothing brought it back."""
    from planner_draft_guard import danger_now
    from planner_gear_state import on
    ax = _d(w.get("axes"))
    n = {k: int(ax.get(k) or 0) for k in ("all", "claimed", "held", "free", "far")}
    if (not cfg.get("wood_axe_back_on", True) or not on(cfg, "gear_on") or ax.get("unread") or n["held"] or n["free"]
            or not n["claimed"] or n["all"] > n["claimed"] + n["far"]         # (one is being carried somewhere)
            or {"military", "buildings", "others_on_map"} & set(_d(s.get("_errors"))) or can_forge_axe(s, cfg)):
        return False
    if not calm(s) or danger_now(s, cfg)[0] in ("reach", "held"):
        notes.append("the soldiers have the woodcutters' last axe: one goes back once the danger is over")
        return True
    proposals.append(Proposal("wood_axe_back", {"type": "wood_axe_back"},
                              f"the squads have all {n['claimed']} axe(s) in reach and the fort can't make another: one back "
                              "to the woodcutters, or no tree is ever felled again", 3))
    return True


def _axe(s, w, cfg, proposals, notes) -> None:
    ax = _d(w.get("axes"))
    if not ax or ax.get("unread"):
        return
    have = int(ax.get("held") or 0) + int(ax.get("free") or 0)
    lack = cfg["wood_axes_min"] - have
    if lack <= 0:
        return
    what = (f"{have} axe(s) for the woodcutters ({ax.get('all', 0)} in the fort, {ax.get('claimed', 0)} the squads', "
            f"{ax.get('far', 0)} out of reach)")
    if queued(s, {"metal_battle_axe"}) or any(_d(p.action).get("recipe") == "metal_battle_axe" for p in proposals):
        notes.append(f"{what}: more are being forged")
        return
    bars = _d(_d(_d(s.get("military")).get("gear")).get("bars"))
    metal = next((m for m in AXE_METALS if (_int(bars.get(m)) or 0) >= lack), None)
    if not metal and not have:                       # (0.107.4) bars for one: one, rather than none
        metal = next((m for m in AXE_METALS if (_int(bars.get(m)) or 0) >= 1), None)
        lack = min(lack, _int(bars.get(metal)) or 0) if metal else lack
    if metal and _has_shop(_d(s.get("buildings")), "MetalsmithsForge"):
        proposals.append(Proposal("wood_axe", {"type": "work_order", "recipe": "metal_battle_axe", "amount": lack,
                                               "material": f"INORGANIC:{metal}"},
                                  f"{what}: forge {lack} in {metal.lower()} (a fort without wood has no beds, "
                                  "barrels or charcoal)", 3, True))
    else:
        notes.append(f"{what}: forged as soon as there is a forge and the bars")


def _wide(s, w, cfg, wood, floor, lack) -> int:
    """(0.110) How many trees farther out to mark: none is left near the fort, logs are under half of what is wanted,
    no agitated bird is about; two at a time (autochop, which found them before, is off for the wild's sake)."""
    if (not cfg.get("arrivals_birds_on", True) or w.get("v") != 2 or w.get("near_trees") != 0 or w.get("near_open")
            or wood * 2 >= floor):
        return 0
    from planner_birds import agitated
    return 0 if agitated(s, cfg) else max(0, min(lack, 2 - int(w.get("wide_open") or 0), 6 - int(w.get("wide_all") or 0)))


def quota_room(s: dict, memory, cfg: dict, w: dict) -> int | None:
    felled, cap = trees_this_year(s, memory)
    if cap:
        if _int(_d(s.get("diplomacy")).get("trees_removed")) is None or \
                _d(getattr(memory, "tree_year", None)).get("year") != _d(s.get("date")).get("year"):
            return 0                             # (how many this year is not known)
        return int(cap * cfg["tree_quota_share"]) - felled - int(w.get("open") or 0)
    return None


def _wood_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    w, cfg, memory = section(s), ctx.cfg, ctx.memory
    if not w or _int(w.get("open")) is None:
        return
    citizens = _citizens(s)
    wood, floor = wood_need(s, citizens, cfg)
    short = floor - wood
    room = quota_room(s, memory, cfg, w)
    _focus(s, ctx, w, short, floor, wood, proposals, notes)
    back = _axe_back(s, w, cfg, proposals, notes)
    if short <= 0:
        return
    if not back:
        _axe(s, w, cfg, proposals, notes)
    if not calm(s):
        notes.append(f"{wood} logs in reach, {floor} wanted: no tree is marked while the alarm is up or can't be read")
        return
    from planner_core import great_present
    if ctx.cfg.get("alarm_shutin_on", True) and great_present(s):      # (0.119 n5) the alarm down with one before the shut gates
        notes.append(f"{wood} logs in reach, {floor} wanted: no tree is marked while a great danger is outside")
        return
    # near trees first
    lack = cfg["wood_near_marks"] - int(w.get("near_open") or 0)
    if room is not None:
        lack = min(lack, room)
    wide = _wide(s, w, cfg, wood, floor, lack)
    lack = wide or min(lack, int(w.get("near_trees") or 0))
    if _int(w.get("near_all")) is not None:          # (0.107) marks are never lifted: they mustn't pile up
        most = cfg["wood_near_all"]
        # (0.107.3) all of them cut off or by a danger and no tree down for weeks: a second lot, or
        # those marks nobody can cut end the felling near the fort for good
        if not int(w.get("near_open") or 0) and stalled_days(s, memory) >= cfg["wood_stall_days"]:
            most *= 2
        lack = min(lack, most - w["near_all"])
    if lack > 0:
        proposals.append(Proposal("fell_near", {"type": "fell_near", "count": lack, **({"wide": True} if wide else {})},
                                  f"{wood} logs in reach, {floor} wanted, and no tree near the fort is left: mark the "
                                  f"{lack} nearest beyond" if wide else
                                  f"{wood} logs in reach, {floor} wanted, and {w.get('near_open') or 0} of the "
                                  f"{w.get('open')} marked tree(s) near the fort: mark {lack} close by", 3))
    # who cuts
    days = stalled_days(s, memory)
    stalled = days >= cfg["wood_stall_days"]
    rows = [_d(c) for c in _l(w.get("cutters"))]
    unfit = [c for c in rows if c.get("unfit")]
    fit = len(rows) - len(unfit)
    ax = _d(w.get("axes"))
    axes = int(ax.get("held") or 0) + int(ax.get("free") or 0)
    if stalled:
        jobs = ", ".join(str(c.get("unfit") or c.get("job") or "no job") + ("" if c.get("axe") else ", no axe")
                         for c in rows[:4])
        notes.append(f"no tree felled in {days} days with {w.get('open')} marked ({w.get('near_open') or 0} near, "
                     f"{w.get('taken') or 0} taken): {len(rows)} woodcutter(s) ({jobs or 'none'}), {axes} axe(s) for them")
    if w.get("mode") != "OnlySelectedDoesThis":
        return                                   # (yours, or everybody's: left as it is)
    if unfit and axes > 0:
        proposals.append(Proposal("wood_crew", {"type": "wood_crew", "want": max(1, min(axes, len(rows)))},
                                  f"{len(unfit)} of {len(rows)} woodcutter(s) can't cut "
                                  f"({', '.join(sorted({str(c['unfit']) for c in unfit}))}): others on it", 3))
    elif stalled and axes > fit and fit < max(3, citizens // cfg["dwarves_per_woodcutter"] + 1):
        proposals.append(Proposal("wood_crew", {"type": "wood_crew", "want": fit + 1},
                                  f"no tree felled in {days} days with {w.get('open')} marked: one more woodcutter", 4))


def record(action: dict, reply: dict, memory, now) -> None:
    if _d(action).get("type") == "wood_focus" and action.get("on") is False and _d(reply).get("ok") is True:
        memory.ext.setdefault("wood", {})["focus_off"] = int(now)
    if _d(action).get("type") == "wood_focus" and action.get("fruitless") and _d(reply).get("ok") is True:
        memory.ext.setdefault("wood", {})["rest"] = int(now)


FEATURE = {
    "name": "wood",
    "config": CONFIG,
    "rules": [("needs", _wood_rule)],
    "classes": {"wood_focus": "survival", "fell_near": "survival", "wood_crew": "survival", "wood_axe": "survival",
                "wood_axe_back": "survival",
                "wood_opts": "survival"},
    "sections": {"wood": {}},
    "words": {"wood_focus": "woodcutters to the trees", "fell_near": "fell trees near the fort",
              "wood_crew": "name woodcutters", "wood_opts": "wood rules on or off",
              "wood_axe_back": "an axe back to the woodcutters"},
    "themes": {"wood_focus": "wood for the fort", "fell_near": "wood for the fort", "wood_crew": "wood for the fort",
               "wood_axe": "axes for the woodcutters", "wood_axe_back": "axes for the woodcutters", "wood_opts": "wood for the fort"},
    "limit_exempt": ["wood_opts"],
    "note_cycle": note_cycle,
    "record": record,
}
