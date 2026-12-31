"""planner_building_rooms: the rooms the projects rule weighs (stairwell, deep
notes, gardens, prayer, dining, hospital, barracks, temples, tombs), the
project steps, dig stalls, redigs and room sizes (split out of planner_building in
r7 d4, moved unchanged). planner_building keeps _project_rules,
social_shortfall, temple_size and the placement customs (tests patch
names there that these read) and re-exports every name here."""

from __future__ import annotations

import math
import re
from culture import layout_style, new_history, pick_stone, profile_from, stone_for
import design  # (D0) the design language's naming
from learning import held_levels
import customs
import masterplan
import phases
from quirks import has_rule
from digest import _d, _l, normalize
from planner_core import *  # noqa: F401,F403
from planner_construct import _soil_floor_rule  # (0.105.30) block floors over a finished hall's soil
from planner_growth import *  # noqa: F401,F403  (13c: split out by theme)
from planner_wells import *  # noqa: F401,F403  (13c: split out by theme)
from planner_garden import garden_pace  # (0.105.47) the statue gardens sooner by Agriculture
from planner_alloys import gear_metals  # (fix41) tin and bismuth kept for bronze while there is no iron

__all__ = ["_stairwell_rule", "_deep_notes", "ORDINALS", "garden_name", "SOCIAL_KINDS", "prayer_uncovered", "dining_shortfall", "hospital_shortfall", "DIG_FIRST_KINDS", "WELL_DIG_ASK", "_well_dig_rule", "_project_steps", "_dig_stall_rule", "_redig_rule", "barracks_wanted", "room_size", "more_temple", "has_grand_temple", "tombs_short"]


def _stairwell_rule(s: dict, memory, cfg: dict, traits: dict, proposals: list) -> None:
    """(0.104.82) Stairwells, as the fort's style asks (the Stairwells area:
    one great stair, a second one, or one a district; The Hundred Stairs two
    more): while the survey counts fewer, a new one for the next district of
    the plan without one, `dir` of the main stair, from the district's top
    down through its levels. A season apart (the survey counts again).
    (0.105.75) Also, whatever the style and the fort's size, when the levels
    by the staircases are all refused for water or magma (stairs_blocked): a
    new one away from them for the deepest district without one."""
    if memory is None:
        return
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return
    from planner_stairs_blocked import stairs_blocked, STAIRS_BLOCKED_RULES, STAIRS_BLOCKED_EVERY   # (0.105.75)
    now = abs_tick(s)
    blocked = stairs_blocked(memory, now)
    if len(blocked) < STAIRS_BLOCKED_RULES:
        blocked = []
    # (verifier) one stairwell for the water a year at most (the homes' own
    # refusals by the main stair stay; districts are not given one a season)
    last = _d(getattr(memory, "last_fired", None)).get("stairwell")
    if blocked and isinstance(last, int) and 0 <= now - last < STAIRS_BLOCKED_EVERY:
        blocked = []
    # (verifier) a small fort blocked so may never become established: young
    # only holds the style's stairwells
    if not blocked and young_fort(s, cfg):
        return
    if not blocked and int(_d(s.get("dwarves")).get("total") or 0) < cfg["stairwell_min_citizens"]:
        return
    site = _d(_d(_d(memory.atlas).get("survey")).get("site"))
    have = site.get("stairwells")
    if not isinstance(have, int):
        return                                  # an older bridge's survey: nothing counted
    if _d(_d(s.get("stairs")).get("second")).get("state") in ("marked", "open"):
        have = max(have, 2)                     # (0.120) the survey is a season old and looks only near the dwarves: it asked for a third at once
    try:
        want = int(profile_from(traits, memory.culture).get("stairwells") or 1)
    except (TypeError, ValueError):
        want = 1
    if has_rule(_d(memory.culture), "many_stairs"):
        want += 2
    if not blocked:             # (0.120 p2b) the second staircase inside the fort: on the ground kept for it, or for a crowd that lasts
        from planner_stairs_wide import stair_action
        inside, words = stair_action(s, memory, cfg, want, have, proposals)
        if inside:
            proposals.append(Proposal("stairwell", inside, words, 6))
            return
    if have >= want and not blocked:
        return
    d = masterplan.stairwell_district(memory, deepest=bool(blocked))
    if not d:
        return
    if blocked:
        plan = _d(_d(memory.atlas).get("plan"))
        spine = _d(plan.get("spine"))
        dirs = [x for x in d.get("dirs") or [] if x in masterplan.DIRS]
        action = {"type": "dig_stairwell", "dir": dirs[0], "elev_lo": int(d["lo"]), "elev_hi": int(d["hi"]),
                  "district": d.get("id"), "blocked": True}
        if isinstance(spine.get("x"), int) and isinstance(spine.get("y"), int):
            action["spine"] = {"x": spine["x"], "y": spine["y"]}
        proposals.append(Proposal("stairwell", action,
                                  f"every new level by the staircase is refused for water or magma ({len(blocked)} "
                                  f"kinds of work lately: {', '.join(str(b) for b in blocked[:4])}): a new stairwell "
                                  f"{dirs[0]} of the main stair for {d.get('name') or d.get('id')} (elevations "
                                  f"{d['lo']}-{d['hi']}), away from the water, its levels to grow from it", 6))
        return
    plan = _d(_d(memory.atlas).get("plan"))
    spine = _d(plan.get("spine"))
    dirs = [x for x in d.get("dirs") or [] if x in masterplan.DIRS]
    action = {"type": "dig_stairwell", "dir": dirs[0], "elev_lo": int(d["lo"]), "elev_hi": int(d["hi"]),
              "district": d.get("id")}
    if isinstance(spine.get("x"), int) and isinstance(spine.get("y"), int):
        action["spine"] = {"x": spine["x"], "y": spine["y"]}
    proposals.append(Proposal("stairwell", action,
                              f"the fort's style asks for {want} stairwell(s) and it has {have}: a new one "
                              f"{dirs[0]} of the main stair for {d.get('name') or d.get('id')} "
                              f"(elevations {d['lo']}-{d['hi']}), its levels to grow from it", 6))


