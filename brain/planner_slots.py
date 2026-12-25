"""(R2 h3) Building slots: what holds them, and what is never starved of one.

The bridge refuses a new level with "already N unfinished building projects"
past its cap (lua/ai-builder-projects.lua slot_cap). The audit (A1 4, A3 B3,
R-CE): levels held slots for years on one missing piece (E's two Millstone
levels 500-640 days, F's bedrooms 711 days on one bed and one box), while the
paper shop, a mood's workshops, homes, the metal works and wells were refused
by that very cap, again and again.

  * _park_rule       a level being furnished that has waited on the same
                     pieces for `h3_park_days` is parked (park_project): it
                     stays open, its pieces still ordered (the building rule's
                     furniture orders read every open level), and holds no
                     slot until one of them comes (its waiting list changes:
                     the bridge counts it again). Pieces that never came in
                     `h3_park_drop_days` are taken off and the level finished
                     (finish_project give_up with `drop`; at once only for
                     UNOBTAINABLE_KINDS): the reason names them. KEEP_KINDS
                     (a well, a lid, doors, gates, traps and levers...) never.
  * _dig_check_rule  a level with no tile dug for `h3_dig_check_days`: are its
                     tiles designated, can a dwarf reach where it starts, is
                     there a miner, is the alarm keeping them in? Given up at
                     once (its spot kept off-limits) when no dwarf can reach
                     any of its waiting tiles; said otherwise (the dig rules
                     unstick it: priority, freed jobs, marker tiles made real).
  * needs_pass       the small needs (a paper shop, a mood's workshops, a
                     still or a kitchen while drink or meals are short)
                     marked `need`: the bridge gives them a pool of their own
                     (NEED_SLOTS), outside the ordinary cap; a well
                     (place_well) is always one, and a strange mood's
                     workshops (`mood`, R1 g6) too: one pool, one number.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick

__all__ = ["furnish_sig", "STAGED_DIG_KINDS", "staged_dig", "cut_off", "miners_elsewhere", "HANDLED_KINDS", "KEEP_KINDS", "UNOBTAINABLE_KINDS", "need_of", "needs_pass", "_park_rule", "_dig_check_rule",
           "need_slots_free", "slots_rules", "cap_full_pass"]

# Pieces some rule of the AI orders or makes for a waiting level (planner_building's
# FURNITURE_RECIPES, the restraints' chains, the statues' decor_only finish, the
# workshops' give-up, the well rule's parts and lids, the slabs and benches)
HANDLED_KINDS = {"Bed", "Door", "Table", "Chair", "Cabinet", "Box", "Statue", "Armorstand", "Weaponrack",
                 "Coffin", "Bookcase", "Chain", "Workshop", "Furnace", "Well", "Hatch", "Slab", "TractionBench",
                 "Cage"}
# never taken off however long they wait (a well without its well, a lid over a shaft),
# (y2 W3) nor a way's pieces: doors, gates and traps (DF's Trap is a lever or a
# pressure plate too: they work some other module's floodgate, bridge or shaft
# gate), floodgates, bridges, bars and grates, supports, the water works'
# machine parts. The bridge keeps the same list (lua finish_project's KEEP_KINDS).
KEEP_KINDS = frozenset({"Well", "Hatch", "Trap", "Lever", "Floodgate", "Door", "Bridge", "GrateWall", "GrateFloor",
                        "BarsVertical", "BarsFloor", "Weapon", "Support", "SiegeEngine", "AnimalTrap",
                        "GearAssembly", "AxleHorizontal", "AxleVertical", "ScrewPump", "WaterWheel", "Windmill",
                        "Rollers"})
# (y2 W3) pieces the AI knows it cannot get (no rule of it orders them and DF's
# own jobs never make them), taken off a parked level at once. Kept empty: an
# archery target, an altar, a nest box, a hive, an instrument... are all made or
# built from what the fort has, so they wait h3_park_drop_days like the rest
# (the 0.105.51 workshops give-up in planner_building handles the shops' pieces).
UNOBTAINABLE_KINDS: frozenset = frozenset()


def furnish_sig(fur: dict) -> str:
    """A level's missing pieces in one word, as the bridge writes it ("Bed:1,Box:1")."""
    sig = _d(fur).get("sig")
    if isinstance(sig, str):
        return sig
    keys = [f"{k}:{int(n)}" for k, n in _d(_d(fur).get("waiting")).items()
            if isinstance(n, (int, float)) and not isinstance(n, bool) and n > 0]
    return ",".join(sorted(keys))


