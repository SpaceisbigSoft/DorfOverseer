"""The great works on the ruler's menu (0.109): each has a switch of its own that is off as shipped, or is run by
rules; a lease puts that one switch on, for this fort only.

    row(kind, s, memory, cfg)       the menu's row, None where this fort can't have it (or the rules do it)
    VALUES[measure](s, memory)      how the report shows it done
    apply(s, memory, cfg)           before each plan: which works are switched on; the config for that plan
    closers(s, memory, cfg)         the steps that close a work off
    mine(p, memory)                 is this step a work's? It then goes in the ruler's slot (ruler_place.split)
    owner_off / lost                the stop signs of a lease
    progress(s, memory, kind)       (what changes when it moves on, in words)

No plan can drop a work half done. A work is entered in memory.ext["ruler_slot"]["works"] with its lease:
  on        its lease is open (or held back by danger)
  closing   its lease is over and something is begun: the switch stays on until the work is whole. After
            ruler_work_close_days, or at the owner's word, one still being dug is called off by the bridge
            (retired: its designations taken back, its gates shut); one with its gates in place is always finished
  kept      it is whole and needs its switch to be tended (the fall's gates, the ambush's watch)
What was never begun is forgotten at once. This holds with the ruler switched off too. A section that can't be
read changes nothing: not known is never "nothing there".
"""

from __future__ import annotations

import ruler_offers
from digest import _d, _l
from ruler_place import danger, side

__all__ = ["KINDS", "CONFIG", "VALUES", "TABLE", "row", "phase", "apply", "closers", "mine", "record", "owner_off", "lost",
           "progress", "entries"]

DAY = 1200
CONFIG = {
    "ruler_works_on": True,             # the great works may stand on the menu; off: what is begun is called off or
                                        # finished, and nothing is tended any more (a fall shut, an ambush disarmed)
    "ruler_works_rows": 2,              # so many of them at a time
    "ruler_mist_if_on": True,           # (0.111, 8.6) the mist fall is on the menu only where the forts may build one (`mist_on`, off until a
                                        # game has shown it); there it waits for his word. Off: his lease switches it on by itself
    # (0.118) his lease switched on what ships off until a game has shown it: magma let in, a slab over a beast, a baited room,
    # levels to a drawn plan. True: as before
    "ruler_trial_works_on": False,
    "ruler_work_close_days": 168,       # a lease over: so long to bring what is begun to its end
}
# kind: (title, measure, deadline, (hands, stone, wood, days), more stop signs). Deadlines are guesses, generous
# ones: none of these has been seen finished in a real fort yet (docs/ruler-catalog.md)
TABLE = {
    "mist": ("A waterfall of mist by a hall", "mist_falls", 300, (4, 10, 0, 180), ["site_lost", "haul_worse"]),
    "magma": ("A magma forge hall", "magma_halls", 350, (5, 20, 0, 220), ["site_lost", "haul_worse"]),
    "nature": ("A hall towards the land", "nature_halls", 250, (4, 20, 5, 140), ["site_lost", "haul_worse"]),
    "plan": ("The fort drawn whole", "plan_rooms", 350, (3, 0, 0, 150), ["site_lost"]),
    "depot": ("A trade depot inside a gate", "inner_depots", 350, (4, 20, 5, 200), ["site_lost", "haul_worse"]),
    "ambush": ("A falling slab for a great beast", "ambushes", 300, (3, 10, 0, 150), ["site_lost"]),
    "bait": ("A baited cage-trap room", "bait_rooms", 200, (3, 5, 10, 90), ["site_lost"]),
    # (0.110 8.6) seen built, in A, B and C: 77 to 149 days
    "landmark": ("A landmark hall", "landmarks", 260, (3, 20, 5, 120), ["site_lost", "haul_worse"]),
}
PROVEN = ("landmark",)                                # finished in real forts: outside ruler_works_rows' count
KINDS = tuple(TABLE)
SWITCH = {"mist": {"mist_on": True}, "magma": {"magma_forge_on": True}, "plan": {"grandplan_on": True},
          "depot": {"depot_where": "inside"}, "ambush": {"ambush_on": True}, "bait": {"bait_on": True}}