def _deep_notes(s: dict, notes: list) -> None:
    """The deep (the bridge's `deep` report): caverns found and whether the
    fort's ground joins them, great dangers on the map and where, cursed
    citizens. (0.105.35) Said, with what the AI does about each: the cavern
    seal, the moon cells and sending vampires away are its own rules
    (planner_threats, planner_military); a Rules switch off is the player's."""
    d = s.get("deep")
    if not isinstance(d, dict) or "error" in d:
        return
    caverns = [c for c in _l(d.get("caverns")) if isinstance(c, dict)]
    open_ = [c for c in caverns if c.get("discovered") and c.get("open")]
    dangers = [x for x in _l(d.get("dangers")) if isinstance(x, dict) and not x.get("caged")]
    for c in open_:
        at = _d(c.get("open_at"))                   # (0.104.101) where the dwarves' ground meets it
        where_ = f" (the dwarves' ground meets it at x{at.get('x')} y{at.get('y')} z{at.get('z')})" if at else ""
        here = [x for x in dangers if x.get("layer") == c.get("name")]
        if here:
            # (0.105.35 merge) the threats rule's own test (planner_threats
            # _cavern_beasts: seal_cavern on every way down, the cavern doors)
            from planner_threats import cavern_great
            great = [x for x in cavern_great(s) if x in here]
            if great:
                here = great + [x for x in here if x not in great]
            seal = _d(s.get("settings")).get("seal_caverns") is not False and bool(great)
            notes.append(f"{c['name']} is open to the fort{where_} and {here[0].get('name')} ({here[0].get('kind')}) "
                         "is in it: " + ("the AI locks every way into the caverns while it's there (doors and "
                                         "hatches on the openings, the cavern seal)" if seal else
                                         "the AI walls the openings it finds and its squads and gates answer "
                                         "it when it comes near")
                         + ("" if seal or _d(s.get("settings")).get("seal_caverns") is not False
                            else " (sealing the caverns is off on the Rules tab)"))
        else:
            # (item7) said as the fort's own entrance map has it: B (13 Nov)
            # read "the AI walls the openings it finds" every cycle while the
            # map found no way down at all (the cavern joined the fort's walk
            # only through the cavern wells' lidded shafts)
            from planner_threats import cavern_way_state
            way, ents = cavern_way_state(s)
            if way == "none":
                notes.append(f"{c['name']} joins the fort's walk (z{c.get('z_bottom')}-{c.get('z_top')}){where_}, but "
                             "today's entrance map finds no way down from inside the fort (only the cavern wells' "
                             "lidded shafts, or across the surface behind the gates)")
            elif way == "closed":
                notes.append(f"{c['name']} is open to the fort's ground (z{c.get('z_bottom')}-{c.get('z_top')}){where_}: "
                             f"its {len(ents)} opening(s) are shut or being shut")
            else:
                notes.append(f"{c['name']} is open to the fort's ground (z{c.get('z_bottom')}-{c.get('z_top')}){where_}: "
                             "the AI walls or doors the openings it finds; cavern creatures can walk in until then")
    for x in dangers:
        if x.get("layer") in [c.get("name") for c in open_]:
            continue
        where = x.get("layer") or "the map"
        reach = " and can reach the dwarves" if x.get("can_reach_dwarves") else ""
        notes.append(f"{x.get('name')} ({x.get('kind')}) is in {where.replace('_', ' ')}{reach}")
    for c in [c for c in _l(d.get("cursed")) if isinstance(c, dict)]:
        if c.get("kind") == "vampire" and (kept := [x for x in _l(_d(s.get("killers")).get("cells"))
                                                    if isinstance(x, dict) and x.get("unit_id") == c.get("id")]):       # (0.115)
            behind = "walled in for good" if kept[0].get("kind") == "vault" else "in a cell"
            notes.append(f"{c.get('name')} is a vampire: the AI keeps them {behind}")
        elif c.get("kind") == "vampire" and player_rules(s).get("expel_vampires", True):
            notes.append(f"{c.get('name')} is a vampire: the AI sends them away (Rules tab)")
        elif c.get("kind") == "vampire":
            # (0.105.35) the player's switch: kept, and said (not Needs you)
            notes.append(f"{c.get('name')} is a vampire: they drink sleeping dwarves' blood (dwarves die "
                         "drained, and the sheriff may convict the wrong one); sending vampires away is off on "
                         "the Rules tab, so the AI keeps them")
        elif _d(s.get("settings")).get("moon_cells") is not False:
            notes.append(f"{c.get('name')} carries a {c.get('kind')} curse: they change at the full moon and "
                         "attack: the AI locks them in a cell (a jail or a free bedroom) for the full moon")
        else:
            notes.append(f"{c.get('name')} carries a {c.get('kind')} curse: they change at the full moon and "
                         "attack; moon cells are off on the Rules tab, so the AI leaves them free and its squads "
                         "answer the beast")


