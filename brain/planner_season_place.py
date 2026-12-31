"""planner_season_place (0.109, s1): the season's hall takes the next building place that comes free.

Until 0.108 `raise:<hall>` was +3 in the ladder, and the ladder is looked at only once a
place is free and no need is open: on the 124 reports of 5 Dec it changed nothing. The
journals of the same runs show an ordinary level started in nearly every season, so places
do come free; they went to whatever asked first (storage, rooms ahead of need, one more
workshops level). Now the season's hall has the next one:

  hall()     the hall itself, or why it can't come now (season.pick asks this too: what
             can't be built is no choice)
  choose()   planner_building's ladder: the season's hall before the ladder's best and
             before what is only ahead of need; never before a need
  hold()     (the features' filter stage) one free place kept for it: other rules' expansion
             levels wait, seasons_place_hold_days at most. It isn't proposed at all while a
             survival or defence level waits for the place
  book()     (note_cycle) dug out: its wish is met

One hall a season, an ordinary level in one of the fort's own places: no urgent mark, no
extra place; its one action, once the limit has held it seasons_place_wait cycles, goes
beside the cycle's own (planner_upkeep.Slots), so no other step is put off for it. The ruler's own place (ruler_place.py, 0.109) is beside these: a lease of the
same kind under way counts as the season's hall, and a ruler's step is never held here.
"""

from __future__ import annotations

import math

import masterplan
from culture import new_history, profile_from
from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_core import (TICKS_PER_DAY, TICKS_PER_YEAR, Proposal, _real_locations, _refused_wait, abs_tick, factor,
                          is_ranged, justice_held, level_refused, player_rules, young_fort)
from planner_growth import GROWTH, GROWTH_MAX, GROWTH_ZONES, growth_wait, growth_want, jail_plan, tavern_factor

__all__ = ["hall", "cannot", "wish", "rests", "choose", "hold", "book"]

WORDS = {"tavern": "tavern", "library": "library", "temple": "temple", "garden": "statue garden",
         "great hall": "great hall", "memorial": "memorial hall", "barracks": "barracks", "archery": "archery range",
         "jail": "jail"}


def on(cfg) -> bool:
    return _d(cfg).get("seasons_on") is True and _d(cfg).get("seasons_place_on") is True


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def free_places(s: dict) -> int:
    pr = _d(s.get("projects"))
    if "error" in pr or "projects" in _d(s.get("_errors")):
        return 0
    return max(0, int(pr.get("max_open") or 2) - len(_open(s)))


def _under_way(kind: str, open_: list) -> bool:
    return any(p.get("kind") == ("dining" if kind == "great hall" else kind) for p in open_)