TRIALS = ("magma", "plan", "ambush", "bait")           # (the mist fall has its own key; most forts dig a depot inside by themselves)
KEPT = ("mist", "plan", "ambush", "bait")
RULES = {"waterworks_mist": "mist", "waterworks_magma": "magma", "grand_plan": "plan", "inner_depot": "depot",
         "depot_parts": "depot", "ambush_build": "ambush", "ambush_parts": "ambush", "bait_room": "bait", "bait_parts": "bait",
         "landmark_sites": "nature", "landmark": "nature", "landmark_step": "nature"}     # (or "landmark": _hall_kind)
SAFETY = ("shut", "retire", "recheck", "reopen")      # water_work's flags that are never held back
DRY = ("planned", "digging")                          # a water work with rock still between it and its water (or magma)
AGAIN = 336 * DAY                                     # a place refused is looked for again after a year
FALL = 2                                              # levels the river must lie over a hall (ai-waterworks-mist MIST_FALL_MIN)


# (kept local: no nan, no number past belief)
def _num(v):
    return v if type(v) in (int, float) and v == v and abs(v) < 1e12 else None


def _bad(s, *names) -> bool:
    errors = _d(_d(s).get("_errors"))
    return any(n in errors or not isinstance(_d(s).get(n), dict) or "error" in s[n] for n in names)


def _tick(s) -> int:
    from planner_core import abs_tick
    return abs_tick(s)


def _full(cfg) -> dict:
    from planner_core import PLANNER_CONFIG
    return {**PLANNER_CONFIG, **_d(cfg)}


def entries(memory) -> dict:
    """The works entered, by kind; makes nothing."""
    slot = _d(_d(getattr(memory, "ext", None)).get("ruler_slot"))
    return {k: e for k, e in _d(slot.get("works")).items() if k in TABLE and isinstance(e, dict)}


# --- what the report shows ----------------------------------------------------------------

def _water(s) -> dict | None:
    ww = _d(s).get("waterworks")
    return None if _bad(s, "waterworks") or "works" not in ww else ww


def _water_rows(s, kind) -> list | None:
    """The works of the ruler's sort still standing (a one-pit magma workshop is the fort's own)."""
    ww = _water(s)
    if ww is None:
        return None
    return [r for r in _d(ww["works"]).values() if isinstance(r, dict) and r.get("kind") == kind
            and r.get("stage") != "retired" and (kind != "magma" or r.get("style") == "hall")]


def _section(s, name, key) -> dict | None:
    return None if _bad(s, name) or not isinstance(s[name].get(key), str) else s[name]


def _landmark(memory, kind="nature") -> dict | None:
    """The landmark under way for the ruler's hall by the land, or for his landmark (marked `row`)."""
    from planner_design import active_landmark
    e = active_landmark(memory)
    return e if isinstance(e, dict) and e.get("ruler") is True and e.get("row", "nature") == kind else None


def _hall_kind(memory) -> str:
    """Whose steps the landmark rules' are now: one landmark is under way at a time."""
    return "landmark" if "landmark" in entries(memory) and _landmark(memory, "nature") is None else "nature"


def _stands(memory) -> bool:
    return _d(_d(_d(getattr(memory, "ext", None)).get("stairsite")).get("nature")).get("hall") == "stands"


def phase(s, memory, kind) -> str:
    """"none" (nothing begun), "begun", "done" (whole and safe), "unknown"."""
    if kind in ("mist", "magma"):
        rows = _water_rows(s, kind)
        if rows is None:
            return "unknown"
        return "none" if not rows else "done" if all(r.get("stage") == "done" for r in rows) else "begun"
    if kind in ("ambush", "bait"):
        d = _section(s, kind, "state")
        if d is None:
            return "unknown"
        if d["state"] in ("none", "refused", "spoilt") or d.get("given_up"):
            return "none"
        return "begun" if d["state"] == "building" else "done"
    if kind == "plan":                  # (a plan drawn is whole: its rooms are the fort's levels, its voids go ring by ring)
        d = _section(s, "grand_plan", "step")
        return "unknown" if d is None else "done" if d["step"] in ("build", "void") else "none"
    if kind == "depot":
        d = _section(s, "inner_depot", "step")
        if d is None:
            return "unknown"
        return "none" if not d.get("inside") else "done" if d["step"] == "done" else "begun"
    if kind == "landmark":
        had, built = _d(entries(memory).get(kind)).get("had"), ruler_offers.landmarks_built(s, memory)
        if type(had) is int and type(built) is int and built > had:
            return "done"
        return "begun" if _d(_landmark(memory, kind)).get("status") == "building" else "none"
    if kind == "nature":
        if _stands(memory):
            return "done"
        return "begun" if _d(_landmark(memory)).get("status") == "building" else "none"
    return "unknown"