ORDINALS = ("", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth")


def garden_name(s: dict, memory) -> str:
    """The fort's name (letters only), then "Second", "Third"... for later ones."""
    raw = str(_d(s.get("fort")).get("name") or "")
    base = " ".join("".join(ch for ch in w if (ch.isascii() and ch.isalpha()) or ch == "'")
                    for w in raw.split()).strip()
    base = " ".join(base.split()[:3]) or "Founders"
    n = len(memory.gardens_built or [])
    # (0.103.20) a name the season's character decision chose
    chosen = _d(getattr(memory, "culture", None)).get("set_piece_name")
    if isinstance(chosen, str) and chosen and chosen not in (memory.gardens_built or []):
        return chosen[:40]
    # (D0) the design language's words, when it has any (none at Scripts)
    words = [w for w in (_d(design.naming(getattr(memory, "culture", None))).get("words") or [])
             if isinstance(w, str) and w]
    if words:
        free = [w for w in words if w not in (memory.gardens_built or [])]
        if free:
            return free[0][:40]
        w = words[n % len(words)]
        k = n // len(words)
        return (w + (" " + ORDINALS[k] if 0 < k < len(ORDINALS) else ""))[:40]
    return (base + (" " + ORDINALS[n] if 0 < n < len(ORDINALS) else ""))[:40]


SOCIAL_KINDS = {"tavern": ("INN_TAVERN", ("BeWithFriends", "DrinkAlcohol", "Socialize"), "tavern_badly_per"),
                "temple": ("TEMPLE", ("PrayOrMeditate",), "temple_badly_per")}


def prayer_uncovered(s: dict) -> tuple[int, dict] | None:
    """(0.104.146) The dwarves distracted for want of prayer whose god no temple
    here serves (one to that god, to a religion that has it, or to all gods),
    and those by god: (n, {god: n}). None when the bridge doesn't say what the
    temples are dedicated to (older than 0.104.146), or there is no temple."""
    temples = [e for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict) and e.get("type") == "TEMPLE"]
    if not temples or not any(("any_deity" in e or "deity_hf" in e or "religion_deities" in e) for e in temples):
        return None
    if any(e.get("any_deity") for e in temples):
        return 0, {}
    served = {e.get("deity_hf") for e in temples} | {h for e in temples for h in _l(e.get("religion_deities"))}
    nd = _d(s.get("needs"))
    ids = _d(nd.get("deity_ids"))
    by = {g: int(v or 0) for g, v in _d(nd.get("deities")).items() if ids.get(g) not in served}
    return sum(by.values()), by


def dining_shortfall(s: dict, cfg: dict) -> dict | None:
    """(0.104.135) The fort's tables against its diners, once it has a dining
    hall: {have, want, tables, citizens} when under `dining_short_share` of
    what it wants, or None.

    (0.105.51, R3 fort B) Public seats only: B had 29 tables for 83 dwarves,
    6 of them in its one dining hall (the rest in offices, nobles' dining
    rooms, the hospital), LackTables the worst stress (60+ citizens), and no
    hall came because all 29 were counted. With the bridge's table census
    (buildings.dining) only the tables in a dining hall nobody owns count,
    and the fort wants one for every `dining_seat_share` dwarf (half: meals
    are staggered). Eating without a table in the stress census
    (`lack_tables_min` citizens or more) is short too, while the halls seat
    under `lack_tables_seat_cap` of the fort (the census looks 28 days back:
    a hall just finished doesn't bring a third). `lack` and `source` say why."""
    zones = _d(_d(s.get("buildings")).get("zones"))
    if not zones.get("DiningHall"):
        return None                        # the first hall is the ladder's
    cit = int(_d(s.get("dwarves")).get("total") or 0)
    if cit < cfg["min_dwarves_for_dining"]:
        return None
    dn = _d(_d(s.get("buildings")).get("dining"))
    lack = 0
    for c in _l(_d(_d(s.get("needs")).get("stress_causes")).get("causes")):
        if isinstance(c, dict) and c.get("thought") == "LackTables":
            lack = int(c.get("citizens") or 0)
    lacking = lack >= cfg["lack_tables_min"]
    if isinstance(dn.get("hall"), int):
        # (0.118y) with the tables placed there and not built yet: a hall finished before its last tables stood had
        # another dug the day after (26 Dec: "0 tables in the dining halls" with four placed)
        # (0.118z) ...but none that nobody has built in 60 days: such a table seats no one, and kept a hall from being dug for good
        # (0.119 night) ...or that nobody can walk to in two weeks (a hall under the cavern seal's hatch); nor one there is no table for
        # yet (`wants`): a hall of 16 pieces was given up in the War-hold (28 Dec) and the next dug a day later, to wait for the same tables
        late = sum(1 for r in _l(_d(s.get("built_watch")).get("list")) if isinstance(r, dict) and r.get("kind") == "Table" and isinstance(r.get("days"), int)
                   and (r["days"] >= 14 if r.get("reach") is False else r["days"] >= 60 and not _l(r.get("wants"))))
        have = dn["hall"] + (max(0, dn["coming"] - late) if isinstance(dn.get("coming"), int) else 0)
        # (0.120, 5b, rule A6) a table no one can sit at is no seat: the halls' own look (lua/ai-feat-seats.lua), when there is one
        from planner_seats import counted
        works = counted(s, cfg)
        if works is not None:
            have = min(have, works)
        want = math.ceil(cit * cfg["dining_seat_share"])
        # (0.118y) one or two short is no reason for a level of 150 tiles before all other digging (26 and 27 Dec: 12 of
        # 13, 8 of 9, 4 of 5), unless they are upset at it; and then as many as end it, not eight at a time
        short = want - have >= cfg["dining_short_min"]
        if lacking and have < math.ceil(cit * cfg["lack_tables_seat_cap"]):
            short, want = True, max(want, math.ceil(cit * cfg["lack_tables_seat_cap"]))
        source = "public"
    else:                                  # an older bridge: every table the fort has
        have = int(_d(_d(s.get("buildings")).get("other")).get("Table") or 0)
        want = math.ceil(cit / cfg["dwarves_per_table"])
        short = (have < cfg["dining_short_share"] * want
                 or (lacking and have < math.ceil(cit * cfg["lack_tables_seat_cap"])))
        source = "all"
        if lacking:
            want = max(want, math.ceil(cit * cfg["dining_seat_share"]))
    if not short:
        return None
    return {"have": have, "want": want, "citizens": cit, "tables": max(8, min(40, want - have)),
            "lack": lack, "source": source}