def hall(kind: str, s: dict, traits: dict, cfg: dict, memory) -> tuple[dict | None, str]:
    """(the start_project action, its reason), or (None, why it can't come now). The first of
    its kind, or one more than the fort's size and sliders ask for (planner_growth.growth_want)."""
    no = level_refused(s, kind, cfg)
    if no:
        return None, no
    err = _d(s.get("_errors"))
    if any(k in err for k in ("buildings", "locations", "dwarves", "projects")):
        return None, "the fort's rooms could not be read"
    if young_fort(s, cfg):
        return None, "the fort is young"
    if _under_way(kind, _open(s)):
        return None, "one is being built"
    now = abs_tick(s)
    from planner_pieces_wait import held as pieces_held      # (0.119)
    if ("dining" if kind == "great hall" else kind) in pieces_held(s, memory):
        return None, "the halls already dug wait for their furniture"
    if memory is not None:
        import phases
        from learning import held_levels
        why = held_levels(memory, now).get(kind) or phases.held_kinds(memory, now).get(kind)
        if why:
            return None, str(why)
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    soldiers = int(_d(s.get("military")).get("soldiers") or 0)
    zones = _d(_d(s.get("buildings")).get("zones"))
    loc = _d(s.get("locations"))
    act = {"type": "start_project", "kind": kind}
    if kind in GROWTH:
        where = GROWTH[kind][0]
        have = (int(zones.get(where) or 0) if kind in GROWTH_ZONES
                else _real_locations(_d(loc.get("count")), where, memory, _l(loc.get("list"))))
        from planner_cells import enabled, wanted

        planned_cells = kind == "jail" and enabled(cfg)
        want = wanted(traits, citizens) if planned_cells else growth_want(kind, traits, citizens, soldiers)
        if have >= (want if kind == "jail" and have else min(GROWTH_MAX, want + 1)):
            return None, f"{have} stand{'s' if have == 1 else ''} already, enough for {citizens} dwarves"
        if have:
            why = growth_wait(memory, kind, now, cfg) if memory is not None else ""
            if why:
                return None, why
            act["growth"] = True
        if citizens < cfg["seasons_place_min_dwarves"]:
            return None, f"only {citizens} dwarves"
        if kind == "tavern":
            act["tables"] = max(4, min(20, math.ceil(citizens / 10 * tavern_factor(traits))))
        elif kind == "library":
            act["bookcases"] = 6
        elif kind == "temple":
            act["size"] = "grand" if (traits.get("piety", 0) or 0) >= 100 else "shrine"
        elif kind == "barracks":
            act["beds"] = 20 if have else max(4, min(20, math.ceil(citizens / 10 * factor(traits, "militarism") / 2)))
        elif kind == "archery":
            bows = sum(int(q.get("members") or 0) for q in _l(_d(s.get("military")).get("squads"))
                       if isinstance(q, dict) and is_ranged(q))
            if not bows:
                return None, "no crossbow squad to train there"
            act.update(lanes=max(1, min(3, -(-bows // 4))), length=12)
        elif kind == "jail":
            plan = jail_plan(traits, cfg, citizens)
            if not plan or not justice_held(s):
                return None, "nobody to fill the cells"
            act["cells"] = max(1 if planned_cells else 2, min(8, want - have)) if have else plan["cells"]
        return act, (f"the season's choice, the next building place: {'another' if have else 'the first'} {WORDS[kind]} "
                     f"for {citizens} dwarves")
    if memory is None:
        return None, "nothing is remembered of this fort"
    if kind == "memorial":
        from planner_building_stores import memorial_due
        profile = profile_from(traits, memory.culture or new_history())
        if not profile["memorials"]:
            return None, "no slain beast to remember"
        if not memorial_due(s, memory, player_rules(s)):
            return None, "the last memorial is too fresh (Rules tab)"
        act["name"] = profile["memorials"][0]
        return act, f"the season's choice, the next building place: a memorial hall for {act['name']}"
    # set pieces: the season asks for one, so neither idle hands nor a care for looks is
    # needed (good_times); fed, watered and safe is (rests), and the wait since the last one
    if citizens < cfg["garden_min_citizens" if kind == "garden" else "great_hall_min_citizens"]:
        return None, f"only {citizens} dwarves"
    last = memory.last_garden_tick
    if isinstance(last, int) and 0 <= now - last < cfg["garden_every_years"] / factor(traits, "grandeur") * TICKS_PER_YEAR:
        return None, "the last set piece is too fresh"
    if kind == "garden":
        from planner_building_rooms import garden_name
        act["name"] = garden_name(s, memory)
        return act, f"the season's choice, the next building place: a statue garden, The {act['name']} Garden"
    if not zones.get("DiningHall") or not masterplan.open_slot(memory, "great hall"):
        return None, "the plan keeps no place for one"
    tables = max(20, min(90, citizens // 2))
    return ({"type": "start_project", "kind": "dining", "tables": tables, "set_piece": "great hall"},
            f"the season's choice, the next building place: the plan's great hall, {tables} tables")


def cannot(state: dict, memory, cfg: dict | None = None) -> dict:
    """{hall: why it can't come this season}, for season.pick; {} with the switch off. What
    can't be judged (an old or partial report) is left to choose."""
    cfg = cfg or PLANNER_CONFIG
    if not on(cfg):
        return {}
    from season import RAISE
    out = {}
    try:
        from digest import normalize
        s = normalize(state)
        traits = _d(_d(s.get("settings")).get("traits"))
    except Exception:  # noqa: BLE001
        return {}
    if any(k in _d(s.get("_errors")) for k in ("buildings", "locations", "dwarves", "projects")):
        return {}
    for kind in RAISE:
        try:
            act, why = hall(kind, s, traits, cfg, memory)
        except Exception:  # noqa: BLE001
            continue
        if act is None:
            out[kind] = why
    return out


def wish(s: dict, cfg: dict, memory) -> dict | None:
    """The season's choice while its hall is still to come ({choice, until, ...}), or None."""
    if not on(cfg) or memory is None:
        return None
    import season
    now = abs_tick(s)
    sc = season.active(memory, now)
    if not str(sc.get("choice") or "").startswith("raise:"):
        return None
    met = sc.get("met")
    return None if met and not (isinstance(met, int) and met > now) else sc      # (met later than now: an older save)


def rests(s: dict, cfg: dict, memory) -> str:
    """Why no place is kept for a season's hall now ("" in a calm, fed fort)."""
    import season
    from planner_recovery import in_recovery
    if player_rules(s)["fort_goal"] == "maintain":
        return "the fort's goal is Maintain"
    if s.get("fps_low"):
        return "the game runs slowly"
    if _d(getattr(memory, "crisis", None)).get("why"):
        return "the fort is in crisis"
    if in_recovery(memory):
        return "the fort is recovering"
    if s.get("civ_alert") is True:
        return "the alarm is up"
    if "stocks" in _d(s.get("_errors")):
        return "the stocks could not be read"
    first = season.first_needs(s, memory, cfg)
    return str(first["why"]) if first else ""


def _kind(sc: dict) -> str:
    return sc["choice"].split(":", 1)[1]


def _hall_now(s: dict, traits: dict, cfg: dict, memory) -> tuple[dict, str] | None:
    """The season's hall, when it could take a place this cycle."""
    sc = wish(s, cfg, memory)
    if not sc or rests(s, cfg, memory):
        return None
    act, why = hall(_kind(sc), s, traits, cfg, memory)
    if act is None or _refused_wait(memory, Proposal("build", act, why, 6), abs_tick(s), s.get("bridge_version"), s) is not None:
        return None
    return act, why


def ahead_only(action: dict | None, s: dict) -> bool:
    """A level the ladder's needs ask for that nobody lacks yet: rooms while every dwarf has a
    bed, more storage beside the piles there are."""
    a, b = _d(action), _d(s.get("buildings"))
    if a.get("kind") == "bedrooms":
        return int(_d(b.get("other")).get("Bed") or 0) >= max(1, int(_d(s.get("dwarves")).get("total") or 0))
    return a.get("kind") == "storage" and int(b.get("stockpiles") or 0) > 0


def needed_behind(s: dict, cfg: dict, memory) -> str:
    """A need the ladder's one answer hides: it names rooms ahead or more storage before it looks
    at the needs below them, so the season must not read "only ahead of need" from it. The same
    tests as the ladder's own (planner_building), so nothing is waited for that it wouldn't dig."""
    import phases
    from learning import held_levels
    from planner_building_rooms import tombs_short
    from planner_core import _office_held, care_waiting
    from planner_growth import BASIC_WORKSHOPS
    b, kinds = _d(s.get("buildings")), {p.get("kind") for p in _open(s)}
    levels, shops = _d(player_rules(s)["levels"]), _d(b.get("workshops"))
    held = {**held_levels(memory, abs_tick(s)), **phases.held_kinds(memory, abs_tick(s))} if memory is not None else {}
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    if not _d(b.get("zones")).get("DiningHall") and citizens >= cfg["min_dwarves_for_dining"] and "dining" not in kinds:
        return "dining"
    if "workshops" not in kinds and any(not shops.get(w) for w in BASIC_WORKSHOPS):
        return "workshops"
    if levels.get("tombs", True) and not {"tombs"} & (kinds | set(held)) and tombs_short(s, citizens, cfg, memory) > 0:
        return "tombs"
    if not b.get("stockpiles") and "storage" not in kinds:
        return "storage"
    small = citizens >= cfg["min_dwarves_for_small_hospital"]
    if (levels.get("hospital", True) and not {"hospital"} & (kinds | set(held))
            and not _d(_d(s.get("locations")).get("count")).get("HOSPITAL")
            and (citizens >= cfg["min_dwarves_for_hospital"]
                 or (small and (_office_held(s, "CHIEF_MEDICAL_DWARF") or care_waiting(s) >= 2)))):
        return "hospital"
    return ""


def soldiers_first(s: dict, cfg: dict, memory, cands: list, kind: str):
    """The ladder's first range for a crossbow squad, or first barracks for soldiers there are:
    defence, so the season's hall doesn't go ahead of it. (action, reason) or None."""
    if kind in ("barracks", "archery") or not int(_d(s.get("military")).get("soldiers") or 0):
        return None
    return next((c for c in cands if c[0].get("kind") in ("barracks", "archery") and not c[0].get("growth")
                 and _refused_wait(memory, Proposal("build", c[0], c[1], 6), abs_tick(s), s.get("bridge_version"), s) is None),
                None)


def choose(s: dict, traits: dict, cfg: dict, memory, cands: list, need: dict | None, notes: list):
    """(action, reason) of the season's hall for the place that is free now, or None: the
    ladder goes on as it did. `need` is the level the fort needs, `cands` the ladder's."""
    got = _hall_now(s, traits, cfg, memory)
    if not got or wish(s, cfg, memory).get("let_go"):
        return None
    first = need.get("kind") if need is not None and not ahead_only(need, s) else needed_behind(s, cfg, memory)
    if first:
        notes.append(f"the season's {_kind(wish(s, cfg, memory))} waits: the {first} level is needed first")
        return None
    arms = soldiers_first(s, cfg, memory, cands, _kind(wish(s, cfg, memory)))
    if arms:
        notes.append(f"the season's {_kind(wish(s, cfg, memory))} waits: the soldiers' first {arms[0]['kind']} goes first")
        return arms
    if need is not None:
        notes.append(f"the season's {_kind(wish(s, cfg, memory))} goes ahead of the {need.get('kind')} level, "
                     "which is only ahead of need")
    # the ladder's own level of this kind knows more (a god's temple, its size): that one
    own = next((c for c in cands if (c[0].get("set_piece") or c[0].get("kind")) == _kind(wish(s, cfg, memory))
                and _refused_wait(memory, Proposal("build", c[0], c[1], 6), abs_tick(s), s.get("bridge_version"), s) is None), None)
    act, why = own or got
    s.pop("_character_slot", None)              # (its own hold: hold() below)
    return dict(act), why if own is None else f"{why} (the season's choice)"


def is_mine(p, s: dict, cfg: dict, memory) -> bool:
    """The start of the season's hall (planner_upkeep's slots: held a few cycles by the action
    limit, it goes beside the others, once a season: no step of the fort's is put off for it)."""
    a = _d(p.action)
    if p.rule != "build" or a.get("type") != "start_project" or a.get("urgent"):
        return False
    sc = wish(s, cfg, memory)
    return bool(sc) and (a.get("set_piece") or a.get("kind")) == _kind(sc)


def _waits(p, s: dict) -> bool:
    """An ordinary level another rule wants that can wait for the season's hall."""
    a = _d(p.action)
    if a.get("urgent") or a.get("need") or a.get("mood") or a.get("ruler") or a.get("crossbows"):
        return False
    from hold_classes import EXPANSION, step_class
    return step_class(p) == EXPANSION or (p.rule == "build" and ahead_only(a, s))


def hold(s: dict, ctx, proposals: list, notes: list) -> None:
    """The filter stage: see the module's text."""
    cfg, memory = ctx.cfg, ctx.memory
    sc = wish(s, cfg, memory)
    if not sc:
        return
    kind, free = _kind(sc), free_places(s)
    got = _hall_now(s, ctx.traits, cfg, memory)
    if not got:
        why = rests(s, cfg, memory) or hall(kind, s, ctx.traits, cfg, memory)[1]
        notes.append(f"the season's {kind} waits: {why}")
        return
    if free == 0:
        notes.append(f"the next building place that comes free is the season's: {kind}")
        return
    mine = [p for p in proposals if is_mine(p, s, cfg, memory)]
    if not mine or sc.get("let_go"):            # not on offer (a need, a digging backlog): nobody waits for it
        sc.pop("free_since", None)
        return
    others = [p for p in proposals if _d(p.action).get("type") == "start_project" and p not in mine
              and not any(_d(p.action).get(k) for k in ("need", "mood", "ruler", "crossbows"))
              and _d(p.action).get("kind") not in ("farms", "were_cells")]         # (places of their own)
    needs = [p for p in others if not _waits(p, s) and _refused_wait(memory, p, abs_tick(s), s.get("bridge_version"), s) is None]
    twin = [p for p in others if p.action.get("kind") == mine[0].action.get("kind")]
    if len(needs) >= free or twin:              # survival and defence first: whatever slot or cooldown they still wait for
        proposals[:] = [p for p in proposals if p not in mine]
        sc.pop("free_since", None)
        notes.append(f"the season's {kind} waits for what is needed first: "
                     + ", ".join(sorted({f"{p.action.get('kind')} ({p.rule})" for p in needs + twin})))
        return
    since = sc.get("free_since")
    if not isinstance(since, int) or since > abs_tick(s):
        since = sc["free_since"] = abs_tick(s)
    if abs_tick(s) - since > cfg["seasons_place_hold_days"] * TICKS_PER_DAY:
        sc["let_go"] = True                     # this season's wish goes: the ladder and the others as ever
        notes.append(f"the season's {kind} has not begun in {cfg['seasons_place_hold_days']} days with a place free: "
                     "the others wait no longer")
        return
    late = sorted((p for p in others if _waits(p, s)), key=lambda p: p.priority)[free - len(needs) - 1:]
    if late:
        proposals[:] = [p for p in proposals if p not in late]
        notes.append(f"the last building place is the season's ({kind}): "
                     + ", ".join(sorted({f"{p.action.get('kind')} ({p.rule})" for p in late})) + " wait")


def book(s: dict, memory, cfg: dict) -> None:
    """note_cycle: the season's wish is met once its hall is dug out (a dig given up is no hall).
    A great hall reads as any dining level: the plan's own place, filled, ends that wish (hall())."""
    sc = wish(s, cfg, memory)
    if not sc or "projects" in _d(s.get("_errors")) or not isinstance(_d(s.get("projects")).get("open"), list):
        return
    kind = _kind(sc)
    if kind != "great hall" and _under_way(kind, [p for p in _open(s) if p.get("phase") != "dig"]):
        sc["met"] = abs_tick(s)
        sc.pop("free_since", None)
    elif not free_places(s) or rests(s, cfg, memory):
        sc.pop("free_since", None)