def _count(kind):
    def read(s, memory):
        at = phase(s, memory, kind)
        return None if at == "unknown" else int(at == "done")
    return read


def _mist(s, _memory):
    rows = _water_rows(s, "mist")
    return None if rows is None else sum(1 for r in rows if r.get("stage") == "done" and not r.get("shut"))


def _plan_rooms(s, _memory):
    d = _section(s, "grand_plan", "step")
    return None if d is None else sum(int(_num(_d(lv).get("used")) or 0) for lv in _l(d.get("levels")))


VALUES = {"mist_falls": _mist, "magma_halls": _count("magma"), "nature_halls": _count("nature"), "plan_rooms": _plan_rooms,
          "inner_depots": _count("depot"), "ambushes": _count("ambush"), "bait_rooms": _count("bait"),
          "landmarks": ruler_offers.landmarks_built, "missions_home": ruler_offers.missions_home}


# --- may it be chosen? --------------------------------------------------------------------

def owner_off(s, kind) -> bool:
    """Switched off on the owner's Rules tab, or in his Design settings."""
    from planner_core import player_rules
    rules, settings = player_rules(s), _d(_d(s).get("settings"))
    if kind in ("mist", "magma"):
        return not rules["water_works"] or kind == "magma" and not rules["magma_workshops"]
    if kind in ("ambush", "bait"):
        return not rules["fortify_entrances"]
    if kind in ("nature", "landmark"):
        from planner_design import LANDMARK_MODES, mode_of
        return mode_of(s) not in LANDMARK_MODES or settings.get("landmark_pace") == "never"
    return False


def _shops(s, *names) -> list:
    from planner_core import _has_shop
    words = {"Masons": "no stoneworker's shop", "Mechanics": "no mechanic's shop"}
    return [words[n] for n in names if _bad(s, "buildings") or not _has_shop(s["buildings"], n)]


def _place_no(s, ident, now) -> tuple[bool, str]:
    """(never here, why not now) from the bridge's own last answer about a place for this water work."""
    r = _d(_d(_water(s)).get("refused")).get(ident)
    if not isinstance(r, dict):
        return False, ""
    if r.get("permanent") and not ident.startswith("magma:") or (_num(r.get("retired")) or 0) >= 2:
        return True, ""
    if ident.startswith("magma:") and not r.get("hall") and not r.get("retired"):
        return False, ""                    # (the one-pit workshop's refusal: a hall is led another way)
    at = r.get("tick")
    if r.get("later") or type(at) is not int or not 0 <= now - at < AGAIN:
        return False, ""
    return False, f"no place for it: {r.get('why')}"


def _other_water(s, memory, cfg) -> str:
    from planner_water import irrigation_wanted, pump_wanted
    for r in _d(_water(s)["works"]).values():
        if _d(r).get("stage") not in ("done", "retired", "running"):
            return "another water work is under way"
    return "the fort needs a water work of its own first" if _needed(s, memory, cfg, irrigation_wanted, pump_wanted) else ""


def _needed(s, memory, cfg, irrigation, pump) -> bool:
    """Does the fort itself wait for a water work it can't live well without (and was not refused one)?"""
    from planner_core import player_rules
    no = _d(_d(_water(s)).get("refused"))
    # (0.112) with the config: only a fort short of plots waits for one (irrigation_short_only_on). Without it a failed soil
    # search alone kept every water work off his menu, and called one under way off, in a fort with plots enough
    return bool(irrigation(s, memory, cfg) and player_rules(s)["irrigation"] and "irrigation" not in no
                or pump(s, cfg) and "pump" not in no)