def hospital_shortfall(s: dict, traits: dict, cfg: dict) -> dict | None:
    """(0.104.121) The hospitals' beds against the wounded resting (on the
    Rest job: in a bed, or on the hospital's floor when it has none free;
    Teacheroar's 5-bed hospital zone, a meeting hall, held 106 of 107):
    {unbedded, have, want, beds, citizens}, or None."""
    locs = _d(_d(s.get("locations")).get("count"))
    if not locs.get("HOSPITAL"):
        return None                      # the first hospital is the ladder's (and the urgent rule's)
    h = _d(s.get("health"))
    cit = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    have = sum(int(_d(z).get("beds") or 0) for hosp in _l(h.get("hospital")) for z in _l(_d(hosp).get("zones")))
    if isinstance(h.get("resting"), int):
        resting = h["resting"]
    else:                                # an older bridge: the listed patients waiting for a treatment
        resting = sum(1 for p in _l(h.get("patients")) if isinstance(p, dict) and _l(p.get("needs")))
    unbedded = resting - have
    base = math.ceil(cit / 20 * factor(traits, "welfare")) + 2
    want = max(4, min(cfg["hospital_beds_max"], max(base, resting)))
    # (0.105.113 item11) Welfare above 0 is generosity: the hospitals grow to
    # the beds the slider sizes for the fort (citizens / 20 x 2^(Welfare/100) + 2),
    # not only when the wounded lie on the floor. F (Garden fort, Welfare +40,
    # 97 dwarves) had its first hospital's 4 beds, A (War-hold, -40, 93) the same
    generous = ((traits.get("welfare", 0) or 0) > 0
                and min(cfg["hospital_beds_max"], base) - have >= cfg.get("hospital_welfare_grow_min", 4))
    if (unbedded < cfg["hospital_outside_min"] and not generous) or have >= want:
        return None
    return {"unbedded": unbedded, "resting": resting, "have": have, "want": want, "citizens": cit,
            "beds": max(4, min(20, want - have)), "generous": unbedded < cfg["hospital_outside_min"]}

DIG_FIRST_KINDS = {"hospital", "tombs"}      # (0.104.128) levels dug before the rest


# (0.105.31) what a well's undug channel waits on (the bridge's well_check
# cause) -> what the AI does about it. (0.105.35) Said, not Needs you: nothing
# here waits for the player (was "what the player can do")
WELL_DIG_ASK = {
    "no_miners": "the AI's labour rules put dwarves on Mining (and the fort makes a pick when it has none)",
    "unreached": "the AI gives the spot up and picks another if no dwarf gets to it",
    "no_ground": "the AI gives the spot up and picks another",
    "marked": "the AI designates it a channel again (marker designations are never dug)",
    "wrong_designation": "the AI designates it a channel again",
    "unworked": "the AI renews the channel job at a higher priority; if still nothing, it gives the spot up "
                "and picks another",
    "no_designation": "the AI gives the spot up and picks another",
}


def _well_dig_rule(s: dict, memory, cfg: dict, p: dict, rec: dict, days: int, now: int,
                   proposals: list, notes: list | None) -> None:
    """(0.105.31) Wells nobody channels: shore wells in all six forts sat at
    "0 of 1 tiles dug" 14-80 days (E: a year, four times on one tile), a
    DigChannel job no miner took, and nothing could raise a channel. Its job
    renewed (well_renew_days, then weekly), and from dig_stall_days the
    cause said with what is being done (0.105.35: a note, not Needs you)."""
    dig = _d(p.get("dig"))
    if int(dig.get("dug") or 0) > 0:
        return
    chk = _d(dig.get("well_check"))
    cause = chk.get("cause")
    renewable = cause in (None, "unworked", "waiting", "wrong_designation", "marked")
    last = rec.get("renewed")
    if (renewable and days >= cfg["well_renew_days"]
            and (not isinstance(last, int) or now - last >= cfg["dig_raise_again_days"] * TICKS_PER_DAY)):
        # (0.107.1) renewed once for nothing: before all other digging (23 Dec: 7 renewals at 2, 53 days)
        pri = 1 if p.get("urgent") or int(dig.get("renewed") or 0) >= 1 else 2
        proposals.append(Proposal("well_dig", {"type": "renew_well_dig", "project_id": p["id"], "priority": pri},
                                  f"the well level (project {p['id']}): its channel not dug in {days} days"
                                  + (f" ({chk.get('text')})" if chk.get("text") else "")
                                  + f": the channel job renewed at priority {pri}", 3))
        # (0.105.33) rec["renewed"] is set in planner.record once done: one
        # held by the cycle's limits is asked again
    if notes is not None and cause in WELL_DIG_ASK and days >= cfg["dig_stall_days"]:
        where = (f" at x{chk.get('x')} y{chk.get('y')} elevation {chk.get('elevation')}"
                 if chk.get("x") is not None else "")
        give_up = max(0, int(cfg["unreached_dig_days"]) - days)
        notes.append(f"the well's channel{where} hasn't been dug in {days} days: {chk.get('text') or cause}. "
                     f"{WELL_DIG_ASK[cause][0].upper()}{WELL_DIG_ASK[cause][1:]}"
                     + (f" (the spot is given up in {give_up} days)" if give_up else ""))