def _kinds(sig: str) -> list[str]:
    return [x.split(":", 1)[0] for x in sig.split(",") if x]


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def need_slots_free(s: dict) -> int:
    """Free places in the small needs' pool (0 from an older bridge that has none)."""
    n = _d(s.get("projects")).get("need_slots_free")
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def _park_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    if memory is None:
        return
    now = abs_tick(s)
    seen = memory.furnish_seen if isinstance(memory.furnish_seen, dict) else {}
    memory.furnish_seen = seen
    live = set()
    busy = {_d(p.action).get("project_id") for p in proposals
            if _d(p.action).get("type") in ("finish_project", "cancel_project", "furnish_project")}
    for p in _open(s):
        if p.get("phase") != "furnish" or not isinstance(p.get("id"), int) or isinstance(p.get("id"), bool):
            continue
        fur = _d(p.get("furnish"))
        sig = furnish_sig(fur)
        if not sig:
            continue
        k = str(p["id"])
        live.add(k)
        rec = seen.get(k)
        if not isinstance(rec, dict) or rec.get("sig") != sig or not isinstance(rec.get("tick"), int):
            seen[k] = {"sig": sig, "tick": now}
            continue
        days = max(0, (now - rec["tick"]) // TICKS_PER_DAY)
        what = f"the {p.get('kind')} level (project {p['id']})"
        kinds = _kinds(sig)
        pieces = sig.replace(":", " ").replace(",", ", ")
        if p["id"] in busy:
            continue                    # another rule finishes or gives it up this cycle
        if p.get("parked") is True:
            rec["was"] = True
            pdays = p.get("parked_days") if isinstance(p.get("parked_days"), int) else days
            unmade = sorted(x for x in kinds if x in UNOBTAINABLE_KINDS and x not in KEEP_KINDS)
            if unmade and set(kinds) <= set(unmade):     # (a waiting workshop: the 0.105.51 give-up's, at its age)
                proposals.append(Proposal("slots", {"type": "finish_project", "project_id": p["id"], "give_up": True,
                                                    "drop": unmade},
                                          f"{what} has waited {days} days for {pieces}; the fort can't get "
                                          f"{', '.join(unmade)}: take {'it' if len(unmade) == 1 else 'them'} off "
                                          "the level and finish it", 4))
            elif (pdays >= int(cfg["h3_park_drop_days"]) and not set(kinds) & KEEP_KINDS):
                proposals.append(Proposal("slots", {"type": "finish_project", "project_id": p["id"], "give_up": True,
                                                    "drop": sorted(kinds)},
                                          f"{what} has waited {days} days for {pieces}, ordered and never come: "
                                          f"take {', '.join(sorted(kinds))} off the level and finish it", 4))
            else:
                kept = sorted(set(kinds) & KEEP_KINDS)
                notes.append(f"{what} waits apart for {pieces} ({days} days): it holds no building slot; "
                             "it takes one again when they come"
                             + (f" ({', '.join(kept)} never taken off)" if kept and pdays >= int(cfg["h3_park_drop_days"])
                                else ""))
            continue
        # (0.110 r3) back in its slot though the very same pieces are missing: another rule or a player took it back.
        # Not parked again at once, to and fro: after as long a wait as at first, then twice that
        if rec.pop("was", None):
            rec["back"], rec["from"] = min(int(rec.get("back") or 0) + 1, 4), now
        if rec.get("back") and isinstance(rec.get("from"), int):
            wait = int(cfg["h3_park_days"]) * 2 ** (rec["back"] - 1) - max(0, now - rec["from"]) // TICKS_PER_DAY
            if wait > 0:
                notes.append(f"{what} took its building slot back though it still lacks {pieces}: "
                             f"left there {wait} more day(s) before it waits apart again")
                continue
        if days >= int(cfg["h3_park_days"]):
            proposals.append(Proposal("slots", {"type": "park_project", "project_id": p["id"], "sig": sig},
                                      f"{what} has waited {days} days for the same pieces ({pieces}): it stops "
                                      "holding a building slot and waits apart (its pieces stay ordered; it takes a "
                                      "slot again when they come)", 4))
    for k in list(seen):
        if k not in live:
            del seen[k]


REACH_WORDS = ("can't reach", "no open ground beside it")
# (y2 W1) kinds dug in stages of their own, whose waiting tiles read "can't reach"
# until the stage before is dug, and which their own rules judge: a well (its
# channel, a cavern shaft dug from the bottom up, a cistern's chamber), a way in
# (planner_gates), a landmark (its lower levels reached only down its own stair
# once the level above is dug: h8_landmark_dig_days in planner_building)
STAGED_DIG_KINDS = frozenset({"well", "way_in", "landmark"})


def staged_dig(p: dict) -> bool:
    """A level the dig check leaves to its own stage's rules: a STAGED_DIG_KINDS kind,
    a floor level digging its new hall first (its rooms open off it), a cavern shaft."""
    if p.get("kind") in STAGED_DIG_KINDS:
        return True
    fl = p.get("floor")
    if isinstance(fl, dict) and (not isinstance(fl.get("hall"), int) or fl.get("hall") > 0):
        return True                 # (layout B: a hall of unknown size counts as one dug first)
    dig = _d(p.get("dig"))
    return "shaft_open" in dig or bool(dig.get("held"))


def cut_off(p: dict, dig: dict, waiting: list) -> bool:
    """(y2) Is the whole level out of every dwarf's reach? Only on evidence that
    covers it: the bridge's `reach` (every undug tile tested, none beside a
    citizen's ground, nothing left untested). From an older bridge without it,
    only when the waiting lines name every tile with a job (`digging` of them)
    and all read unreached. The waiting lines are a sample of 5 at most, and a
    level's inner tiles read "no open ground beside it" until its outer ones
    are dug: a sample alone never proves a level cut off."""
    reach = dig.get("reach")
    if isinstance(reach, dict):
        checked, tiles = reach.get("checked"), reach.get("tiles")
        return (reach.get("partial") is not True and reach.get("reachable") == 0
                and isinstance(checked, int) and checked > 0 and (not isinstance(tiles, int) or checked >= tiles))
    digging = int(dig.get("digging") or 0) + int(dig.get("queued") or 0)    # (R37 1b) every job, held or not
    return (bool(waiting) and 0 < digging <= len(waiting)
            and all(any(r in w for r in REACH_WORDS) for w in waiting))


def miners_elsewhere(s: dict, p: dict, miners) -> bool:
    """(y2) The fort has miners and another open level's digging is being worked:
    they may simply be busy there, so the level waits rather than counts as cut off."""
    if miners == 0:
        return False
    for q in _open(s):
        if q is p or q.get("id") == p.get("id") or q.get("phase") != "dig":
            continue
        if int(_d(q.get("dig")).get("digging") or 0) > 0:
            return True
    return False


def _dig_check_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """A level with nothing dug for h3_dig_check_days (memory.dig_seen: the dig
    rule's last progress), checked: given up when no dwarf can reach any of its
    waiting tiles, else said why (the dig rules unstick it)."""
    if memory is None or not isinstance(memory.dig_seen, dict):
        return
    now = abs_tick(s)
    lb = _d(s.get("labor"))
    miners = lb.get("miners") if isinstance(lb.get("miners"), int) else None
    taken = {_d(p.action).get("project_id") for p in proposals
             if _d(p.action).get("type") in ("cancel_project", "furnish_project")}
    for p in _open(s):
        if p.get("phase") != "dig" or not isinstance(p.get("id"), int) or staged_dig(p):
            continue
        dig = _d(p.get("dig"))
        dug, total = int(dig.get("dug") or 0), int(dig.get("total") or 0)
        if dug or total <= 0 or p["id"] in taken:
            continue
        rec = _d(memory.dig_seen.get(str(p["id"])))
        if not isinstance(rec.get("tick"), int):
            continue
        days = (now - rec["tick"]) // TICKS_PER_DAY
        if days < int(cfg["h3_dig_check_days"]):
            continue
        what = f"the {p.get('kind')} level (project {p['id']}: 0 of {total} tiles dug in {days} days)"
        waiting = [str(w) for w in _l(dig.get("waiting"))]
        left = total - int(dig.get("stuck") or 0) - int(dig.get("marked") or 0)
        if cut_off(p, dig, waiting) and not miners_elsewhere(s, p, miners):
            proposals.append(Proposal("slots", {"type": "cancel_project", "project_id": p["id"], "unreached": True},
                                      f"{what}: no dwarf can reach where its digging starts ({waiting[0]}): give "
                                      "it up and keep off that spot a while, so its building slot goes to what waits",
                                      4))
        elif waiting and all(any(r in w for r in REACH_WORDS) for w in waiting):
            why = ("the miners are digging another level" if miners_elsewhere(s, p, miners)
                   else "some of its tiles may still be reached (its inner tiles open once the outer ones are dug)")
            notes.append(f"{what}: its waiting tiles read out of reach ({waiting[0]}), but {why}: "
                         "it is not given up as unreached yet")
        elif left <= 0:
            notes.append(f"{what}: none of its tiles is designated for digging any more: it is given up "
                         "(marker tiles are made real first)")
        elif miners == 0:
            notes.append(f"{what}: the fort has no miner: it waits for the labour rule to name one")
        elif s.get("civ_alert") is True:
            notes.append(f"{what}: the alarm keeps the miners in the shelter: it waits for the alarm")
        elif not int(dig.get("digging") or 0) and not int(dig.get("queued") or 0):
            notes.append(f"{what}: its tiles are designated, but no dig job has been made for them: "
                         "it is raised to the front of the digging")
        elif not int(dig.get("digging") or 0):
            # (R37 1b) jobs made, none held: said apart from "no job made"
            notes.append(f"{what}: {int(dig.get('queued') or 0)} dig job(s) wait with no miner on them: "
                         "the jobs are renewed after the level's stall")


def need_of(s: dict, cfg: dict, p: Proposal, memory=None) -> str | None:
    """The small need a proposal's new level or well is for, or None."""
    a = _d(p.action)
    t = a.get("type")
    if t != "start_project":        # (a well is the bridge's own small need: place_well takes the pool)
        return None
    if a.get("kind") != "workshops":
        return None
    if a.get("mood") is True:
        return None                 # the bridge reads a mood's shop as that need itself (R1 g6's `mood`)
    if p.rule in ("mood", "mood_reserve", "mood_help"):
        return "mood"
    if p.rule in ("paper_shop", "kiln"):    # (0.109.2) the kiln too, for the library's paper and the hospital's plaster:
        return "paper"                      # C asked for one from 254 to 257, 10 of 12 refused for want of a slot
    added = set(_l(a.get("added_shops")))
    shops = [x for x in _l(a.get("shops")) if x not in added]
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    if shops == ["Still"]:
        from planner_farms import drink_below_target
        if drink_below_target(s, citizens, cfg, memory):
            return "drink"
    if shops == ["Kitchen"]:
        meals = _d(s.get("stocks")).get("prepared_meals")
        if isinstance(meals, (int, float)) and meals < citizens * float(cfg.get("meals_per_dwarf") or 0):
            return "meals"
    return None


def needs_pass(s: dict, cfg: dict, proposals: list, memory=None) -> None:
    """Marks each small need's new level or well (`need`), after every rule."""
    for p in proposals:
        if "need" in _d(p.action):
            continue
        need = need_of(s, cfg, p, memory)
        if need:
            p.action = dict(p.action, need=need)


def slots_rules(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """The slot rules (planner._project_rules' neighbours), each guarded by the caller."""
    _park_rule(s, memory, cfg, proposals, notes)
    import dig_owner
    if not dig_owner.on(cfg):       # (0.110 1.9) else one owner judges a stalled dig (features/f_dig_crew.py)
        _dig_check_rule(s, memory, cfg, proposals, notes)


# (0.105.119 item39) lua/ai-builder.lua's: the small needs' kinds, and the
# slots an urgent level may take past the cap
BRIDGE_NEED_KINDS = frozenset({"paper", "mood", "well", "drink", "meals"})
BRIDGE_URGENT_EXTRA = 2
WERE_EXTRA = 2                      # (0.106 weres) the bridge's slot test gives a were_cells level the same
FREEING_TYPES = ("finish_project", "cancel_project", "park_project")


FURNISH_LEND_DAYS, FURNISH_LEND_MAX = 14, 3       # lua/ai-builder.lua's: a level furnished longer lends its slot already


def freed_by(s: dict, ends: list) -> int:
    """(0.109.2) How many building slots these ends [(project id, action type)] free. The bridge raised its
    cap for a level parked, in the needs' pool or lent (FURNISH_LEND_MAX of those), and it falls again with
    them: only a level that held a slot, or one lent past that number, leaves one."""
    ids, n, ended, lent = {i for i, _t in ends}, 0, 0, 0
    for p in _open(s):
        if p.get("phase") not in ("dig", "furnish") or p.get("parked") is True or p.get("need") in BRIDGE_NEED_KINDS:
            continue
        days = _d(p.get("furnish")).get("days")
        if p["phase"] == "furnish" and isinstance(days, (int, float)) and days >= FURNISH_LEND_DAYS:
            lent += 1
            ended += p.get("id") in ids
        else:
            n += p.get("id") in ids
    return n + ended - (min(FURNISH_LEND_MAX, lent) - min(FURNISH_LEND_MAX, lent - ended))


def _ends(proposals: list) -> list:
    return [(_d(p.action).get("project_id"), _d(p.action)["type"]) for p in proposals
            if _d(p.action).get("type") in FREEING_TYPES]


def _room(s: dict, a: dict, cfg: dict) -> int | None:
    """The number of open levels at which the bridge refuses this start; None: never for its slots."""
    from planner_moon import weres_on
    cap = _d(s.get("projects")).get("max_open")
    if a.get("type") != "start_project" or a.get("crossbows") is True or a.get("ruler") is True:
        return None                     # (0.109) the ruler's own place is judged in select (ruler_place)
    if a.get("need") in BRIDGE_NEED_KINDS or (a.get("mood") is True and a.get("kind") == "workshops"):
        if need_slots_free(s) > 0:
            return None
    extra = BRIDGE_URGENT_EXTRA if a.get("urgent") is True else (1 if a.get("kind") == "farms" else 0)
    if a.get("kind") == "were_cells" and weres_on(cfg):
        # (0.106 weres) a place of its own on top of the urgent ones (one were level at
        # a time: were_cells_rule starts none while one is open). F, 5 Dec: 5 open of 2
        extra += WERE_EXTRA
    return cap + extra


def _counted(s: dict) -> int | None:
    pr = _d(s.get("projects"))
    cap = pr.get("max_open")
    if not isinstance(cap, int) or isinstance(cap, bool) or "error" in pr or "projects" in _d(s.get("_errors")):
        return None
    return sum(1 for p in _open(s) if p.get("phase") in ("dig", "furnish"))


def cap_full_pass(s: dict, proposals: list, notes: list, cfg: dict | None = None) -> None:
    """(0.105.119 item39) A new level the bridge's cap would refuse ("already N
    unfinished building projects": D's reserve_storage 18 and bottleneck 11 in
    3.5 h, A's and D's homes_dig, cups_home, food_store, cloth) is not asked:
    the report's own count (the open dig and furnish levels) against its own
    cap (max_open, slot_cap's), as the bridge tests it (an urgent level 2 past
    it, a farm level 1, a small need in its own pool while that has room), less
    the slots that levels ended this cycle really free (freed_by; 0.109.2: it
    stood aside for any end). What the cycle's own starts take is known only
    once they are let through: place_taken, in select(). Never held: a
    crossbows Bowyer's level (its own rule), nor from an older report."""
    from planner_core import PLANNER_CONFIG
    cfg_all = cfg if cfg is not None else PLANNER_CONFIG
    n_all = _counted(s)
    if n_all is None:
        return
    try:
        from features import f_decor
    except Exception:  # noqa: BLE001  (a feature file missing or broken never stops the slots' own rule)
        f_decor = None
    n_open, held = n_all - freed_by(s, _ends(proposals)), []
    for p in list(proposals):
        room = _room(s, _d(p.action), cfg_all)
        if room is not None and n_open >= room:
            # (0.109.2) a workshop or two need no level: free floor in a workshop hall (C and F never had a kiln)
            if f_decor is not None and f_decor.instead(s, cfg_all, p):
                continue
            proposals[:] = [q for q in proposals if q is not p]
            held.append(f"{p.rule} ({_d(p.action).get('kind')})")
    if held:
        notes.append(f"{n_all} unfinished building projects fill the {s['projects']['max_open']} slots: "
                     + ", ".join(held[:6]) + " wait for one to finish")


def place_taken(s: dict, allowed: list, p, cfg: dict) -> bool:
    """(0.109.2) select(): the steps already let through this cycle leave this start no slot (24 Dec: 28
    refusals behind another start, 54 before the end that was to free the slot). Only what was let through
    counts: a start held by its cooldown or an old refusal takes no place, however often it is proposed."""
    n, room = _counted(s), _room(s, _d(p.action), cfg)
    if n is None or room is None:
        return False
    took = sum(1 for q in allowed if _room(s, _d(q.action), cfg) is not None
               or _d(q.action).get("type") == "build_blueprint")
    return n + took - freed_by(s, _ends(allowed)) >= room