def _mist_row(s, memory, cfg, n, now):
    from planner_water import river_found
    if _water(s) is None or _bad(s, "water") or not river_found(s, cfg) or n < cfg["mist_min_citizens"]:
        return None
    w, low = s["water"], _num(_d(_d(s.get("map")).get("dwarves")).get("z_bottom"))
    from_z = [_num(_d(b.get("nearest")).get("z")) for b in _l(w.get("bodies")) + _l(w.get("waters")) if isinstance(b, dict)
              and (b.get("kind") == "river" or b.get("flow") == "flowing")]
    if low is None or not any(z is not None and z - low >= FALL for z in from_z):
        return None                         # the river must lie over a level where dwarves are
    never, why = _place_no(s, "mist", now)
    if never:
        return None
    return {"why": "a river runs above the halls; dwarves who walk through its mist are glad of it",
            "block": [why, _other_water(s, memory, cfg), "the river is frozen" if w.get("frozen_river") else "",
                      *_shops(s, "Masons", "Mechanics")]}


def _magma_row(s, memory, cfg, n, now):
    import planner_magma_forge as forge
    from planner_core import _traits
    from planner_water import magma_shop_wanted
    if _water(s) is None or _bad(s, "water", "buildings") or n < 30 or (_traits(s).get("engineering", 0) or 0) <= -150:
        return None
    shop, source = magma_shop_wanted(s), forge.choice(s)
    if not shop or not source:
        return None
    never, why = _place_no(s, f"magma:{shop}", now)
    if never:
        return None
    return {"why": f"forges fed by the magma {source}: no more coal burnt for metal",
            "block": [why, _other_water(s, memory, cfg), *_shops(s, "Masons", "Mechanics")]}


def _outside_row(kind):
    def make(s, memory, cfg, n, now):
        from planner_bait import _avoiders, _gated
        from planner_core import _traits
        from planner_siege_lane import lane_quiet
        d = _section(s, kind, "state")
        if d is None or d["state"] == "spoilt" or d.get("given_up") or n < cfg[f"{kind}_min_citizens"]:
            return None
        great = _avoiders(s)
        why = (f"{great[0]} is about, and no cage trap holds it" if great else "no cage trap holds a forgotten beast or a titan") \
            if kind == "ambush" else "a table behind four cage traps outside, for giants and other breakers"
        return {"why": why, "block": [
            f"no place for it: {d.get('why')}" if d["state"] == "refused" and (_num(d.get("retry_ticks")) or 0) > 0 else "",
            "" if _gated(s) else "not every way in shuts: it would call a beast in",
            "" if lane_quiet(s, memory, _traits(s), cfg) else "not quiet outside", *_shops(s, "Masons", "Mechanics")]}
    return make


def _plan_row(s, memory, cfg, n, now):
    d = _section(s, "grand_plan", "step")
    if d is None or d["step"] not in ("compose", "none") or n < cfg["grandplan_min_citizens"]:
        return None
    return {"target": 2, "why": "new levels would stand on one staircase in one design, round a great void",
            "block": [f"no place for it: {d.get('why')}" if d["step"] == "none" else ""]}


def _depot_row(s, memory, cfg, n, now):
    import customs
    from masterplan import underground_only
    from planner_core import _traits
    from planner_depot import wanted
    d, traits = _section(s, "inner_depot", "step"), _traits(s)
    if d is None or cfg.get("depot_on") is not True or cfg.get("depot_where") != "auto" or d.get("inside") \
            or n < cfg["depot_min_citizens"] or customs.has(traits, "hidden_hold") or underground_only(traits) \
            or wanted(traits, memory, cfg)[0]:
        return None                         # (most forts dig one by their own rules)
    return {"why": "the market stands open; inside, merchants and goods sit out a siege behind a gate",
            "block": [str(d.get("why") or "no place for it") if d["step"] == "none" or d.get("waiting") else "",
                      *_shops(s, "Mechanics")]}


def _nature_row(s, memory, cfg, n, now):
    import nature
    from planner_design import active_landmark, nature_kinds
    from ruler_place import own_project
    lies, one_deep = nature.seen(s), ruler_offers.halls(memory)
    halls = [k for k in nature_kinds(memory) if k in one_deep]      # (0.118: only drawings of a depth the forts have finished)
    if not lies or not halls or cfg.get("stairsite_nature", True) is False:
        return None
    mine = _d(_d(_d(getattr(memory, "ext", None)).get("stairsite")).get("nature"))
    best = mine if mine.get("kind") in nature.KINDS and "dist" in mine else max(lies, key=lambda r: nature.RARE[r["kind"]])
    return {"why": f"{nature.words(best)}: the hall lies towards it and takes its name"[:100],
            "params": {"hall": halls[:4]},
            "block": ["a landmark is under way" if active_landmark(memory) else "",
                      "the ruler's last building work is not finished" if own_project(s) else ""]}