def _project_steps(s: dict, cfg: dict, projects: list, proposals: list, notes: list, memory) -> None:
    """Advance open and decorating projects in report order."""
    from planner_dress import rooms_ready
    # Move projects along. The game says what's next for each one; older
    # bridges don't, so the phases are also read directly.
    for p in projects:
        dig, fur = p.get("dig") or {}, p.get("furnish") or {}
        step = p.get("next")
        if step is None and "next" not in p:
            if p.get("phase") == "dig" and dig.get("total") and dig.get("dug") == dig.get("total"):
                step = "furnish"
            elif p.get("phase") == "furnish" and fur and fur.get("done", 0) == fur.get("placed", 0):
                step = "finish"
        what = f"{p.get('kind')} level #{p.get('id')}"
        if step == "furnish":
            if s["tools"].get("buildingplan") is True:
                left = f" ({dig['stuck']} spots the game cancelled stay rock)" if dig.get("stuck") else ""
                proposals.append(Proposal("project", {"type": "furnish_project", "project_id": p["id"]},
                                          f"{what} is dug out: furnish it{left}", 3))
            else:
                notes.append(f"{what} is dug, waiting for buildingplan to be on")
        elif not step and cfg.get("shops_early_on") is True and rooms_ready(p) and _d(s.get("tools")).get("buildingplan") is True:
            proposals.append(Proposal("project", {"type": "furnish_project", "project_id": p["id"], "early": True},
                                      f"{what} is still being dug ({dig.get('dug')} of {dig.get('total')} tiles), but the "
                                      f"room of its {', '.join(rooms_ready(p))} is ready: build there now", 3))
        elif step == "finish":
            # Includes levels with nothing to build (storage: only stockpiles).
            proposals.append(Proposal("project", {"type": "finish_project", "project_id": p["id"]},
                                      f"{what} is fully built", 3))
        elif step == "cancel":
            action = {"type": "cancel_project", "project_id": p["id"]}
            memorial = (p.get("summary") or {}).get("memorial")
            if memorial:
                action["memorial"] = memorial      # owed again; built elsewhere
            proposals.append(Proposal("project", action,
                                      f"{what}: {dig.get('stuck', 0)} of {dig.get('total', 0)} tiles were "
                                      "cancelled by the game (e.g. damp stone); give up on this spot", 3))
        elif step == "engrave":
            lost = _d(p.get("decor")).get("smooth_lost")
            if lost and not _d(p.get("decor")).get("timed_out"):
                from features.f_smooth import no_room
                full = no_room(s, cfg, memory, lost)
                if full:                    # (0.113) else marked and set aside again by turns
                    notes.append(f"{what}: {lost} tiles of rock stay rough for now: {full}")
                    continue
            proposals.append(Proposal("project", {"type": "engrave_project", "project_id": p["id"]},
                                      f"{what}: {_d(p.get('decor')).get('smooth_lost')} tiles of rock are rough and "
                                      "nobody was asked: marked again" if _d(p.get("decor")).get("smooth_lost") else
                                      f"{what} is smoothed: engrave its halls", 3))
        elif step != "furnish" and p.get("phase") == "dig" and (dig.get("stuck") or dig.get("marked")):
            if dig.get("marked"):
                # (0.105.35) nothing waits for the player: the AI makes them real (was Needs you)
                proposals.append(Proposal("project", {"type": "unmark_project_dig", "project_id": p["id"]},
                                          f"{what}: {dig['marked']} tiles are designated in marker (blueprint) "
                                          "mode, which dwarves never dig: make them real dig designations", 3))
            if dig.get("stuck"):
                # (0.100.1, overnight run) nothing left being dug and the rest no
                # longer designated: it never finishes, and it held a building
                # slot (with a stuck well, both slots) for five game years while
                # it waited for the player. After STUCK_PROJECT_DAYS it's given up.
                started = stamp_tick(p.get("started"))
                age = (abs_tick(s) - started) // TICKS_PER_DAY if started is not None else None
                # (R37 1b) a job nobody holds (`queued`) is still a job on it
                jobs_on = int(dig.get("digging") or 0) + int(dig.get("queued") or 0)
                if not jobs_on and not dig.get("marked") and age is not None \
                        and age >= cfg["stuck_project_days"]:
                    proposals.append(Proposal("project", {"type": "cancel_project", "project_id": p["id"]},
                                              f"{what}: {dig['stuck']} tiles are no longer designated and nothing "
                                              f"is being dug ({age} days since it started): give it up, so the "
                                              "slot goes to the next level", 3))
                elif not dig.get("marked"):
                    # (0.105.35) said, not Needs you: the AI gives it up itself
                    left = (" once its stalled dig is given up (it has no start date)" if age is None
                            else " once nothing more is being dug" if jobs_on
                            else f" in {max(1, cfg['stuck_project_days'] - age)} day(s)")
                    notes.append(f"{what}: {dig['stuck']} tiles are no longer designated, so it won't finish: "
                                 f"the AI gives it up{left}, so the slot goes to the next level")


