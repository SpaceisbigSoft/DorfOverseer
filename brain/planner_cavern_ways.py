"""(0.106 caverns, 23 Dec) The caverns stay shut: the brain's side.

What the 5 Dec run and the reviews showed (reports W1, R3, "2-beasts"):
  * the cavern way's last tile was dug with no look at the other ways between
    that cavern and the fort (C, D, E: a well's rescue stair under one hatch).
    `breach_waits`: it is asked for only once the bridge's survey
    (cavern_way.ways, lua/ai-cavern-ways.lua: whole, every way shut by a wall
    or a raised drawbridge) says so; no survey is no answer. The bridge
    surveys the map again itself before it marks the tile;
  * a plug only PLANNED shut nothing, yet plug_rule let the way's rules go on:
    with its drawbridge being built the gate was opened for silk or a hunt on
    a way guarded by its door alone. `unguarded`: such a way opens only to
    let someone back in;
  * the kill plan (planner_threats _beast_hunt) opened the seal for a fight
    at the cavern door. `hunt_keeps_seal`: the seal stays shut, the beast is
    left below (contained, the fort loses cavern silk, not lives);
  * whoever works beyond the open way is called up as soon as a danger holds
    it (`way_recall`), not only for a great beast;
  * cage traps in the ways into the caverns never fire on a forgotten beast
    (TRAPAVOID) and stood on the lure's and the drawbridge's tiles:
    `no_way_cages` keeps the traps rules at the surface entrances.
Each has its switch (brain/features/f_caverns.py), the Lua ones sent over by
`caverns_switches`.

Sizes: DFHack's unit size (`size_cur`, every `size` in our reports) is a tenth
of the raws' BODY_SIZE: a titan's 10,000,000 reads 1,000,000, a dwarf's 60,000
about 6,000 (5 Dec logs: titan 1,000,000, cyclops 805,988). A drawbridge's
limit of 1,200,000 is in the raws' units: `bridge_can_move`.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick
from switches_off import TRIAL

__all__ = ["switched", "breach_waits", "unguarded", "hunt_keeps_seal", "no_hunt_opening", "way_recall",
           "no_way_cages", "own_way_entrance", "switches_rule", "raw_size", "bridge_can_move", "LUA_SWITCHES"]

RAW_PER_SIZE = 10                     # the raws' BODY_SIZE for one of DFHack's size_cur
BRIDGE_RAW_LIMIT = 1_200_000          # the wiki's drawbridge limit, in the raws' units
# the bridge's switch -> the config key
LUA_SWITCHES = {"feet": "caverns_feet_on", "breach": "caverns_breach_check", "resite": "caverns_resite",
                "sealed": "caverns_sealed_no_job", "cages": "caverns_no_way_cages",
                "open": "caverns_open_on", "apart": "caverns_apart_on", "plug": "caverns_plug_on",
                "plugwells": "caverns_plug_wells_on",
                "cut": "caverns_cut_on", "cutlids": "caverns_cut_lids_on", "lids": "caverns_lids_on", "lidstair": "caverns_lids_stair_on",
                "lost": "caverns_lost_on", "far": "caverns_far_rescue_on", "breachlids": "caverns_breach_lids_on"}


def switched(cfg: dict | None, key: str) -> bool:
    """A key the settings lack: on, but for one on trial (the game's side reads it so too)."""
    c = _d(cfg)
    return c.get("caverns_on", True) is not False and c.get(key, key not in TRIAL) is not False


def raw_size(size) -> int | None:
    """The raws' body size for a reported one (None when it wasn't read)."""
    if not isinstance(size, (int, float)) or isinstance(size, bool) or size <= 0:
        return None
    return int(size * RAW_PER_SIZE)


def bridge_can_move(size) -> bool:
    """May a drawbridge move with a creature of this reported size on it
    (raised, or lowered onto it)? An unread size: no."""
    raw = raw_size(size)
    return raw is not None and raw <= BRIDGE_RAW_LIMIT


# --- the breach -----------------------------------------------------------------------------------

def breach_waits(s: dict, cfg: dict, w: dict) -> str:
    """Why the way's last tile isn't asked for now ("" when it may be)."""
    if not switched(cfg, "caverns_breach_check"):
        return ""
    open_ = [str(_d(c).get("name")) for c in _l(_d(s.get("deep")).get("caverns")) if _d(c).get("open") is True]
    if open_:
        return f"{open_[0]} is joined to the fort by another way already"
    v = _d(w).get("ways")
    if not isinstance(v, dict) or not v:
        return "the ways between the cavern and the fort are not surveyed yet"
    from planner_breach_lids import lock_ids, lock_waits
    if lock_ids(w, cfg) and v.get("closed") is not True:      # (0.119) the wells' hatches alone: locked for it, if the fort can spare them
        dry = lock_waits(s, cfg, w)
        return f"{str(v.get('words') or 'a well stands open to that cavern')[:160]}: not locked for it now ({dry})" if dry else ""
    if v.get("complete") is not True:
        return str(v.get("why") or v.get("words") or "the survey of the ways into the cavern is not whole")[:160]
    if v.get("closed") is not True:
        return str(v.get("words") or f"{v.get('n_open', 'some')} way(s) into the cavern stand open")[:160]
    return ""


def rock_holds(cfg: dict, w: dict) -> bool:
    """(0.110) The way is not dug through and no other hole beside it is open to the cavern: nothing below gets in."""
    return _d(w).get("breached") is False and not w.get("side_open") and switched(cfg, "caverns_open_on")


def apart(s: dict) -> dict:
    """(0.111) The bridge's word on the great beasts parted by whole levels of rock from the way's cavern (lua/
    ai-cavern-apart.lua): {} when it says nothing."""
    w = s.get("cavern_way")
    return _d(_d(w).get("apart")) if "cavern_way" not in _d(s.get("_errors")) else {}


def apart_ids(s: dict) -> set:
    return {i for i in _l(apart(s).get("ids")) if isinstance(i, int)}


def seal_not_for_way(s: dict) -> bool:
    """(0.111) The seal stands against beasts that can't come into the way's cavern, every one of them."""
    return apart(s).get("free") is True


def seal_layers(s: dict, x: dict, caverns: list) -> list:
    """(0.111) The caverns a great beast can come up from: all, but for one parted from the way's cavern not that one."""
    if _d(x).get("id") not in apart_ids(s):
        return caverns
    return [c for c in caverns if _d(c).get("name") != _d(s.get("cavern_way")).get("layer")]


LONG_SHUT_DAYS = 336                  # a beast in the way's own cavern this long: said once, with what it costs


def long_shut(s: dict, memory) -> list:
    """(0.111) A beast that never leaves holds the way for years: one journal line for each, no more (B: Alu, 1,016 days)."""
    from planner_core import PLANNER_CONFIG
    if not switched(PLANNER_CONFIG, "caverns_apart_on"):
        return []
    w = _d(s.get("cavern_way"))
    rows = [v for v in _d(_d(s.get("threats")).get("sealed")).values() if isinstance(v, dict)]
    days = max([v["days"] for v in rows if isinstance(v.get("days"), int)] or [0])
    if days < LONG_SHUT_DAYS or w.get("state") in (None, "none", "refused") or seal_not_for_way(s):
        return []
    off = apart_ids(s)
    who = [b for b in _l(_d(s.get("lures")).get("beasts")) if isinstance(b, dict) and not b.get("caged") and b.get("id") not in off]
    told = memory.ext.setdefault("caverns", {}).setdefault("long_shut", [])
    new = [b for b in who if isinstance(b.get("id"), int) and b["id"] not in told]
    if not new:
        return []
    told.extend(b["id"] for b in new)
    del told[:-20]
    names = ", ".join(str(b.get("name") or "a great beast") for b in new[:3])
    return [{"what": "caverns_long_shut", "days": days,
             "text": f"{names} has kept the caverns shut for {days} days and no rock is known to part it from the AI's way: no "
                     "silk, cavern wood or hunt from there while it lives; the fort does without"}]


def recall_for(s: dict, unseen: list, down: list) -> list:
    """(0.111) The unseen beasts the citizens below are called up for: not those parted from the way's cavern while
    everybody below is in that cavern (its levels: `deep`)."""
    ids = apart_ids(s)
    if not ids:
        return unseen
    home = next((c for c in _l(_d(s.get("deep")).get("caverns"))
                 if isinstance(c, dict) and c.get("name") == _d(s.get("cavern_way")).get("layer")), {})
    lo, hi = home.get("z_bottom"), home.get("z_top")
    if not (isinstance(lo, int) and isinstance(hi, int)) \
            or any(not isinstance(_d(x).get("z"), int) or not lo <= x["z"] <= hi for x in down):
        return unseen
    return [x for x in unseen if _d(x).get("id") not in ids]


def unguarded(cfg: dict, w: dict) -> bool:
    """Opened into the cavern, no working drawbridge, and its plug not built
    (none, planned, or no tile for it): only its door is there."""
    if not switched(cfg, "caverns_sealed_no_job"):
        return False
    p = _d(_d(w).get("plug"))
    return bool(p.get("needed")) and p.get("state") not in ("built", "removing")


# --- the seal and the hunts -----------------------------------------------------------------------

HUNT_AGAIN_DAYS = 28


def _hold_hunt(memory, now) -> None:
    h = getattr(memory, "beast_hunt", None)
    if not isinstance(h, dict) or h.get("id") is None or not isinstance(now, int):
        return
    if h.get("stage") in ("open", "posting"):
        h["stage"] = "sealed"
    h["retry"] = now + HUNT_AGAIN_DAYS * TICKS_PER_DAY


def hunt_keeps_seal(s: dict, memory, cfg: dict) -> None:
    """Before planning: the kill plan's next opening is put off as long as the
    beast lives below (its own `retry`), so no squad is posted at a door that
    stays shut; one that has the seal open (an older version's) ends."""
    if memory is not None and switched(cfg, "caverns_hunt_keeps_seal"):
        _hold_hunt(memory, abs_tick(s))


def no_hunt_opening(s: dict, ctx, proposals: list, notes: list) -> None:
    """The last word: a kill plan's opening of the seal, its squads' posts at
    the door and their orders leave the list (a beast first met this very cycle)."""
    if not switched(ctx.cfg, "caverns_hunt_keeps_seal"):
        return
    if not any(p.rule == "beast_hunt" for p in proposals):
        return                      # (its posts too: on a beast's first cycle squads were sent to a door that stays shut)
    proposals[:] = [p for p in proposals if p.rule != "beast_hunt"]
    _hold_hunt(ctx.memory, abs_tick(s))
    notes.append("the ways into the caverns stay sealed: no hunt opens them (the beast is left below)")


def way_recall(s: dict, ctx, proposals: list, notes: list) -> None:
    """The cavern way open, a danger holding it, and citizens beyond: called up
    now (the seal's recall burrow, nothing locked), before it shuts."""
    cfg = ctx.cfg
    if not switched(cfg, "caverns_way_recall"):
        return
    from planner_cavern_way import cavern_way, way_danger
    w = cavern_way(s)
    n = _d(w).get("beyond")
    if not w or w.get("gate") != "open" or not isinstance(n, int) or n <= 0:
        return
    from planner_cavern_choke import holds
    if holds(s):
        return                                   # (5.9) the squad on its stair: the drawbridge is up
    if rock_holds(cfg, w) and w.get("state") != "breaching":
        # (0.110) still rock before the cavern: whoever is in the way is its own builder (B: 29 calls up).
        # (r2) not while the last tile is dug: that miner may be through it any moment
        return
    if any(p.action.get("type") == "seal_cavern" and p.action.get("recall") is True and not p.action.get("open")
           for p in proposals):
        return                                   # the seal's own call (it calls them up itself)
    if any(isinstance(v, dict) for v in _d(_d(s.get("threats")).get("sealed")).values()):
        return
    why = way_danger(s, cfg, w, None)[0]
    if not why:
        return
    import planner_cavern_seal as pcs
    act = {"type": "seal_cavern", "layer": "all caverns", "openings": True, "recall": True, "recall_only": True,
           "recall_ticks": pcs.recall_ticks(True, cfg)}
    zs = [(c["z_bottom"], c["z_top"]) for c in _l(_d(s.get("deep")).get("caverns"))
          if isinstance(_d(c).get("z_bottom"), int) and isinstance(_d(c).get("z_top"), int)]
    if not zs:
        notes.append(f"{n} citizen(s) are beyond the cavern way with a danger about ({why}): the caverns' levels "
                     "were not read, so they can't be called up")
        return
    act["z1"], act["z2"] = min(min(z) for z in zs), max(max(z) for z in zs)
    pcs.note_seen(ctx.memory, abs_tick(s))       # the recall held a while after the danger is gone
    proposals.append(Proposal("seal_cavern", act,
                              f"{n} citizen(s) are beyond the open cavern way and {why}: call them up now, before "
                              "it shuts (the recall burrow; nothing locked)", 1))


# --- the traps ------------------------------------------------------------------------------------

def own_way_entrance(s: dict, e: dict) -> bool:
    """This entrance is the AI's own cavern way (its door, its tunnel)."""
    w = _d(s.get("cavern_way"))
    d, b = _d(w.get("door")), _d(w.get("bridge"))
    if not all(isinstance(d.get(k), int) for k in ("x", "y", "z")) or e.get("z") != d["z"]:
        return False
    b = b if all(isinstance(b.get(k), int) for k in ("x", "y")) else d
    x1, x2 = sorted((d["x"], b["x"]))
    y1, y2 = sorted((d["y"], b["y"]))
    return x1 - 2 <= e.get("x", -99) <= x2 + 2 and y1 - 2 <= e.get("y", -99) <= y2 + 2


TRAPS_WHY = "a way into the caverns: forgotten beasts avoid traps, so cages go to the surface entrances"


def no_way_cages(s: dict, memory, cfg: dict) -> None:
    """Before planning: the traps rules pass the cavern entrances over (their
    own record of a refused spot), and go on to the surface ones."""
    if memory is None:
        return
    fails, ticks = getattr(memory, "gate_failures", None), getattr(memory, "gate_failure_ticks", None)
    if not isinstance(fails, dict) or not isinstance(ticks, dict):
        return
    now, on = abs_tick(s), switched(cfg, "caverns_no_way_cages")
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if not isinstance(e, dict) or e.get("kind") != "cavern":
            continue
        k = f"traps:{e.get('x')},{e.get('y')},{e.get('z')}"
        if on:
            fails[k], ticks[k] = TRAPS_WHY, now
        elif fails.get(k) == TRAPS_WHY:
            fails.pop(k, None)
            ticks.pop(k, None)


def switches_rule(s: dict, cfg: dict, proposals: list) -> None:
    """The bridge's copy of the switches (its `caverns` section) set to the config's.
    (Asked by planner_cavern_way, not the feature: `caverns_on` off stops the feature's own rules.)"""
    c = s.get("caverns")
    if not isinstance(c, dict) or not isinstance(c.get("switches"), dict):
        return
    want = {k: switched(cfg, key) for k, key in LUA_SWITCHES.items()}
    have = {k: c["switches"].get(k) is not False for k in LUA_SWITCHES}
    if want != have:
        proposals.append(Proposal("caverns_switches", {"type": "caverns_switches", **want},
                                  "the cavern rules' switches sent to the bridge", 4))