MAKERS = {"mist": _mist_row, "magma": _magma_row, "nature": _nature_row, "plan": _plan_row, "depot": _depot_row,
          "ambush": _outside_row("ambush"), "bait": _outside_row("bait"), "landmark": ruler_offers.landmark}


def offered(kind, cfg) -> bool:
    """Do the settings let this kind stand on the menu at all?"""
    cfg = _d(cfg)
    return (cfg.get("ruler_works_on", True) is True and not (kind in TRIALS and cfg.get("ruler_trial_works_on") is not True)
            and not (kind == "mist" and cfg.get("ruler_mist_if_on") is True and cfg.get("mist_on") is not True))


def row(kind, s, memory, cfg) -> dict | None:
    """{"now", "target", "why", "block"[, "params"]}, or None: this fort can't have it, has it, or its rules do it."""
    cfg = _full(cfg)
    if cfg.get("ruler_works_on") is not True or not offered(kind, cfg) or owner_off(s, kind):
        return None
    if kind == "mist" and cfg.get("ruler_mist_if_on") is True:
        pass
    elif kind in SWITCH and kind != "depot" and all(cfg.get(k) == v for k, v in SWITCH[kind].items()):
        return None                         # switched on for every fort: the rules do it
    now, n = _tick(s), _num(_d(s.get("dwarves")).get("total")) or 0
    if phase(s, memory, kind) != "none":
        return None
    r = MAKERS[kind](s, memory, cfg, n, now)
    if r is None:
        return None
    from planner_core import young_fort
    people, stock = _d(s.get("dwarves")), _d(s.get("stocks"))
    idle = _num(people.get("idle_free", people.get("idle_adults")))
    stone = sum(_num(stock.get(k)) or 0 for k in ("boulders", "blocks"))
    left = [k for k in entries(memory) if entries(memory)[k].get("state") == "closing"]
    peril = danger(s, memory)
    block = [f"danger: {peril}" if peril else "", "the fort is too young" if young_fort(s, cfg) else "",
             "the game runs slowly" if s.get("fps_low") else "", "the last great work is not finished" if left else "",
             # (0.118) a landmark asks for workers and miners (ruler_offers.landmark): of three built, two were begun with 0 or 1 idle
             "no hands to spare" if kind not in PROVEN and (idle is None or idle < 2) else "",
             "not enough stone" if stone < TABLE[kind][3][1] else "", *r["block"]]
    return {"now": VALUES[TABLE[kind][1]](s, memory), "target": 1, "params": {}, **r, "block": [b for b in block if b]}


# --- the switches ---------------------------------------------------------------------------

def _leases(memory) -> dict:
    book = _d(_d(getattr(memory, "ext", None)).get("ruler"))
    return {e["kind"]: e for e in _l(book.get("leases")) if isinstance(e, dict) and e.get("kind") in TABLE}


def _sync(s, memory, cfg) -> dict:
    """The entries brought up to this report; {} (and nothing written) for a fort without any."""
    on = cfg.get("ruler_mode") in ("scripted", "frozen", "live") and cfg.get("ruler_on", True) is not False
    allowed = cfg.get("ruler_works_on", True) is True
    leases, works = _leases(memory) if on and allowed else {}, entries(memory)
    if not leases and not works:
        return {}
    now, out = _tick(s), {}
    for kind in TABLE:
        lease, e = leases.get(kind), works.get(kind)
        if lease is not None:
            if kind == "landmark" and _d(e).get("id") != lease.get("id"):
                e = None                    # (the last one's count, opened again the same day)
            hall = _d(lease.get("params")).get("hall")
            out[kind] = {**(e or {}), "id": lease.get("id"), "state": "on", "at": now, **({"hall": hall} if isinstance(hall, str) else {})}
            if kind == "landmark" and type(out[kind].get("had")) is not int:
                out[kind]["had"] = ruler_offers.landmarks_built(s, memory)
            if kind in ("nature", "landmark") and _landmark(memory, kind):
                out[kind]["seen"] = True
                level = next(iter(_l(_landmark(memory, kind).get("project_ids"))), None)
                if type(level) is int:
                    out[kind]["project"] = level      # (what stands of it: ruler_honest.hall_row)
            continue
        if e is None:
            continue
        at = phase(s, memory, kind)
        if at == "none":
            continue                        # never begun, or called off: nothing of it is left to tend
        if at == "done":
            if kind in KEPT and allowed and not owner_off(s, kind):      # (0.111) your Rules tab ends the tending too
                out[kind] = {"id": e.get("id"), "state": "kept", "at": now}
            continue
        since = e.get("at") if e.get("state") == "closing" and type(e.get("at")) is int else now
        if e.get("state") == "kept":        # (being mended, or not read this time)
            out[kind] = e
        else:
            out[kind] = {**e, "state": "closing", "at": min(since, now)}
    side(memory)["works"] = out
    return out