def _dig_stall_rule(s: dict, memory, cfg: dict, open_: list, proposals: list, notes: list | None = None) -> None:
    """(0.104.110, the 38-year soak) Teacheroar's tomb level sat at 235 of 240
    tiles for three game years ("5 being dug") and a bedroom level at 0 of 89
    for one, and with only two building slots nothing new was started from
    y76. A level with no tile dug for dig_stall_days: its dig jobs let go of
    their workers (a dwarf who took one and then lay in the hospital held it);
    still nothing after dig_stall_furnish_days and 90%+ dug: furnished
    without the last tiles."""
    import ruler_hurry
    import dig_keepers      # (0.109 x3) the miners kept to a level that stands still
    dig_keepers.free_miners(s, cfg, proposals)
    now = abs_tick(s)
    seen = _d(memory.dig_seen)
    memory.dig_seen = seen
    live = set()
    from planner_upkeep import cfg_of
    yield_days = int(cfg_of(cfg, "upkeep_dig_yield_days"))
    cursed = bool(((s.get("threats") or {}).get("were") or {}).get("list"))
    dead_ = _d(s.get("dead"))
    # (0.107.3) tombs before all else only for a body or a ghost (A, winter 250: nobody dead, and a tomb
    # level dug at 2 with the workshops, the well and the beds at 4); the dead unread: as before
    tombs_now = not yield_days or not dead_ or "error" in dead_ or bool(dead_.get("unburied") or dead_.get("ghosts"))

    # (0.109) nothing before a cursed dwarf's walled cell still to be dug: at 1 beside them the tavern's 61
    # tiles took the miners (the bench, 23 Dec: no cell dug in five days, 3 dead)
    ww = _d(s.get("werewatch"))
    vaults = (cursed and cfg.get("weres_dig_first_on") is not False and ww.get("on") is not False
              and isinstance(ww.get("digging"), int) and ww["digging"] > 0)

    def rush(p):
        """(0.107.3) Other levels that are urgent and still being dug."""
        return [q for q in open_ if q is not p and q.get("phase") == "dig" and yield_days
                and (q.get("urgent") or q.get("kind") == "hospital" or (q.get("kind") == "were_cells" and cursed))
                and int(_d(q.get("dig")).get("dug") or 0) < int(_d(q.get("dig")).get("total") or 0)]
    for p in open_:
        if p.get("phase") != "dig" or not isinstance(p.get("id"), int):
            continue
        report_row, p = p, ruler_hurry.level(p, memory, cfg)      # (0.109.5) the ruler's, needed by the fort: as urgent
        dig = _d(p.get("dig"))
        dug, total = int(dig.get("dug") or 0), int(dig.get("total") or 0)
        if total <= 0:
            continue
        k = str(p["id"])
        live.add(k)
        rec = seen.get(k)
        if not isinstance(rec, dict) or rec.get("dug") != dug:
            seen[k] = {"dug": dug, "tick": now}
            if isinstance(rec, dict) and rec.get("raised_ok"):
                seen[k]["raised_ok"] = rec["raised_ok"]    # (0.104.128) raised once is enough
                if rec.get("raised_pri"):
                    seen[k]["raised_pri"] = rec["raised_pri"]
            continue
        days = (now - int(rec.get("tick") or now)) // TICKS_PER_DAY
        what = f"the {p.get('kind')} level (project {p['id']})"
        if p.get("kind") == "well" and p.get("dig_done", "open") == "open":
            _well_dig_rule(s, memory, cfg, p, rec, days, now, proposals, notes)    # (0.105.31)
        # (0.104.128) dug first: an urgent level, or one with nothing dug for
        # weeks while other digging takes the miners (Teacheroar: the new
        # hospital 0 of 175, a bedrooms level 0 of 89 for years, at priority 4
        # with 260 tiles waiting elsewhere)
        raised = rec.get("raised_ok")
        # (0.104.134) asked again a week on while still nothing is dug (its
        # old jobs renewed at the new priority)
        again = isinstance(raised, int) and dug == 0 and now - raised >= cfg["dig_raise_again_days"] * TICKS_PER_DAY
        # (0.105.30 live fixes) never a well: its one tile is a channel on a
        # floor (dig_done "open"), and prioritize_dig raises only WALL tiles,
        # so every ask came back "nothing left to dig" (8 Nov: 119 refusals
        # in all six forts, "the well level: 0 of 1 tiles dug")
        # (fix148 B8) nor a way in: its tiles are stairs and channels at its own
        # priority (1 when cut off), no WALL tile under a 'd' that
        # prioritize_dig raises: "nothing left to dig" every cycle (12/h on F)
        # (0.107.1) a level begun and then left: its last tiles lie furthest from the
        # miners, who always take the nearest digging first (23 Dec: a barracks 87 of 159
        # with none for 28 days, a storage level 123 of 136 with none for 57, all its
        # jobs reachable, dry and cold): dug first after upkeep_dig_finish_days, first of all
        # when that changed nothing for as long again
        fin_days = int(cfg_of(cfg, "upkeep_dig_finish_days"))
        begun = fin_days > 0 and 0 < dug < total and days >= fin_days
        since = now - raised if isinstance(raised, int) else None
        finish = begun and (since is None or since >= fin_days * TICKS_PER_DAY)
        # (0.107.3) the miners are at an urgent level, where they belong: a level left for it isn't raised
        # beside it (nor ever before it: priority 1) while that one gets on, yield_days at most
        mine = p.get("urgent") or p.get("kind") == "hospital" or (p.get("kind") == "were_cells" and cursed)
        first = [] if mine else rush(report_row)
        if finish and first and days < yield_days and any(
                now - int(_d(seen.get(str(q.get("id")))).get("tick") or now) < fin_days * TICKS_PER_DAY for q in first):
            finish = False
        if vaults and int(rec.get("raised_pri") or 0) == 1:
            rec["raised_pri"] = 2                # (the game put it back: at 1 again when next due, not a week later)
        # (0.109.2) a landmark's lower level is dug down its own stair once the level above is: with no tile
        # in reach a raise does nothing (24 Dec: 36 raises each of A's and B's lower halls)
        below = p.get("kind") == "landmark" and dug == 0 and _d(dig.get("reach")).get("reachable") == 0 \
            and _d(dig.get("reach")).get("partial") is not True
        # (0.119) a cavern well is stairs, a gallery and a shaft of many levels: raised as any level, but for the last ones,
        # held until its gate's parts are there (28 Dec, the War-hold's: 90 tiles at 4, asked on day 124, done on day 423)
        shaft = (p.get("kind") == "well" and _d(p.get("summary")).get("cavern") is True
                 and total - dug - int(dig.get("held") or 0) > 0)
        if (dug < total and not below and not (vaults and raised) and (not raised or again or finish)      # (0.104.129: 0.104.128's "raised" marked held ones too)
                and (shaft or p.get("kind") not in ("well", "way_in", "dig_way_in"))
                and (p.get("urgent") or (p.get("kind") in DIG_FIRST_KINDS and (p.get("kind") != "tombs" or tombs_now))
                     # (R37 merge) an early (not urgent) were-cell level once anyone is cursed
                     or (p.get("kind") == "were_cells"
                         and bool((((s.get("threats") or {}).get("were") or {}).get("list"))))
                     or finish
                     or (dug == 0 and days >= cfg["dig_raise_days"]))):
            pri = 1 if raised and (again or finish) and int(rec.get("raised_pri") or 0) == 2 and not first else 2
            # (0.118t) the wounded wait for it: first of all at once (27 Dec: 12 to 14 of 112 tiles in 21 days at 2, behind
            # a dining level at 1; then 92 in 11 days at 1)
            if p.get("kind") == "hospital" and p.get("urgent") and not vaults:
                pri = 1
            keep = dig_keepers.keep_miners(s, cfg, dig) if fin_days > 0 and days >= fin_days else 0
            spare = p.get("ruler") is True and p.get("hurry") != ruler_hurry.URGENT      # (0.109.4) the ruler's: only miners the fort's own digging can spare
            if keep and spare and not dig_keepers.ruler_may_keep(s, memory, cfg, report_row, open_, seen, fin_days * TICKS_PER_DAY):
                keep = 0
            proposals.append(Proposal("dig_first", {"type": "prioritize_dig", "project_id": p["id"], "priority": pri,
                                                    **({"miners": keep} if keep else {}),
                                                    **({"spare": True} if keep and spare else {})},
                                      f"{what}: {dug} of {total} tiles dug"
                                      + (f", none for {days} days" if days else "")
                                      + f": dig it before the rest (priority {pri})"
                                      + (f", {keep} miner(s) kept to digging{dig_keepers.miners_doing(s)}" if keep else ""),
                                      4 if finish and not p.get("urgent") else 3))
            # (marked raised in planner.record, once the game took it: a
            # proposal held by the cycle's limits is asked again)
        jobs = "; ".join(str(w) for w in _l(dig.get("waiting"))[:3])
        # (R37 1b) `digging`: jobs a dwarf holds; `queued`: jobs nobody holds
        # (an older bridge counted both as `digging`)
        held, queued = int(dig.get("digging") or 0), int(dig.get("queued") or 0)
        tried = rec.get("free_tried")
        # (0.105.48, K7c) never over a held or closed cavern shaft: the bridge refuses it
        shaft_shut = bool(dig.get("held")) or dig.get("shaft_open") is False
        if (not p.get("cottage_court") and days >= cfg["dig_stall_furnish_days"]
                and dug >= 0.9 * total and dug < total and not shaft_shut):
            proposals.append(Proposal("project", {"type": "furnish_project", "project_id": p["id"], "stalled": True},
                                      f"{what}: {dug} of {total} tiles dug and none for {days} days"
                                      + (f" ({jobs})" if jobs else "") + ": furnish it without the last ones", 3))
        elif (days >= cfg["dig_stall_days"] and held + queued > 0 and not rec.get("freed")
              # (0.107.1) a well's one channel tile is _well_dig_rule's: nothing here renews it
              and not (p.get("kind") == "well" and total <= 1)
              and (not isinstance(tried, int) or now - tried >= cfg["dig_raise_again_days"] * TICKS_PER_DAY)):
            taken = (f"{held} are taken" if held else "") + (" and " if held and queued else "") \
                + (f"{queued} wait for a miner" if queued else "")
            proposals.append(Proposal("dig_jobs", {"type": "free_dig_jobs", "project_id": p["id"]},
                                      f"{what}: no tile dug for {days} days though {taken}"
                                      + (f" ({jobs})" if jobs else "")
                                      + ": let other miners take them, and renew the jobs nobody holds", 3))
            # (0.105.33) rec["freed"] is set in planner.record once done; (R37 1b)
            # only when a worker was let go or a job renewed: an empty answer
            # books rec["free_tried"], asked again dig_raise_again_days on
    for k in list(seen):
        if k not in live:
            del seen[k]