def _his_mist(s, memory, cfg) -> bool:
    """(0.111) Where mist falls are allowed and he has them on his menu, none is begun before he chooses it. One that
    is begun or stands is not touched, nor is a fort whose ruler is off or offers no great works."""
    rows = _num(cfg.get("ruler_works_rows"))
    return (cfg.get("ruler_mist_if_on") is True and cfg.get("mist_on") is True and cfg.get("ruler_works_on") is True
            and cfg.get("ruler_mode") in ("scripted", "frozen", "live") and cfg.get("ruler_on", True) is not False
            and (rows is None or rows >= 1) and "mist" not in entries(memory) and phase(s, memory, "mist") == "none")


def apply(s, memory, cfg) -> dict:
    """The config of this one plan: the fort's own, with the works entered switched on."""
    over = {}
    for kind, e in _sync(s, memory, _d(cfg)).items():
        over.update(SWITCH.get(kind) or {})
        if kind in ("mist", "magma") and e["state"] == "on":
            over["ruler_water"] = kind
        if kind == "nature" and e["state"] == "on":
            over["ruler_nature"] = e.get("hall") or True
        if kind == "landmark" and ruler_offers.on(cfg) and e["state"] == "on" and phase(s, memory, kind) != "done":      # (one a lease)
            over["ruler_landmark"] = e.get("hall") or True
    if _his_mist(s, memory, _d(cfg)):
        over["mist_on"] = False
    over.update(ruler_offers.over(memory, cfg))
    return {**cfg, **over} if over else cfg


def _called_off(s, memory, cfg, kind, e) -> str:
    """Why a work still behind its rock is called off now, or ""."""
    if e["state"] == "closing":
        days = _num(cfg.get("ruler_work_close_days"))
        if owner_off(s, kind) or cfg.get("ruler_works_on") is not True:
            return "switched off by the owner"
        if _tick(s) - e["at"] >= (CONFIG["ruler_work_close_days"] if days is None else days) * DAY:
            return "the ruler let it go"
    if kind in ("mist", "magma") and e["state"] != "kept":
        from planner_water import irrigation_wanted, pump_wanted
        if _needed(s, memory, cfg, irrigation_wanted, pump_wanted):
            return "the fort needs a water work of its own"      # (the bridge does one at a time)
    return ""


def closers(s, memory, cfg) -> list:
    """The steps that call a work off, safety steps of the fort's: never in the ruler's slot, never held for danger."""
    from planner_core import Proposal
    out, cfg = [], _full(cfg)
    for kind, e in entries(memory).items():
        why = _called_off(s, memory, cfg, kind, e)
        if not why:
            continue
        if kind in ("mist", "magma"):
            for r in _water_rows(s, kind) or []:
                if r.get("stage") in DRY:   # (gates and levers in place: finished, or retired by the water rule itself)
                    act = {"type": "water_work", "kind": kind, "retire": True, "why": why}
                    if r.get("shop"):
                        act["shop"] = r["shop"]
                    out.append(Proposal("waterworks_shut", act, f"the ruler's work is called off ({why}): its digging taken back, "
                                                                "its gates shut", 1))
        elif kind == "ambush" and not _d(s.get("ambush")).get("trapped"):
            out.append(Proposal("ambush_arm", {"type": "ambush_disarm", "why": why}, f"the ruler's ambush is called off ({why})", 1))
            side(memory)["works"].pop(kind, None)
        elif kind == "bait":                # (nothing in it shuts, and no way leads from it into the fort)
            side(memory)["works"].pop(kind, None)
    return out