def _redig_rule(open_: list, proposals: list) -> None:
    """(0.105.48, K7c) A well's shaft or stairs, a gallery or a way in's steps
    that lost their designation (dig.redig_due in the report) are designated
    again by the redig_projects action. The report used to do it itself,
    every cycle and even while the AI was halted."""
    due = [p for p in open_ if p.get("phase") == "dig" and isinstance(p.get("id"), int)
           and int(_d(p.get("dig")).get("redig_due") or 0) > 0]
    if not due:
        return
    n = sum(int(_d(p.get("dig")).get("redig_due") or 0) for p in due)
    what = ", ".join(f"the {p.get('kind')} level (project {p['id']})" for p in due[:3])
    proposals.append(Proposal("redig", {"type": "redig_projects"},
                              f"{what}: {n} shaft, stair, gallery or hall tile(s) lost their designation: "
                              "designate them again", 3))


def barracks_wanted(s: dict, traits: dict, memory) -> bool:
    """A militant fort (Militarism 50+), one with soldiers, or (r2 h8) one
    whose season's choice is barracks (R-F: 16 seasons of `raise:barracks`
    in a fort under Militarism 50 with no soldiers, and no barracks ever
    started: the choice could not act)."""
    if (traits.get("militarism", 0) or 0) >= 50 or _d(s.get("military")).get("soldiers"):
        return True
    if memory is None:
        return False
    try:
        import season
        return season.raised(memory, abs_tick(s)) == "barracks"
    except Exception:  # noqa: BLE001  (an odd memory: the old gate alone)
        return False