def _work_of(rule, action, memory) -> str | None:
    kind, a = RULES.get(rule), _d(action)
    if kind is None or any(a.get(k) for k in SAFETY):
        return None
    kind = _hall_kind(memory) if kind == "nature" else kind
    return kind if kind in entries(memory) else None


def mine(p, memory) -> bool:
    """A building step of a work entered here (a rescue or a gate shut is the fort's, and goes at once)."""
    return getattr(p, "priority", 0) > 0 and _work_of(getattr(p, "rule", None), getattr(p, "action", None), memory) is not None


ACTIONS = {"grand_plan": "plan", "inner_depot": "depot", "beast_ambush": "ambush", "bait_room": "bait",
           "blueprint_sites": "nature", "build_blueprint": "nature", "landmark_step": "nature"}


def record(action, reply, memory) -> None:
    """A step the game took, counted on its lease."""
    ruler_offers.record(action, reply, memory)
    a = _d(action)
    kind = a.get("kind") if a.get("type") == "water_work" else ACTIONS.get(a.get("type"))
    kind = _hall_kind(memory) if kind == "nature" else kind
    e = _leases(memory).get(kind)
    if e is None or kind not in entries(memory) or _d(reply).get("ok") is not True or a.get("dry_run") or any(a.get(k) for k in SAFETY):
        return
    e["did"] = (e["did"] if type(e.get("did")) is int else 0) + 1


def lost(s, memory, e, now) -> bool:
    """The game found no place for the lease's work, or gave it up."""
    kind, opened = e.get("kind"), e.get("opened")
    if phase(s, memory, kind) != "none" or type(opened) is not int:
        return False
    if kind in ("mist", "magma"):
        return any(isinstance(r, dict) and str(k).split(":")[0] == kind and not r.get("later")
                   and (kind != "magma" or r.get("hall") or r.get("retired")) and type(r.get("tick")) is int
                   and r["tick"] >= opened for k, r in _d(_d(_water(s)).get("refused")).items())
    if kind in ("ambush", "bait"):
        d = s[kind]
        return bool(d["state"] == "spoilt" or d.get("given_up") or d["state"] == "refused" and (_num(d.get("retry_ticks")) or 0) > 0)
    if kind == "plan":
        return s["grand_plan"]["step"] == "none"
    if kind == "depot":
        return s["inner_depot"]["step"] == "none"
    return kind in ("nature", "landmark") and bool(_d(entries(memory).get(kind)).get("seen")) and _landmark(memory, kind) is None


def progress(s, memory, kind) -> tuple[list, str]:
    """(what changes when the work goes on, how it stands in words)."""
    if kind in ("mist", "magma"):
        r = next(iter(_water_rows(s, kind) or []), None)
        if r is None:
            return ["none"], "no place found yet"
        left = r.get("dig_left") if r.get("stage") == "digging" else r.get("build_left") if r.get("stage") == "building" else None
        words = f"{r.get('stage')}" + (f", {left} {'tiles' if r['stage'] == 'digging' else 'pieces'} left" if _num(left) else "")
        return [r.get("stage"), left, r.get("gate"), r.get("gate2")], words + (f" ({str(r['why'])[:60]})" if r.get("why") else "")
    if kind in ("ambush", "bait"):
        d = _d(s.get(kind))
        return [d.get("state"), d.get("stage"), d.get("missing")], f"{d.get('state')}" + (f", {str(d['stage']).replace('_', ' ')}" if d.get("stage") else "")
    if kind == "plan":
        d = _d(s.get("grand_plan"))
        return [d.get("step"), _plan_rooms(s, memory)], "being drawn" if d.get("step") == "compose" else "drawn; the fort's new levels go into it"
    if kind == "depot":
        d = _d(s.get("inner_depot"))
        return [d.get("step"), d.get("joined")], f"its {d.get('step')} is the next step"
    e = _d(_landmark(memory, kind))
    if kind == "landmark" and not e and phase(s, memory, kind) == "done":
        return ["done"], "built"
    p = next((p for p in _l(_d(s.get("projects")).get("open")) if _d(p).get("ruler") is True and p.get("kind") == "landmark"), {})
    dug = _num(_d(p.get("dig")).get("dug"))
    return [e.get("status"), p.get("phase"), dug, _d(p.get("furnish")).get("done")], \
        (f"{e.get('status')}" + (f", {int(dug)} tiles dug" if dug else "")) if e else "no site yet"