def room_size(traits: dict) -> int:
    """Fort size trait -> bedroom size: small 2x2, normal 3x3, large 4x4."""
    size = traits.get("size", 0)
    return 2 if size <= -50 else 4 if size >= 50 else 3


def more_temple(s: dict, traits: dict, cfg: dict, most: int | None = None):
    """(0.102.1) The god most of the fort's distracted dwarves pray to with
    no temple of their own, for a devout fort that has its first temple:
    (name, deity hf id, dwarves), or None. At most one temple per 50 Piety
    beyond the first. (0.105.23, 14.1 step 4b) At Piety `temple_god_piety`
    and up, the god most citizens pray to (met or not: the bridge's
    `worship`) with no temple of their own, once no distracted dwarves ask:
    the Monastery's temple per god (Piety 150 built one temple to all gods,
    and nobody was distracted enough to ask for more)."""
    piety = traits.get("piety", 0) or 0
    if piety < cfg["temple_more_piety"]:
        return None
    nd = _d(s.get("needs"))
    ids = _d(nd.get("deity_ids"))
    temples = [e for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict) and e.get("type") == "TEMPLE"]
    if len(temples) >= (1 + int(piety // 50) if most is None else most):          # (0.119 yearfour) most: its caller's own line
        return None
    # (0.105.23) a god served by a religion's temple has one too
    have = {e.get("deity_hf") for e in temples} | {h for e in temples for h in _l(e.get("religion_deities"))}
    for n, god in sorted(((int(v or 0), g) for g, v in _d(nd.get("deities")).items()), reverse=True):
        hf = ids.get(god)
        if n >= cfg["temple_more_worshippers"] and isinstance(hf, int) and hf not in have:
            return god, hf, n
    if piety >= cfg["temple_god_piety"]:
        for n, god in sorted(((int(v or 0), g) for g, v in _d(nd.get("worship")).items()), reverse=True):
            hf = ids.get(god)
            if n >= cfg["temple_god_worshippers"] and isinstance(hf, int) and hf not in have:
                return god, hf, n
    return None


def has_grand_temple(s: dict, memory) -> bool:
    """(0.105.23, 14.1 step 4b) The fort has a grand temple, or one under
    way: a temple complex (DF's tier 2), an open temple level dug grand, or
    a grand temple the AI started (remembered: the report keeps no size)."""
    if any(isinstance(e, dict) and e.get("type") == "TEMPLE" and int(e.get("tier") or 0) >= 2
           for e in _l(_d(s.get("locations")).get("list"))):
        return True
    if any(isinstance(p, dict) and p.get("kind") == "temple" and _d(p.get("summary")).get("temple") == "grand"
           for p in _l(_d(s.get("projects")).get("open"))):
        return True
    return bool(memory is not None and _d(getattr(memory, "culture", None)).get("grand_temple"))


def tombs_short(s: dict, citizens: int, cfg: dict, memory=None) -> int:
    """How many more free tombs the fort should have (0 if enough, or unknown)."""
    if "dead" in s.get("_errors", {}):
        return 0
    d = _d(s.get("dead"))
    unburied = int(d.get("unburied") or 0)
    why = _d(d.get("why"))
    if why and isinstance(why.get("free"), int):
        # (0.104.101) the bodies a hauler can take now, as the bridge counts them:
        # a body both outside and unreachable was subtracted twice (Teacheroar:
        # 27 unburied, 9 free, 14 outside, 18 out of reach -> 0, a 4-coffin level)
        unburied = int(why["free"]) + sum(int(why.get(k) or 0) for k in ("forbidden", "in_job", "carried"))
    elif why:
        # (0.104.38) only the bodies a tomb can take: Enxah's overnight run dug
        # 23 tomb levels for 35 bodies outside or out of reach, 71 tombs free
        unburied = max(0, unburied - sum(int(why.get(k) or 0) for k in ("outside", "unreachable", "not_ours", "dump")))
    want = max(cfg["min_free_tombs"], math.ceil(citizens * cfg["free_tombs_per_dwarf"])) + unburied
    if memory is not None and has_rule(memory.culture, "lay_the_dead"):
        want *= 2                                   # (0.103.1, Haunted)
    return max(0, want - (d.get("free_tombs") or 0))
