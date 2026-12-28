"""(0.105.0) Threats that were only noted before, now answered (round 3).

The bridge's `threats` report (lua/ai-threats.lua) says where fire burns,
who sits caught in a cage, thieves and snatchers about, the walking dead,
evil clouds and a reanimating land, werebeast citizens and the moon, great
dangers out on the surface, and who fetches the wounded. Each gets a rule:

  1. fire: the tiles round it restricted and the jobs beside it taken off
     (lifted once it is out); the alarm is held while it is near the dwarves;
  2. prisoners: a cage room inside the fort; the Rules tab's choice (keep,
     release outside, kill) - only "keep" can be done safely through DFHack,
     so the others are said and the prisoners kept;
  3. thieves and snatchers: the squads sent at one inside the fort, and cage
     traps at every gated entrance once one was seen or the world has goblins;
  4. the undead, an evil cloud on the surface: the alarm (everyone inside,
     no surface work) until clear; bodies lying out in a reanimating land
     rotted away when nothing threatens;
  5. werebeast citizens: a cell (a jail or a free bedroom, its doors locked
     once they're in) for the days round the full moon, learned from the
     changes seen; let out after;
  6. great beasts in the caverns: every cavern opening on record locked,
     whatever the squads could do (0.105.26); unlocked once it has gone;
     every opening onto a cavern gets a door or hatch straight away;
  7. a great danger on the surface near dwarves out there: the alarm;
  8. nobody has DF's Recover wounded labour: two dwarves put on it;
  9. (0.105.54, "fight back") the great beast sealed out of the caverns gets a
     kill plan (beast_tactic: planner_matchup.beast_plan on its facts):
     melee only when nothing it breathes or spins makes closing in suicidal
     and the squads are about even; ranged from behind a cavern opening's
     fortifications; else a cage trap line or the lure pocket (planner_lure)
     while the fort builds toward the fight, what is missing said. Ready:
     the squads posted (stationed at the door, or on the archer post), then
     the seal opened for the fight (_beast_hunt); shut again when the fight
     goes badly, a citizen goes down, or it never comes.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import (AGENDA_THEMES, LIMIT_EXEMPT, PLANNER_CONFIG, Proposal, STEER_PROTECTED, TICKS_PER_DAY, abs_tick, ask_player,
                          can_fight, can_post, crowded_thief, player_rules, reachable_threats, thief_rows, _traits)

__all__ = ["_threat_rules", "threat_alert", "alarm_held", "threat_rules_of", "moon_due", "moon_phase_due", "moon_clearly_past", "moon_change_close", "MOON_PHASES", "WERE_FULL_PHASE", "PRISONER_CHOICES", "THREAT_CONFIG",
           "note_intrusions", "unseen_intrusion", "lone_sneaker", "watch_spots", "thief_watchers"]

PRISONER_CHOICES = ("keep", "release", "kill")

# (0.105.0) the round's own settings, added to the planner's (cooldowns are read from there by select())
THREAT_CONFIG = {
    "fire_guard_cooldown_ticks": 100,        # the fire guard every ~2 hours while it burns
    "fire_guard_near": 40,                   # a fire this close to the dwarves (levels count 3) is guarded
    "fire_guard_radius": 6,
    "fire_guard_jobs": 40,                   # jobs beside the fire taken off at most each time
    "prisoner_room_cooldown_ticks": 7 * 1200,
    "thief_traps": 3,                        # cage traps at a gate once thieves or snatchers were seen
    "thief_crowd_min": 3,                    # (0.105.51) people within a few tiles of a thief: no squad sent in
    "undead_near": 30,                       # the walking dead this close to a dwarf: the alarm
    "evil_cloud_near": 40,                   # an evil cloud this close to a dwarf out on the surface
    "surface_danger_near": 40,               # a great danger this close to a dwarf out there
    "rare_dangers_on": True,                # (0.110, 2.5) answers to a vampire and to risen dead that could not work, mended
    "reanimate_corpses": 5,                  # bodies lying out in a reanimating land: rotted away
    "reanimation_cooldown_ticks": 7 * 1200,
    "moon_days": 25.85,                      # (0.106 weres) DF's moon: 403,200 / 13 = 31,015 ticks from one full moon to the next
    "moon_before_days": 3,                   # in the cell this long before the expected change...
    "moon_after_days": 2,                    # ...and this long after
    "moon_cell_cooldown_ticks": 300,
    "were_cells_cooldown_ticks": 1200,       # (0.105.115 item24) the cells' level and their links: a day apart
    "were_cells_max": 16,                    # ...and no more cells than this in all
    "were_cells_early": 2,                   # (R37 item1) cells of the level dug before anyone is cursed...
    "were_cells_min_pop": 20,                # ...once the fort has this many dwarves (and isn't young)
    "seal_cavern_cooldown_ticks": 600,
    "seal_missing_days": 7,                  # (0.105.0 review) a sealed layer gone from the report: unlocked after
    "threat_alarm_max_days": 7,              # (0.105.0 review) the threats round holds the alarm this long at most
    "cavern_alarm_max_days": 3,              # (v35 fix) the alarm held for citizens in the caverns this long at most
    "cavern_realarm_days": 7,                # (0.105.51) after that, no new alarm for the caverns this long
    "seal_destroyer_alarm_days": 3,          # (r140 verifier) a building destroyer near a way down holds the alarm this long at most
    "rescue_labor_cooldown_ticks": 14 * 1200,
    "beast_open_days": 3,                    # (0.105.54) the seal open this long for a fight that never came: shut
    "beast_retry_days": 7,                   # ...and not opened again for this long
}
PLANNER_CONFIG.update({k: v for k, v in THREAT_CONFIG.items() if k not in PLANNER_CONFIG})

# (0.105.0) the fire guard and the moon cells wait for no action slot, and the strategist never holds them
LIMIT_EXEMPT.update({"fire_guard", "moon_cell"})
STEER_PROTECTED.update({"fire_guard", "moon_cell", "seal_cavern", "were_cells"})

AGENDA_THEMES.update({"fire_guard": "keep the dwarves away from the fire", "prisoners": "a cage room for prisoners",
                      "thieves": "keep thieves and snatchers out", "undead": "keep the dwarves in from the dead",
                      "reanimation": "rot the bodies an evil land would raise",
                      "moon_cell": "lock the werebeasts in for the full moon",
                      "were_cells": "werebeast cells behind drawbridges",
                      "seal_cavern": "seal the cavern against a beast", "rescue_labor": "fetch the wounded",
                      "cavern_openings": "doors on the ways into the caverns",
                      "beast_hunt": "kill the great beast in the caverns"})


def note_intrusions(state: dict, memory, events: list) -> int:
    """(0.105.30 live fixes) DF's invasion records, from the bridge's events,
    kept for the alarm (unseen_intrusion): {tick, civ, invaders}. E (8 Nov):
    `invasion civ_id -1, invaders_now 1` at 13:50:49 was the hidden thief, a
    weasel woman who had asked the mayor for meetings since 13:44; she was
    "spotted sneaking around" only at 13:51:07, among the dwarves, and the
    alarm came then, with the fight already on (3 citizens dead). A new
    record replaces the last (and what the player did about it). Returns how
    many records came."""
    now = abs_tick(state)
    if not isinstance(now, int):
        return 0
    n = 0
    for e in events or []:
        if isinstance(e, dict) and e.get("kind") == "invasion":
            memory.intrusion = {"tick": now, "civ": e.get("civ_id"),
                                "invaders": e.get("invaders_now") if isinstance(e.get("invaders_now"), int) else None}
            from planner_army_round import note_announced
            note_announced(memory, e, now)       # (0.119) a siege's size
            n += 1
    return n


def unseen_intrusion(s: dict, memory, cfg: dict):
    """(0.105.30 live fixes) DF's last invasion record ({tick, civ, invaders})
    while it is under `intrusion_alert_days` old and the player hasn't
    lowered the alarm the AI sounded for it, and no enemy able to reach the
    dwarves has been seen since (then the usual rules have them), else None.
    Thieves and snatchers hide until spotted; the record is the only word of
    them."""
    rec = getattr(memory, "intrusion", None)
    if not isinstance(rec, dict) or not isinstance(rec.get("tick"), int) or rec.get("cleared"):
        return None
    seen = getattr(memory, "last_threat_tick", None)
    if isinstance(seen, int) and seen >= rec["tick"]:
        return None
    now = abs_tick(s)
    days = int(cfg.get("intrusion_alert_days", 2) or 0)
    if not isinstance(now, int) or days <= 0 or not 0 <= now - rec["tick"] < days * TICKS_PER_DAY:
        return None
    return rec


def lone_sneaker(rec) -> bool:
    """(0.105.51) Is DF's invasion record a lone sneaker: one invader (or
    none counted) of no civilisation (civ_id -1)? Those are artifact seekers
    and lone thieves: the R3 run (15 Nov) had 17 such records in six forts
    and no other kind; each raised the full alarm (B 4, C 5, F 1) for one
    hero the intruder guard (planner_holdfast) meets at the stair and the
    artifact. A siege's record names its civilisation."""
    if not isinstance(rec, dict):
        return False
    civ, n = rec.get("civ"), rec.get("invaders")
    return civ in (None, -1) and (n is None or (isinstance(n, int) and n <= 1))


def threat_rules_of(s: dict) -> dict:
    """The round's Rules-tab switches (lua/ai-overseer-settings.lua), with their defaults."""
    st = s.get("settings") if isinstance(s.get("settings"), dict) else {}
    pr = st.get("prisoners")
    return {"prisoners": pr if pr in PRISONER_CHOICES else "keep",
            "moon_cells": st.get("moon_cells") is not False,
            "seal_caverns": st.get("seal_caverns") is not False}


# (r6 c2) kept local: unlike util's helpers (THREAT_CONFIG)
def _c(cfg: dict, k: str):
    return cfg.get(k, THREAT_CONFIG[k])


from util import is_num as _num  # noqa: E402  (r6 c2) was a copy here


def threat_alert(s: dict, cfg: dict) -> str:
    """Why the alarm should be up for this round's threats ("" if none): the
    walking dead near the dwarves, an evil cloud near those out on the
    surface, a great danger on the surface near those out there.
    (0.105.47) farther with Caution above 0, never nearer (brain/alarm_caution.py)."""
    from alarm_caution import near_for
    from planner_lurkers import undead
    t = _d(s.get("threats"))
    u = undead(_d(t.get("undead")), cfg)
    for x in _l(u.get("list")):
        # (0.105.0 review) only the dead that can walk to the dwarves (walled-off
        # cavern undead never could), near them; and not the dead a reanimating
        # land keeps on the surface (not invaders, not great dangers: they never
        # leave, as held_off_threats has said since 0.104.139)
        if not isinstance(x, dict) or x.get("can_reach_dwarves") is not True:
            continue
        if x.get("outside") and not x.get("invader") and not x.get("great"):
            continue
        if not _num(x.get("distance")) or x["distance"] <= near_for(s, cfg, "undead_near", 30):
            return f"the walking dead ({x.get('name') or 'undead'}) near the dwarves"
    if _num(u.get("cloud_outside_near")) and u["cloud_outside_near"] <= near_for(s, cfg, "evil_cloud_near", 40):
        return (f"an evil cloud{' of ' + str(u['cloud_material']) if u.get('cloud_material') else ''} "
                f"{u['cloud_outside_near']} tiles from dwarves on the surface")
    for x in _l(_d(t.get("surface")).get("list")):
        if (isinstance(x, dict) and x.get("great") and _num(x.get("distance_outside"))
                and x["distance_outside"] <= near_for(s, cfg, "surface_danger_near", 40)):
            return f"{x.get('name') or 'a great beast'} on the surface near dwarves out there"
    return ""


MOON_PHASES = 28        # DF's world_data.moon_phase runs 0..27 (one turn ~25.5 days)
WERE_FULL_PHASE = 27    # (verifier) vanilla interaction_werebeast: [CE:PERIODIC:MOON_PHASE:27:0]
WERE_LEAD_PHASES = 8    # (0.105.96) the cursed into their cells this many phases (~days) before the change
WERE_PAST_PHASES = 2    # (0.105.114) let out only this many phases (~days) past every change phase, at the least
WERE_MOVE_PHASES = 3    # (0.105.115 item18) this close to the change (or in it), a cursed dwarf outside the cell is moved in


def moon_phase_due(changes: list, phase, cfg: dict) -> bool | None:
    """(0.105.76) Is the change near, by DF's moon phase? The changes seen
    happen at one phase (E, 22 Nov: four changes, all at phase 27, ~25.5 days
    apart, so the 28-day count slipped ~2.5 days a moon). Due from
    `moon_before_days` phases before that phase to `moon_after_days` after.
    None when no change with a phase was seen or the phase is unread."""
    phases = [int(c["phase"]) for c in changes if isinstance(c, dict) and _num(c.get("phase"))]
    if not phases or not _num(phase):
        return None
    # (0.105.103) due by ANY phase a change was seen at, not the commonest
    # one: a beast still changed a day later adds a 28 or a 0, the commonest
    # shifted, and E's cells were let out and taken again twice before the
    # 24 Nov 08:17 moon (07:55, 08:07); Olon and Solon changed outside theirs
    def near(at):
        d = (int(phase) - at) % MOON_PHASES
        return d >= MOON_PHASES - _c(cfg, "moon_before_days") or d <= _c(cfg, "moon_after_days")
    return any(near(at) for at in set(phases))


def moon_clearly_past(changes: list, phase, cfg: dict) -> bool:
    """(0.105.114) May the cells be let out, by DF's moon phase? Only when
    the phase was read and is WERE_PAST_PHASES beyond the moon_after_days
    window after every phase a change was seen at, and not yet in the lead before
    the next one. E, 25 Nov: at ~1 phase a cycle the release came 1-3 phases
    after the change; anything unread or unknown keeps them in."""
    phases = [int(c["phase"]) for c in changes if isinstance(c, dict) and _num(c.get("phase"))]
    if not phases or not _num(phase):
        return False
    past = _c(cfg, "moon_after_days") + WERE_PAST_PHASES      # d counts from the change's phase: 4 = 3 phases on
    lead = max(_c(cfg, "moon_before_days"), WERE_LEAD_PHASES)
    for at in set(phases):
        d = (int(phase) - at) % MOON_PHASES
        if d < past or d >= MOON_PHASES - lead:
            return False
    return True


def moon_change_close(changes: list, phase, cfg: dict) -> bool:
    """(0.105.115 item18) Is DF's moon phase within WERE_MOVE_PHASES before a
    change phase (or in the change's own window)? Then a cursed dwarf still
    outside their cell is moved in (the bridge's move_in). E, 25 Nov: Dodók
    and the child Uzol waited 14+ days for their cells and turned outside.
    No change seen: DF's own full moon (WERE_FULL_PHASE). Unread: False."""
    if not _num(phase):
        return False
    phases = [int(c["phase"]) for c in changes if isinstance(c, dict) and _num(c.get("phase"))] or [WERE_FULL_PHASE]
    for at in set(phases):
        d = (int(phase) - at) % MOON_PHASES
        if d >= MOON_PHASES - WERE_MOVE_PHASES or d <= _c(cfg, "moon_after_days"):
            return True
    return False


def moon_due(changes: list, now: int, cfg: dict) -> bool | None:
    """Is a werebeast's change near (from the changes seen, a moon apart)?
    None: no change seen yet, so nothing to go by."""
    ticks = [int(c["tick"]) for c in changes if isinstance(c, dict) and _num(c.get("tick"))]
    if not ticks or not isinstance(now, int):
        return None
    period = _c(cfg, "moon_days") * TICKS_PER_DAY
    since = (now - max(ticks)) % period
    return since >= period - _c(cfg, "moon_before_days") * TICKS_PER_DAY or since <= _c(cfg, "moon_after_days") * TICKS_PER_DAY


def _weak_free(s: dict):
    """(0.105.35) The best free squad with anyone armed (planner_military weak_squad)."""
    from planner_military import weak_squad
    return weak_squad([q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)
                       and not q.get("ai_orders")])


def _able_squads(s: dict, cfg: dict) -> list:
    from planner_military_weres import done_order
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)
            and can_fight(q, cfg) and (not q.get("ai_orders") or done_order(q))]


def _fire(s, cfg, t, proposals, notes):
    f = _d(t.get("fire"))
    spots = [x for x in _l(f.get("spots")) if isinstance(x, dict)]
    n = int(f.get("fires") or 0)
    if n > 0:
        near = [x for x in spots if _num(x.get("near")) and x["near"] <= _c(cfg, "fire_guard_near")]
        where = ", ".join(f"x{x.get('x')} y{x.get('y')} z{x.get('z')}" + (" (outside)" if x.get("outside") else "")
                          for x in spots[:3])
        notes.append(f"fire in {n} place(s): {where}")
        if near:
            proposals.append(Proposal("fire_guard", {"type": "fire_guard", "radius": _c(cfg, "fire_guard_radius"),
                                                     "max_jobs": _c(cfg, "fire_guard_jobs")},
                                      f"fire {near[0]['near']} tiles from the dwarves: paths round it restricted, "
                                      f"the jobs beside it ({f.get('jobs_near') or 0}) taken off", 0))
    elif int(f.get("guarded_tiles") or 0) > 0:
        proposals.append(Proposal("fire_guard", {"type": "fire_guard", "lift": True},
                                  f"the fire is out: the {f['guarded_tiles']} tiles round it back to normal traffic", 3))


def _prisoners(s, cfg, t, rules, proposals, notes):
    p = _d(t.get("prisoners"))
    n = int(p.get("caged") or 0)
    if n <= 0:
        return
    if not p.get("cage_rooms"):
        proposals.append(Proposal("prisoners", {"type": "prisoner_room"},
                                  f"{n} prisoner(s) in cages and no cage room inside the fort: an animal stockpile "
                                  "for the full cages, inside", 5))
    else:      # (0.119) 28 Dec: every caught enemy lay forbidden on his trap's tile till the next siege had some of them loose
        left = [r for r in _l(p.get("list")) if isinstance(r, dict) and r.get("forbid") and r.get("outside") and not r.get("in_job")]
        if left and not (reachable_threats(s, _traits(s), cfg) or s.get("civ_alert")):
            names = ", ".join(str(r.get("name") or r.get("id")) for r in left[:3])
            proposals.append(Proposal("prisoners", {"type": "prisoner_room", "let_in": True},
                                      f"{len(left)} full cage(s) lie forbidden outside ({names}): let go, so the haulers "
                                      "bring them to the cage room before the next siege", 4))
    choice = rules["prisoners"]
    if isinstance(_d(s.get("captives")).get("list"), list):
        return          # (item6) the captives rule says each one's outcome (planner_captives)
    if choice == "keep":
        notes.append(f"{n} prisoner(s) kept in their cages (Rules tab: prisoners)")
    else:
        what = "released outside" if choice == "release" else "put to death"
        notes.append(f"{n} prisoner(s) to be {what} (Rules tab), but DFHack offers no safe way to do it: "
                     "they stay caged in the cage room meanwhile")


def watch_spots(s: dict, memory) -> list:
    """(0.105.51) Where a squad waits for a thief in a crowd: the artifact the
    last thief named, then the main stair (planner_holdfast's guard spots):
    [(what, {x, y, z})]."""
    from planner_holdfast import _stair_spot, named_artifact
    out = []
    art = named_artifact(s, memory) if memory is not None else None
    if art:
        out.append((f"artifact {str(art.get('name'))[:40]} the thief named",
                    {"x": art["x"], "y": art["y"], "z": art["z"]}))
    st = _stair_spot(s, memory)
    if st:
        out.append(("main stair", st))
    return out


def thief_watchers(s: dict, memory) -> list:
    """(0.105.51) The squads the thieves rule posted to wait for a thief in a
    crowd: on the AI's orders, stationed on a watch spot, not the player's
    and not the intruder guard's (planner_holdfast keeps those)."""
    from planner_holdfast import _hf
    from planner_lurkers import spots as ways_out
    spots = [at for _, at in watch_spots(s, memory) + ways_out(s)]     # (0.111) and one at the way out
    guards = {str(k) for k in _d(_hf(memory).get("guards"))} if memory is not None else set()
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
            and q.get("stationed") and str(q.get("id")) not in guards and not q.get("kill_ids")
            and {c: _d(q.get("stationed")).get(c) for c in ("x", "y", "z")} in spots]


def _crowded_thieves(s, cfg, memory, crowded, on_it, proposals, notes) -> None:
    """(0.105.51) A thief among a crowd (crowded_thief): no squad sent into
    it. E (15 Nov): a thief come as a guest was attacked in the tavern three
    times and each fight drew in the bards, dancers and poets (~26 visitors).
    One squad waits at the artifact the thief named (else the main stair);
    the squads go once the thief leaves the crowd. A squad already after
    the thief is left on them."""
    names = ", ".join(f"{x.get('name')} ({x.get('kind')}, {x.get('crowd')} people round them"
                      + (f" in the {str(x.get('location')).lower().replace('inn_', '')}" if x.get("location") else "")
                      + ")" for x in crowded[:3])
    if on_it:
        notes.append(f"{names}: {on_it[0].get('name') or 'a squad'} is already after them")
        return
    watch = thief_watchers(s, memory)
    if watch:
        notes.append(f"{names}: no squad sent into the crowd; {watch[0].get('name') or 'a squad'} waits for them "
                     "and the squads go once they leave it")
        return
    spots = watch_spots(s, memory)
    from planner_holdfast import _players
    busy = {p.action.get("squad_id") for p in proposals if isinstance(p.action, dict)}
    free = [q for q in _able_squads(s, cfg) if q.get("id") not in busy and not _players(q)]
    if not spots or not free:
        notes.append(f"{names}: no squad sent into the crowd; the squads go once they leave it"
                     + ("" if free else " (no free squad to post meanwhile)"))
        return
    what, at = spots[0]
    q = free[0]
    proposals.append(Proposal("thief_watch", {"type": "squad_station", "squad_id": q["id"], **at, "what": what},
                              f"{names}: no squad sent into the crowd (a fight there draws in the guests); "
                              f"{q.get('name') or 'a squad'} waits on the {what} at x{at['x']} y{at['y']} "
                              f"z{at['z']} until they leave it", 0))


def _thieves(s, cfg, t, memory, proposals, notes):
    th = _d(t.get("thieves"))
    # (0.105.51) the pulse's others_on_map thieves merged in (thief_rows)
    rows = [x for x in thief_rows(s, t) if isinstance(x, dict) and x.get("id") is not None]
    inside = [x for x in rows if x.get("inside") or x.get("can_reach_dwarves") is True]
    import planner_lurkers as lurk                   # (0.111)
    mine = lurk.on(cfg, "thief")
    if mine:
        inside = [x for x in inside if not lurk.unseen(x)]       # DF has shown him to nobody: nothing is said of him either
        rows = [x for x in rows if not lurk.unseen(x)]
    crowded = [x for x in inside if crowded_thief(x, cfg)]
    if crowded:
        hit_c = {x["id"] for x in crowded}
        on_c = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
                and set(_l(q.get("kill_ids"))) & hit_c]
        _crowded_thieves(s, cfg, memory, crowded, on_c, proposals, notes)
        inside = [x for x in inside if x not in crowded]
    if inside and mine and lurk.answer(s, cfg, memory, inside, [q for q in thief_watchers(s, memory) if not lurk.at_way_out(s, q)]
                                       + _able_squads(s, cfg), proposals, notes):
        pass
    elif inside:
        # (0.105.51) a squad waiting for a thief in a crowd goes first, once one is out of it
        able = thief_watchers(s, memory) + _able_squads(s, cfg)
        names = ", ".join(f"{x.get('name')} ({x.get('kind')})" for x in inside[:3])
        hit = [x["id"] for x in inside if x.get("kill_ok") is not False]
        # (0.105.3) B (2 Nov): all four squads went at one thief, one after
        # another (each cycle the next free squad). One already after them: no other
        on_it = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
                 and set(_l(q.get("kill_ids"))) & set(hit)]
        if on_it:
            notes.append(f"{names} in the fort: {on_it[0].get('name') or 'a squad'} is after them")
        elif able and hit:
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": able[0]["id"], "kill": hit[:10]},
                                      f"{names} in the fort: send {able[0].get('name') or 'the squad'}", 0))
        elif hit and _weak_free(s) is not None:
            # (0.105.35) no squad with enough armed: the best free one with anyone armed
            q = _weak_free(s)
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": hit[:10]},
                                      f"{names} in the fort and no squad with {cfg.get('min_squad_to_fight', 3)}+ armed "
                                      f"free: send {q.get('name') or 'the squad'} "
                                      f"({_d(q.get('power')).get('armed')} armed)", 0))
        else:
            notes.append(f"{names} in the fort" + (" and no squad free to send: watched, and sent at once a squad "
                                                    "is free" if not able else
                                                    " (the game doesn't count them as a threat: watched)"))
    elif rows:
        notes.append(f"{len(rows)} thief/snatcher(s) about, not inside yet: " + ", ".join(str(x.get("name")) for x in rows[:3]))
    seen = int(th.get("seen_total") or 0) > 0 or bool(rows)
    if not (seen or th.get("evil_civ")):
        return
    # cage traps at every gated entrance (the culture's trap rule covers forts with a trap style)
    from culture import profile_from
    from planner_military import _near_spot
    if profile_from(_traits(s), memory.culture)["traps"] != "none":
        return
    reg = _d(_d(memory.atlas).get("registry"))
    traps = {k[6:]: v for k, v in reg.items() if k.startswith("traps:")}
    now = abs_tick(s)
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if not isinstance(e, dict) or not e.get("sealed") or not any(
                isinstance(b, dict) and b.get("kind") in ("door", "bridge", "hatch") for b in _l(e.get("equipment"))):
            continue
        if _near_spot(e, traps):
            continue
        # (0.105.47) thieves come over the surface: its gates, and the others
        # only where Fortification puts traps (planner_traplean)
        from planner_traplean import trap_gate_why
        if e.get("kind") == "cavern" and not trap_gate_why(e, _traits(s), memory, cfg):
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        when = memory.gate_failure_ticks.get("traps:" + spot)
        if isinstance(when, int) and 0 <= now - when < cfg.get("gate_retry_ticks", 14 * TICKS_PER_DAY):
            continue
        from planner_slider_ends import thief_cages       # (0.118, 7.2) Fortification -50: two, -100: one
        cages = thief_cages(_c(cfg, "thief_traps"), _traits(s), cfg)
        why = "thieves or snatchers have been seen" if seen else "the world has goblins (snatchers)"
        proposals.append(Proposal("traps", {"type": "place_traps", "entrance_id": e["id"], "kind": "cage",
                                            "count": cages},
                                  f"{why}: {cages} cage trap(s) behind the gate at x{e.get('x')} "
                                  f"y{e.get('y')}", 5))
        return


def _interrupters(s, cfg, t, memory, proposals, notes):
    """(item1, 14 Nov) B lost 66 citizens to thirst in 13 Nov's 17:05-17:45
    with 845 drinks in store: a visitor beaten in a fight with a squad (a
    human spearman told of an artifact) stayed by the stores, and DF made
    every dwarf who saw him drop the drink or meal on the way ("cancels
    Drink: Interrupted by a human spearman", ~4900 times in two months). He
    was no invader and not isDanger: the AI saw no threat. The bridge reads
    those cancellations (lua/ai-threats.lua interrupters_report) and names
    the unit; a squad is sent at it (kill_target_ok takes it). A merchant or
    diplomat is never attacked: said instead. With dwarves parched or
    starving, why their Drink and Eat jobs were cancelled is said too."""
    it = _d(t.get("interrupters"))
    if not it or it.get("error"):
        return
    so = _d(s.get("society"))
    parched, starving = int(so.get("parched") or 0), int(so.get("starving") or 0)
    rows = [x for x in _l(it.get("list")) if isinstance(x, dict) and x.get("id") is not None]
    loose = [x for x in rows if not x.get("caged")]
    for x in rows:
        if x.get("caged"):
            notes.append(f"{x.get('name')} keeps the dwarves from their drink and food ({x.get('cancels')} jobs "
                         "dropped) though caged or chained: move the cage out of their sight")
    talks = [x for x in loose if x.get("merchant") or x.get("diplomat")]
    for x in talks:
        notes.append(f"{x.get('name')} ({'a merchant' if x.get('merchant') else 'a diplomat'}) keeps the dwarves "
                     f"from their drink and food ({x.get('cancels')} jobs dropped, {x.get('dwarves')} dwarves): not "
                     "attacked (a merchant or diplomat); look at it in the game")
    hit = [x for x in loose if x not in talks and x.get("kill_ok") is not False]
    # (0.105.139, the verifier) a great beast whose breath, dust, webs or fire keep melee off is no
    # target here unless it is inside the fort (E 10:51: a squad sent at a dust beast by this rule)
    from planner_matchup import melee_bar
    from planner_inside_beast import beast_inside
    rows_by = {x.get("id"): x for x in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(x, dict)}
    barred = [x for x in hit if _d(rows_by.get(x["id"])).get("great_danger")
              and melee_bar(rows_by[x["id"]]) and not beast_inside(s, rows_by[x["id"]])]
    for x in barred:
        notes.append(f"{x.get('name')} keeps the dwarves from their drink and food, but {melee_bar(rows_by[x['id']])}: "
                     "no melee squad is sent at it here (the beast rules have it)")
    hit = [x for x in hit if x not in barred]
    if hit:
        names = ", ".join(f"{x.get('name')} ({x.get('drink') or 0} drinks, {x.get('eat') or 0} meals dropped "
                          f"by {x.get('dwarves') or 0} dwarves)" for x in hit[:3])
        ids = [x["id"] for x in hit][:10]
        squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)]
        on_it = [q for q in squads if q.get("ai_orders") and set(_l(q.get("kill_ids"))) & set(ids)]
        able = _able_squads(s, cfg)
        busy = [q for q in squads if can_fight(q, cfg) and q.get("ai_orders") and not q.get("guarding")
                and isinstance(q.get("kill_ids"), list)]
        why = "keeps the dwarves from their drink and food (DF drops the job when they see it)"
        if on_it:
            notes.append(f"{names} {why}: {on_it[0].get('name') or 'a squad'} is after them")
        elif able:
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": able[0]["id"], "kill": ids},
                                      f"{names} {why}: send {able[0].get('name') or 'the squad'}", 0, guard=True))
        elif busy:
            q = busy[0]
            kill = list(dict.fromkeys(ids + [k for k in q["kill_ids"] if isinstance(k, int)]))[:50]
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": kill},
                                      f"{names} {why} and no squad free: {q.get('name') or 'the squad'} takes "
                                      "them on too", 0, guard=True))
        elif _weak_free(s) is not None:
            q = _weak_free(s)
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ids},
                                      f"{names} {why} and no squad with {cfg.get('min_squad_to_fight', 3)}+ armed "
                                      f"free: send {q.get('name') or 'the squad'} "
                                      f"({_d(q.get('power')).get('armed')} armed)", 0, guard=True))
        else:
            ask_player(notes, f"{names} {why}, and the fort has no squad to send: draft one, or deal with it "
                              "in the game")
    if parched or starving:
        bits = []
        for job in ("drink", "eat"):
            rs = [r for r in _l(_d(it.get("reasons")).get(job)) if isinstance(r, dict) and r.get("why")]
            if rs:
                bits.append(f"{job.title()} jobs dropped: " + "; ".join(f"{r['why']} x{r.get('n')}" for r in rs[:3]))
        if bits:
            notes.append(f"{parched} parched, {starving} starving; in the last {it.get('window_days') or 2} days "
                         + " | ".join(bits))


UNDEAD_FAR = 40         # tiles: the walking dead this far off don't hold up the rotting of the bodies


def _undead(s, cfg, t, proposals, notes):
    from planner_lurkers import undead
    u = undead(_d(t.get("undead")), cfg)
    if int(u.get("undead") or 0):
        notes.append(f"{u['undead']} of the walking dead on the map")
    if u.get("reanimating"):
        n = int(u.get("surface_corpses") or 0)
        if n:
            notes.append(f"the land here raises its dead: {n} body/bodies lie outside")
        # (0.110, 2.5) in such a land some of the dead always walk the surface, so "none on the map" never came and
        # the bodies went on rising: only those near the dwarves, or whose distance isn't read, hold it up
        dead = int(u.get("undead") or 0)
        if dead and cfg.get("rare_dangers_on", True) is not False:
            rows = [x for x in _l(u.get("list")) if isinstance(x, dict)]
            if len(rows) >= min(dead, 10):
                dead = sum(1 for x in rows if x.get("can_reach_dwarves") is not False
                           and not (_num(x.get("distance")) and x["distance"] > UNDEAD_FAR))
        if n >= _c(cfg, "reanimate_corpses") and not reachable_threats(s, _traits(s), cfg) and not dead:
            proposals.append(Proposal("reanimation", {"type": "prune_remains"},
                                      f"{n} bodies lie outside in a land that raises its dead: rot them away "
                                      "before they walk (entombed dead are kept)", 4))


def _were_outsiders(s, cfg, w, proposals, notes):
    """(0.105.91) An outsider (a visitor, a representative, a petitioner) who
    carries the werebeast curse, in their own form now. Live 23 Nov, C: the
    weregecko representative Thob walked the fort as a dwarf, turned at the
    full moon and killed 6 (a baby, children, patients) in 17 s; the seven
    squads sent once he changed came too late. A visitor can't be shut in a
    moon cell (no bedroom of theirs, the game walks them off), so the squads
    kill them while they are a dwarf, whatever the moon and the Rules tab say:
    a werebeast loose among the dwarves is an enemy at the next full moon.
    One squad at a time; one already after them is left on them."""
    rows = [x for x in _l(w.get("outsiders")) if isinstance(x, dict) and x.get("id") is not None
            and not x.get("caged")]
    # (0.109.1) our own civ's merchant bitten in the fort (C, 11 Sandstone 253: Mosus,
    # come with the autumn caravan; 13 kill orders asked and refused till it left): no
    # kill order, the bridge gives none; it leaves with the caravan, watched till then
    ours = [x for x in rows if x.get("trader") is True]
    if ours:
        notes.append(f"{', '.join(str(x.get('name')) for x in ours[:3])}: of our own civ's caravan, with the werebeast "
                     "curse, in their own form now: not killed, they leave with the caravan; changed, the squads take them")
    rows = [x for x in rows if x not in ours]
    if not rows:
        return
    names = ", ".join(str(x.get("name")) for x in rows[:3])
    ids = [x["id"] for x in rows]
    on_it = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
             and set(_l(q.get("kill_ids"))) & set(ids)]
    if on_it:
        notes.append(f"{names} (a werebeast visitor, in their own form): {on_it[0].get('name') or 'a squad'} is after them")
        return
    busy = {p.action.get("squad_id") for p in proposals if isinstance(p.action, dict)}
    able = [q for q in _able_squads(s, cfg) if q.get("id") not in busy]
    q = able[0] if able else _weak_free(s)
    if q is None:
        notes.append(f"{names}: a werebeast visitor in the fort (the curse found on them) and no squad free: "
                     "sent at once a squad is free")
        return
    # (0.105.119 item31) a wild werebeast come to the fort ("has come!", hostile), changed
    # back after its moon: F, 25 Nov, the wereskink Atthem killed at 15:09, walked off
    # in human form and came back at the next moon (15:59) to kill again
    wild = [x for x in rows if x.get("hostile") and not x.get("visitor")]
    what = "a wild werebeast (hostile, it came to kill)" if wild else "a werebeast visitor"
    proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ids[:10]},
                              f"{names}: {what} (the curse found on them), in their own form now: "
                              f"send {q.get('name') or 'the squad'} before the full moon changes them", 0))


def were_cells_rule(s, cfg, w, rows, rules, proposals, notes, memory=None):
    """(0.105.115 item24) Cells a changed werebeast can't break. A werebeast in
    its beast form is a building destroyer (level 2): it breaks the door of a
    jail or bedroom cell. Walls and a raised drawbridge hold, so the cells of
    the were_cells level (2x2, off a corridor) each have a 1-tile drawbridge
    for their only way in, its lever in front. A werebeast citizen known and
    too few such cells (none, or fewer than the cursed, up to were_cells_max):
    the level, urgent (as jail_urgent), unless one is being built. Its levers,
    once built, are linked to their bridges (the were_cells action). moon_cell
    takes these cells first and raises the bridge once the cursed is inside.
    (R37 item1) F, 5 Dec: six citizens cursed over four moons, the level only
    begun after the first curse and dug 47+ days later, all six dead by then.
    Now (_were_cells_early) every settled fort gets a 2-cell level before
    anyone is cursed, an ordinary level; and "enough" counts the cells built
    (bridge and lever) and those of a level still being dug or furnished
    (coming), not the layout's cells on paper (n): a level finished with its
    bridges unbuilt no longer stands for cells.
    (0.110) Retired while the rock vaults work (planner_one_were)."""
    from planner_one_were import one_system
    if one_system(s, cfg, memory):
        return
    from util import int_or_zero as _int
    wc = _d(w.get("were_cells"))
    n = _int(wc.get("n")) if _num(wc.get("n")) else 0
    # (R37 item1) built + coming; an older report without coming: n, as before
    have = _int(wc.get("built")) + _int(wc.get("coming")) if _num(wc.get("coming")) else n
    ready = _int(wc.get("ready")) if _num(wc.get("ready")) else n
    if _num(wc.get("unlinked")) and wc["unlinked"] > 0:
        proposals.append(Proposal("were_cells", {"type": "were_cells"},
                                  f"{wc['unlinked']} werebeast cell lever(s) built and not linked to their "
                                  "drawbridges: a mechanic links each (2 mechanisms)", 2))
    if not rules["moon_cells"]:
        return
    building = [p for p in _l(_d(s.get("projects")).get("open"))
                if isinstance(p, dict) and p.get("kind") == "were_cells"]
    if not rows:
        if not building:
            _were_cells_early(s, cfg, wc, n, proposals)
        return
    if building:
        if ready == 0:
            notes.append(f"{len(rows)} werebeast citizen(s): their cells behind drawbridges are being built; "
                         "until then a jail or a free bedroom (a changed werebeast can break its door)")
        return
    from planner_moon import vault_places, watch_alive, weres_on
    if weres_on(cfg) and watch_alive(s) and vault_places(s, rows) >= len(rows):
        notes.append(f"{len(rows)} werebeast citizen(s): walled cells ready or being dug for them "
                     f"({_int(_d(s.get('werewatch')).get('ready'))} ready), no drawbridge level needed")
        return
    want = min(8, max(2, len(rows) + 1) if have == 0 else len(rows) - have, int(cfg["were_cells_max"]) - n)
    if want <= 0 or (have > 0 and len(rows) <= have):
        return
    names = ", ".join(str(x.get("name")) for x in rows[:3])
    unbuilt = (f" (the {n} dug have no drawbridge and lever built)" if n > 0 else "")
    proposals.append(Proposal("were_cells", {"type": "start_project", "kind": "were_cells", "cells": want,
                                             "urgent": True},
                              (f"{names}: werebeast citizen(s) and no cell a changed one can't break (it breaks "
                               f"doors){unbuilt}: dig {want} cells, each behind a drawbridge on a lever, now")
                              if have == 0 else
                              (f"{len(rows)} werebeast citizens and {have} cells behind drawbridges: dig {want} more"),
                              2))


def _were_cells_early(s, cfg, wc, n, proposals) -> None:
    """(R37 item1) Before anyone is cursed: a were_cells level of
    were_cells_early cells, an ordinary level (not urgent), once the fort is
    settled (as a cavern well: not a young fort, were_cells_min_pop dwarves)
    and an ordinary building slot is free. Only when the threats report
    read the AI's levels (were_cells present) and found none on paper: a
    level dug whose bridges were never built waits for a curse (then the
    urgent level)."""
    from util import int_or_zero as _int
    from planner_core import young_fort
    if "n" not in wc or n > 0:
        return
    pop = _int(_d(s.get("dwarves")).get("total"))
    if pop < int(_c(cfg, "were_cells_min_pop")) or young_fort(s, {**PLANNER_CONFIG, **cfg}):
        return
    pr = _d(s.get("projects"))
    from planner_moon import watch_of, weres_on
    k = int(_c(cfg, "were_cells_early"))
    if weres_on(cfg):
        # (0.106 weres) the walled cells (features/f_weres) are the early ones: no
        # building slot, 2 tiles each. Without the watcher in the game this level is,
        # on a slot of its own (urgent) and dug first: F waited 173 days for its first cell
        # (none either where no rock is found for a walled cell, or the watcher's beats fail)
        ww = watch_of(s)
        if not ww or ww.get("no_site") is True or ww.get("fails"):
            proposals.append(Proposal("were_cells", {"type": "start_project", "kind": "were_cells", "cells": k,
                                                     "urgent": True},
                                      f"no werebeast cells yet and {pop} dwarves: dig {k} cells, each behind a "
                                      "drawbridge on a lever, first of all, before anyone is cursed", 3))
        return
    if len(_l(pr.get("open"))) >= (_int(pr.get("max_open")) or 2):
        return
    proposals.append(Proposal("were_cells", {"type": "start_project", "kind": "were_cells", "cells": k},
                              f"no werebeast cells yet and {pop} dwarves: dig {k} cells, each behind a "
                              "drawbridge on a lever, before anyone is cursed (a changed werebeast breaks "
                              "doors; a raised drawbridge holds it)", 6))


def _were_reserve(rows, proposals, vault_free: int = 0) -> bool:
    """(0.105.119 item31) A cell for each cursed citizen as soon as the curse
    is known, not at the moon. A, 25 Nov: bitten at 16:27:43 by a wild
    werepanther, changed at 16:33 (the next full moon, ~5 real minutes on)
    while 39 moon_cell calls found no cell; 25 dead. The reserve call picks a
    room (a were cell, a jail, a bedroom, an office, a tomb, else digs a side
    cell) and holds it for them; nobody is moved or locked until the moon."""
    need = [x for x in rows if not x.get("changed") and not x.get("cell")]
    if not need or vault_free >= len(need):
        return False                    # (0.106 weres) a walled cell is ready for each: no room taken for them
    ids = [x["id"] for x in rows if not x.get("changed") or x.get("cell")]
    proposals.append(Proposal("moon_cell", {"type": "moon_cell", "ids": ids, "reserve": True},
                              f"{', '.join(str(x.get('name')) for x in need[:3])}: werebeast-cursed and no cell yet: "
                              "one made ready now, before the full moon (a cell behind a drawbridge, else a room "
                              "with a door as a fallback the beast breaks out of, else one dug)", 2))
    return False        # the release of the others' cells may still be due


def _bridge_free(w) -> int:
    """(R37) The ready cells behind a drawbridge nobody holds (ai-werecells' report)."""
    f = _d(w.get("were_cells")).get("free")
    return int(f) if _num(f) else 0


def _were_to_bridge(w, rows, proposals) -> None:
    """(R37) A cursed dwarf given a door room (a fallback: a changed werebeast
    breaks any door, BUILDINGDESTROYER:2) while a drawbridge cell is free now:
    the reserve call, which moves their cell to it before the moon. F, 5 Dec:
    the jail each moon, 1-3 killed at each change."""
    if any(not x.get("changed") and not x.get("cell") for x in rows):
        return                  # _were_reserve's call moves them too
    fb = [x for x in rows if not x.get("changed") and x.get("cell_kind") == "door_fallback"]
    if not fb or _bridge_free(w) <= 0:
        return
    ids = [x["id"] for x in rows if not x.get("changed") or x.get("cell")]
    proposals.append(Proposal("moon_cell", {"type": "moon_cell", "ids": ids, "reserve": True},
                              f"{', '.join(str(x.get('name')) for x in fb[:3])}: in a room with a door (the beast "
                              "breaks doors) and a cell behind a drawbridge is free: moved to it before the full moon",
                              2))


def _walled_for_all(s, cfg, rows) -> bool:
    """(0.106.3) The watcher in the game has a walled cell ready for each cursed dwarf."""
    from planner_moon import watch_alive, watch_of, weres_on
    if not (rows and weres_on(cfg) and watch_alive(s)):
        return False
    v = watch_of(s)
    ids = {x.get("id") for x in rows}
    held = sum(1 for x in _l(v.get("inside")) if _d(x).get("id") in ids and x.get("shut") is True)
    return held + (int(v["free"]) if _num(v.get("free")) else 0) >= len(rows)


def _were_cell_notes(cfg, rows, notes, walled: bool = False) -> None:
    """(0.105.119 item31/34) A cursed citizen known a moon or more without a
    cell they can be locked in (a note, not a Needs you: the AI takes any room
    with a door or digs one itself), and one locked in yet found outside.
    (0.106.3) walled: a walled cell stands ready for each: "no cell that locks" is not so
    (B, 23 Dec: said with four ready)."""
    moon = _c(cfg, "moon_days")
    long = [x for x in rows if not x.get("changed") and _num(x.get("days_cursed")) and x["days_cursed"] >= moon
            and (not x.get("cell") or x.get("cell_kind") == "were_open")]
    if long and not walled:
        notes.append(f"{', '.join(str(x.get('name')) for x in long[:3])}: werebeast-cursed {long[0]['days_cursed']}+ "
                     "days and no cell that locks: the AI takes any room with a door, or digs a side cell, now")
    # (R37) in a door room (the beast breaks doors), or its door broken: said plainly
    fb = [x for x in rows if x.get("cell_kind") == "door_fallback"]
    if fb:
        notes.append(f"{', '.join(str(x.get('name')) for x in fb[:3])}: in a room with a door, a fallback a changed "
                     "werebeast breaks out of: moved to a cell behind a drawbridge once one is free")
    broken = [x for x in rows if x.get("door_broken")]
    if broken:
        notes.append(f"{', '.join(str(x.get('name')) for x in broken[:3])}: their cell's door is broken (none left "
                     "to lock): held by its burrow alone, not locked")
    out = [x for x in rows if x.get("outside")]
    if out:
        notes.append(f"{', '.join(str(x.get('name')) for x in out[:3])}: locked in a werebeast cell and found "
                     "outside it: moved in again now")


def _moon_release_waits(s, memory, act: dict, notes: list) -> bool:
    """(fix148 X1) True while the last release of this kind was answered ok but
    let nobody out (a drawbridge that stays up, cells kept): a note and a Needs
    you line with the bridge's words instead of the same call every cycle (D,
    30 Nov: 395 min). Only the repeat stops: nobody is let out sooner."""
    from planner_repeat_holds import moon_release_held
    rec = moon_release_held(memory, act, abs_tick(s))
    if not rec:
        return False
    left = max(1, -(-(rec["until"] - abs_tick(s)) // TICKS_PER_DAY))
    what = ("the cells of dead werebeasts" if act.get("dead_only") else "the werebeasts")
    notes.append(f"letting {what} out of their cells did nothing {rec.get('n')} time(s) in a row "
                 f"({rec.get('why')}): tried again in {left} day(s)")
    ask_player(notes, f"a werebeast cell could not be opened: {rec.get('why')}. Look at the cell's drawbridge "
                      "and lever (someone on the bridge tile, the lever unlinked)")
    return True


def _were(s, cfg, t, rules, proposals, notes, memory=None):
    w = _d(t.get("were"))
    rows = [x for x in _l(w.get("list")) if isinstance(x, dict) and x.get("id") is not None]
    cells = [x for x in _l(w.get("cells")) if isinstance(x, dict)]
    _were_outsiders(s, cfg, w, proposals, notes)
    were_cells_rule(s, cfg, w, rows, rules, proposals, notes, memory)    # (0.105.115 item24)
    from planner_one_were import let_rooms_go, one_system
    one = one_system(s, cfg, memory)                   # (0.110) the vaults alone: no room made ready, no squad at one
    from planner_moon_guard import moon_guard_rule     # (R37 item4) a squad at a door-room cell over the change
    if not one:
        moon_guard_rule(s, cfg, w, bool(rules["moon_cells"]), memory, proposals, notes)
    if not rows and not cells and not (_num(w.get("dead_cells")) and w["dead_cells"] > 0):
        return
    # (0.105.115 item18) another rule tried to unlock a locked cell's door (refused)
    guard = _d(w.get("door_guard"))
    refused = _d(guard.get("refused"))
    if refused:
        notes.append("a locked werebeast cell's door: unlock refused for "
                     + ", ".join(f"{k} x{v}" for k, v in sorted(refused.items())[:5]))
    # (0.105.103) someone else in a locked cell (E, 24 Nov 08:31: four killed in Urvad's)
    living = {x.get("id") for x in rows}
    for c in cells:
        if c.get("unlocked") and c.get("unit_id") in living and not c.get("dead"):
            notes.append(f"the cell of werebeast {c.get('unit_id')} is on record as locked but its door is open "
                         "in the game: locked again when they are alone inside")
        if c.get("locked") and _l(c.get("others")) and c.get("unit_id") in living:
            notes.append(f"{', '.join(str(n) for n in _l(c.get('others'))[:3])} inside the locked cell of "
                         f"werebeast {c.get('unit_id')}: how they got in is not known yet")
    # (0.105.96) the cursed go in WERE_LEAD_PHASES before the change (moon_before_days
    # at the least). Live 23 Nov, B: ~1300 ticks a cycle, so 3 phases were 2-3
    # cycles; Mafol was sent 1500 ticks before his change and never reached the cell
    wcfg = dict(cfg, moon_before_days=max(_c(cfg, "moon_before_days"), WERE_LEAD_PHASES))
    due = moon_phase_due(_l(w.get("changes")), w.get("moon_phase"), wcfg)    # (0.105.76) by DF's phase
    phase_due = due
    # (0.106 weres) by the formula: in the cells from phase 26 to 1, no change needed to learn it from
    from planner_moon import moon_state, watch_alive, watch_of, weres_on
    ms = moon_state(s, w) if weres_on(cfg) else None
    if ms is not None and ms["phase"] is not None:
        due = phase_due = ms["due"]
    if due is None:
        due = moon_due(_l(w.get("changes")), abs_tick(s), wcfg)
    # (0.105.76, verifier) a curse found by its syndrome before any change was
    # seen: DF's own full moon (phase 27), so the first moon locks them too
    if due is None and any(x.get("by_syndrome") for x in rows):
        due = moon_phase_due([{"phase": WERE_FULL_PHASE}], w.get("moon_phase"), wcfg)
    if rows and due is None:
        notes.append(f"{len(rows)} werebeast citizen(s): no change seen yet, so the full moon isn't known "
                     f"(moon phase {w.get('moon_phase')}); the first change teaches it")
    # (0.105.114) the cells of the living only: a dead werebeast's (the bridge
    # frees it) is no werebeast to let out (E, 25 Nov: "let 33 out", 3 alive)
    live_cells = [c for c in cells if c.get("unit_id") in living and not c.get("dead") and not c.get("reserved")]
    _were_cell_notes(cfg, rows, notes, _walled_for_all(s, cfg, rows))                         # (0.105.119 item31/34)
    if not rules["moon_cells"]:
        if cells and ms is not None and not ms["past"]:
            # (0.106 weres) switched off with the moon up or unread: nobody let out into it
            notes.append(f"moon cells are off on the Rules tab: the cells are opened once the full moon is past (phase {ms['phase']})")
        elif cells:
            # (r33a) all: the reserved cells too (a release keeps a living cursed one's reserved cell)
            act = {"type": "moon_cell", "ids": [], "release": True, "all": True}
            if not _moon_release_waits(s, memory, act, notes):         # (fix148 X1)
                proposals.append(Proposal("moon_cell", act,
                                          "moon cells are off on the Rules tab: let every werebeast out", 1))
        return
    # (F2a) locked in / let out on the planner's one Switch (planner_switch):
    # the moon near locks at once (the emergency: never delayed); the
    # release comes at most once a hold (real seconds and cycles) after the
    # lock, so a moon phase read flapping at its edge doesn't let them out
    # and lock them again cycle after cycle
    beast = [x for x in rows if x.get("changed")]
    fighting = [x for x in rows if x.get("fighting")]
    past = (not due and phase_due is False
            and (ms["past"] if ms is not None and ms["phase"] is not None else
                 moon_clearly_past(_l(w.get("changes")), w.get("moon_phase"), wcfg))
            and not beast and not fighting)
    # (0.106 weres) the watcher in the game puts them in and out itself, every 100
    # ticks; here only the rooms made ready before the moon and the dead's cells
    if ms is not None and watch_alive(s):
        ww = watch_of(s)
        for x in _l(ww.get("waiting"))[:3]:
            notes.append(f"{_d(x).get('name')}: cursed and not in a cell yet ({_d(x).get('why')}): tried again at every beat")
        pens = [x for x in _l(ww.get("inside")) if isinstance(x, dict) and x.get("pen")]
        if pens:
            notes.append(f"{len(pens)} insane walled in while a werebeast is loose: out when it is gone")
        # (0.118: nor the vampire or the berserk one in there for good; 26 Dec: "1 cursed walled in ... out in phase 2" of a vampire)
        inside = [x for x in _l(ww.get("inside")) if isinstance(x, dict) and not x.get("pen") and not x.get("mad")]
        if inside:
            notes.append(f"{len(inside)} cursed walled in over the full moon (phase {ms['phase']}): out in phase 2, "
                         "or on the sixth day at the latest")
        if not due:
            free = ww.get("free")
            if one:
                from planner_moon import vault_places
                let_rooms_go(s, w, due, vault_places(s, rows, coming_too=False), rows, proposals)
            else:
                _were_to_bridge(w, rows, proposals)
            if (one or not _were_reserve(rows, proposals, int(free) if _num(free) else 0)) and not live_cells \
                    and _num(w.get("dead_cells")) and w["dead_cells"] > 0:
                act = {"type": "moon_cell", "ids": [], "release": True, "dead_only": True}
                if not _moon_release_waits(s, memory, act, notes):
                    proposals.append(Proposal("moon_cell", act,
                                              "the cells of dead werebeasts: unlock their doors and drop them", 3))
        return
    from planner_switch import Switch
    # (0.106 weres) the phase by formula doesn't flap: a danger over is a fact, no hold on the
    # let-out (120 s were ~10 phases: those bitten at a full moon sat till phase 12-14)
    # Only the formula's own phase: DF's number standing in for it (the two far apart) may flap, and is held
    sure = ms is not None and ms["phase"] is not None and ms["by_formula"]
    sw = Switch(memory, "moon_cell", cfg=cfg, hold_s=0 if sure else None, hold_cycles=0 if sure else None)
    sw.decide(False if past else None, s, observed=bool(live_cells), emergency=True if due else None)
    if not due and not (past and live_cells):
        _were_to_bridge(w, rows, proposals)                    # (R37) out of a door room before the moon
    if due:
        want = [x["id"] for x in rows if not x.get("changed")]
        # (R37) one locked in a door room with a drawbridge cell free: not done (moved to it)
        locked = all(x.get("cell") and x.get("locked")
                     and not (x.get("cell_kind") == "door_fallback" and _bridge_free(w) > 0)
                     for x in rows if not x.get("changed"))
        if want and not locked:
            # (0.105.0 review) the changed ones' ids sent too, so their cells are kept
            ids = want + [x["id"] for x in rows if x.get("changed") and x.get("cell")]
            act = {"type": "moon_cell", "ids": ids}
            # (0.105.115 item18) the change close: anyone not inside yet is moved in now.
            # (0.105.119 item34) and well before it: moved in at the first call of the
            # lead (F, 25 Nov: Besmar moved in the last minutes, was out at the change)
            close = (ms["close"] if ms is not None and ms["phase"] is not None else
                     moon_change_close(_l(w.get("changes")), w.get("moon_phase"), wcfg))
            act["move_in"] = True
            sw.expect("moon_cell", {"type": "moon_cell", "move_in": True})    # record() books the lock
            proposals.append(Proposal("moon_cell", act,
                                      f"the full moon is near: {', '.join(str(x.get('name')) for x in rows[:3])} "
                                      + ("into a cell (behind a drawbridge, raised once inside, else a jail, a bedroom "
                                         "or another room with a door, locked" if _num(_d(w.get("were_cells")).get("free"))
                                         and w["were_cells"]["free"] > 0 else
                                         "into a cell (a jail, a bedroom, an office or a tomb, else one dug, locked")
                                      + " once inside"
                                      + ("; the change is close: moved in now if still outside)" if close else
                                         "; moved in now, well before the change)"), 1))
    elif _were_reserve(rows, proposals):                        # (0.105.119 item31) the cell made before the moon
        pass
    elif live_cells or _num(w.get("dead_cells")) and w["dead_cells"] > 0:
        # (0.105.103) let out only when DF's moon phase was read and says the
        # moon is past: an unread phase or the tick count's guess (it slips
        # ~2.5 days a moon) keeps them in. (0.105.114) and only when it is
        # clearly past (WERE_PAST_PHASES), no werebeast is in its beast form
        # and no cursed one is fighting
        if past and sw.state is not False and live_cells:
            notes.append(f"{len(live_cells)} werebeast(s) in their cells: the full moon is past, let out once "
                         f"the hold since they were locked in is over ({sw.held_words()})")
        elif past:
            n = len(live_cells)
            # (r33a) only the dead's cells left: a release of those only (dead_only). B, 26 Nov
            # 14:23+: this release freed Asob's cell, reserved by the call before, and the two
            # flipped it every 20-40 s; Asob never had a cell
            act = {"type": "moon_cell", "ids": [], "release": True}
            if not n:
                act["dead_only"] = True
            if _moon_release_waits(s, memory, act, notes):          # (fix148 X1) the last one let nobody out
                return
            if n:
                sw.expect("moon_cell", {"type": "moon_cell", "release": True})   # record() books the release
            proposals.append(Proposal("moon_cell", act,
                                      (f"the full moon is past (phase {w.get('moon_phase')}): let {n} werebeast(s) "
                                       "out of their cells") if n else
                                      "the cells of dead werebeasts: unlock their doors and drop them", 3))
        elif live_cells:
            why = (f": {beast[0].get('name')} is in their beast form" if beast else
                   f": {fighting[0].get('name')} is in a fight" if fighting else
                   f" until DF's moon phase shows the full moon past (phase {w.get('moon_phase')}; "
                   f"{WERE_PAST_PHASES}+ phases past it)")
            notes.append(f"{len(live_cells)} werebeast(s) in their cells: kept in{why}")


ALL_CAVERNS = "all caverns"        # (0.105.26) the seal's record: every cavern opening on record
GREAT_KINDS = ("forgotten beast", "titan", "megabeast", "demon")


def alarm_held(s: dict, memory, cfg: dict) -> str:
    """(0.105.36) Why the plan keeps the alarm up this cycle ("" if nothing
    does): a threat that can reach the dwarves (not one the player cleared),
    a berserk dwarf, fire, flooding or the like (hazard_alert), this round's
    undead, cloud or surface beast (threat_alert, within its cap), citizens
    in the caverns with a great beast loose (within its cap). The
    strategist's alarm-off came after plan() and got past all of them
    (select() holds it with this)."""
    from planner_military import hazard_alert
    now = abs_tick(s)
    if "others_on_map" not in _d(s.get("_errors")):
        ids = [i for i in reachable_threats(s, _traits(s), cfg)
               if memory is None or i not in (getattr(memory, "alert_suppressed", None) or [])]
        if ids:
            return f"{len(ids)} threat(s) can reach the dwarves"
    why = hazard_alert(s, cfg)
    if why:
        return why
    why = threat_alert(s, cfg)
    if why:
        since = _d(getattr(memory, "threat_alarm", None)).get("since")
        if not (isinstance(since, int) and not isinstance(since, bool)
                and (now - since) // TICKS_PER_DAY >= _c(cfg, "threat_alarm_max_days")):
            return why
    from planner_weather import weather_held        # (0.105.40b) evil weather's spell
    why = weather_held(s, memory, cfg)
    if why:
        return why
    t = _d(s.get("threats"))
    caverns = [c for c in _l(_d(s.get("deep")).get("caverns")) if isinstance(c, dict)]
    down = cavern_down(t, caverns)
    great = cavern_great(s)
    if down and great and cavern_at_risk(down, great, caverns):       # (item4) only those it could come at
        since = _d(getattr(memory, "cavern_alarm", None)).get("since")
        if not (isinstance(since, int) and not isinstance(since, bool)
                and (now - since) // TICKS_PER_DAY >= _c(cfg, "cavern_alarm_max_days")) \
                and not cavern_realarm_wait(memory, now, cfg):
            return f"{len(down)} citizen(s) are in the caverns with a great beast loose"
    if great:
        # (r140 verifier) a building destroyer near a way down holds the alarm
        # (_destroyer_alarm) within its cap: the strategist's alarm-off isn't
        # let past it (it flapped)
        import planner_cavern_seal as pcs
        wrecker = pcs.beast_destroyer(s, great, caverns, cfg)
        if wrecker and not destroyer_alarm_over(memory, now, cfg):
            return f"{wrecker} breaks buildings and is near a way up from the caverns"
    return ""


def destroyer_alarm_over(memory, now, cfg) -> bool:
    """(r140 verifier) The alarm held for a building destroyer near a way down
    (memory.cavern_alarm["wrecker"]: since when) has had its
    `seal_destroyer_alarm_days`: the usual let-down rules apply again."""
    w = _d(getattr(memory, "cavern_alarm", None)).get("wrecker")
    if not isinstance(w, int) or isinstance(w, bool) or not isinstance(now, int) or w > now:
        return False
    return (now - w) // TICKS_PER_DAY >= _c(cfg, "seal_destroyer_alarm_days")


def cavern_down(t: dict, caverns: list) -> list:
    """(0.105.51) The citizens the bridge says are down in the caverns, less
    any whose level is in no cavern layer while the layers' levels are known.
    R3 (15 Nov, A B C E F): fisherdwarves and others at the surface river
    (elevation 32, z 161; Cavern1 is z 123-146) were read as in the caverns
    (the river's tiles are a map feature's too), and the alarm went up and
    down again for each (the bridge now asks for a cavern layer's tile)."""
    down = [x for x in _l(_d(t.get("cavern_citizens")).get("list")) if isinstance(x, dict)]
    rng = [(min(c["z_top"], c["z_bottom"]), max(c["z_top"], c["z_bottom"])) for c in caverns
           if isinstance(c, dict) and _num(c.get("z_top")) and _num(c.get("z_bottom"))]
    if not rng:
        return down
    return [x for x in down if not _num(x.get("z")) or any(lo <= x["z"] <= hi for lo, hi in rng)]


def cavern_realarm_wait(memory, now, cfg) -> bool:
    """(0.105.51) The alarm was let down for citizens in the caverns (held its
    `cavern_alarm_max_days`) less than `cavern_realarm_days` ago: no new
    alarm for the next one to go down (R3: up for 3 days, down, up again for
    the next fisherdwarf, A 6 B 4 C 5 E 2 times); the ways down are locked."""
    lifted = _d(getattr(memory, "cavern_alarm", None)).get("lifted")
    if not isinstance(lifted, int) or isinstance(lifted, bool) or not isinstance(now, int):
        return False
    return 0 <= now - lifted < _c(cfg, "cavern_realarm_days") * TICKS_PER_DAY


def cavern_great(s: dict) -> list:
    """(0.105.26) The forgotten beasts and other great dangers loose in the
    caverns (in a cavern layer; a forgotten beast anywhere: it comes from
    there and tunnels)."""
    out = []
    held = set(_l(_d(s.get("lures")).get("held_beasts")))      # (0.105.45) shut in a lure pocket: cut off
    for x in _l(_d(s.get("deep")).get("dangers")):
        if not isinstance(x, dict) or x.get("caged") or x.get("kind") not in GREAT_KINDS:
            continue
        if x.get("id") in held:
            continue
        if str(x.get("layer") or "").startswith("Cavern") or x.get("kind") == "forgotten beast":
            out.append(x)
    return out


def cavern_at_risk(down: list, great: list, caverns: list) -> list:
    """(item4) The citizens down in the caverns a loose great beast could
    come at. Left out only one known to be in another cavern layer (by the
    layers' levels) than every such beast, none of which can walk to the
    dwarves; anyone whose place can't be told (no layer, no levels, a level
    in no known layer) counts."""
    rng = {}
    for c in caverns:
        if isinstance(c, dict) and _num(c.get("z_top")) and _num(c.get("z_bottom")):
            rng[c.get("name")] = (min(c["z_top"], c["z_bottom"]), max(c["z_top"], c["z_bottom"]))
    out = []
    for x in down:
        z = _d(x).get("z")
        here = next((n for n, r in rng.items() if _num(z) and r[0] <= z <= r[1]), None)
        for b in great:
            b = _d(b)
            if b.get("can_reach_dwarves") is True or here is None or b.get("layer") not in rng or b.get("layer") == here:
                out.append(x)
                break
    return out


def deep_read(s: dict) -> bool:
    """(0.105.33) The deep section read this cycle: present, and not the
    {error=...} a failed get_deep sends. Without it no beast is seen, which
    is not the same as none being there."""
    d = s.get("deep")
    return isinstance(d, dict) and "error" not in d and "deep" not in _d(s.get("_errors"))


def _cavern_doors(s, memory, proposals, notes, cfg=None) -> None:
    """(0.105.26) Every opening onto a cavern gets a lockable door or hatch
    straight away (the gates scan finds them), not only once a beast is seen:
    put on before the gate rule's turn comes, each once."""
    if not player_rules(s)["build_gate_doors"]:
        return
    from planner_cavern_junctions import junction_gates   # (0.105.138 G3) the deep report's junctions, stairs first
    if junction_gates(s, proposals, notes):
        return
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    asked = set(getattr(memory, "gate_doors_requested", None) or [])
    fails = getattr(memory, "gate_failures", None) or {}
    fail_ticks = getattr(memory, "gate_failure_ticks", None) or {}
    retry = _d(cfg).get("gate_retry_ticks", PLANNER_CONFIG["gate_retry_ticks"])
    now = abs_tick(s)
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if not isinstance(e, dict) or e.get("kind") != "cavern" or e.get("sealed") or e.get("closing"):
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        if not e.get("door_spots") or spot in asked or e.get("id") is None:
            continue
        if spot in fails:
            # (0.105.33) a refusal is tried again after `gate_retry_ticks`, as
            # the gate rule does (an undated one: from before, tried again)
            when = fail_ticks.get(spot)
            if isinstance(when, int) and isinstance(now, int) and 0 <= now - when < retry:
                continue
        proposals.append(Proposal("cavern_openings", {"type": "build_gate_doors", "entrance_id": e["id"]},
                                  f"the fort is open to a cavern at x{e.get('x')} y{e.get('y')} elevation "
                                  f"{(e.get('z') or 0) + off}: {e['door_spots']} door(s) or hatch(es) on it now, "
                                  "to be locked whenever a forgotten beast is about", 2))
        return


def _wrecker_clear(memory) -> None:
    """(r140 verifier) No building destroyer near a way down: its alarm count goes."""
    ca = getattr(memory, "cavern_alarm", None)
    if isinstance(ca, dict) and "wrecker" in ca:
        memory.cavern_alarm = {k: v for k, v in ca.items() if k != "wrecker"}


def _destroyer_alarm(s, memory, name, proposals, notes, cfg=None) -> None:
    """(r140 G7) A building destroyer near a way down (B, 29 Nov: Crawledace
    came up the sealed door and killed 21 before the alarm): the civilians
    shelter at once, with the seal, away from the ways in (the shelter leaves
    out the tiles near an entrance a destroyer breaks: lua/ai-shelter-plan
    door_only); kept up while it is about, `seal_destroyer_alarm_days` at
    most (r140 verifier: counted from memory.cavern_alarm["wrecker"]; then
    the usual let-down rules apply, as the caverns' and the threats' caps)."""
    cfg = cfg if isinstance(cfg, dict) else {}
    off = {"type": "civ_alert", "on": False}
    on = {"type": "civ_alert", "on": True}
    now = abs_tick(s)
    if memory is not None and isinstance(now, int):
        ca = memory.cavern_alarm if isinstance(getattr(memory, "cavern_alarm", None), dict) else {}
        w = ca.get("wrecker")
        if not isinstance(w, int) or isinstance(w, bool) or w > now:
            memory.cavern_alarm = dict(ca, wrecker=now)
        if destroyer_alarm_over(memory, now, cfg):
            days = (now - memory.cavern_alarm["wrecker"]) // TICKS_PER_DAY
            notes.append(f"{name} breaks buildings and is near a way into the fort, {days} day(s) now: the AI no "
                         "longer holds the alarm for it alone (the fort can't stay indoors for ever); the ways "
                         "down stay locked and the shelter keeps away from them")
            return
    proposals[:] = [p for p in proposals if p.action != off]
    notes.append(f"{name} breaks buildings and is near a way into the fort: the doors on the way down may not "
                 "hold, so the civilians shelter away from the cavern ways while it is about")
    if s.get("civ_alert") or any(p.action == on for p in proposals):
        return
    if s.get("civ_alert_ready") is True:
        proposals.append(Proposal("threat_alert", on,
                                  f"{name} breaks buildings and is near a way up from the caverns: the seal's "
                                  "doors may not hold it; sound the alarm now (the civilians shelter away from "
                                  "the cavern ways)", 0))
    else:
        from planner_military import no_shelter
        no_shelter(s, memory, f"{name} breaks buildings and is near a way up from the caverns", proposals, notes)


def _cavern_beasts(s, cfg, memory, t, rules, proposals, notes):
    """(0.105.26) F lost 54 and C 12 to forgotten beasts that came in through
    caverns the AI opened. While a forgotten beast or other great danger is
    loose in the caverns, every cavern opening on record (the bridge keeps
    them: the gates' cavern entrances, the doors and hatches on the way down)
    is locked, whatever the squads could do; not while citizens are down
    there (the player is told). A cavern well's shaft is shut by its own
    watcher meanwhile (no water through it). Opened again once it's gone."""
    d = _d(s.get("deep"))
    sealed = _d(t.get("sealed"))
    _cavern_doors(s, memory, proposals, notes, cfg)
    if not rules["seal_caverns"]:
        for name in sealed:
            proposals.append(Proposal("seal_cavern", {"type": "seal_cavern", "layer": name, "open": True},
                                      "sealing the caverns is off on the Rules tab: unlock the way down", 3))
        return
    if not deep_read(s):
        # (0.105.33) get_deep failed (or wasn't sent): the seals stay as they
        # are until a good read says the caverns are clear
        if sealed:
            err = str(_d(s.get("deep")).get("error") or _d(s.get("_errors")).get("deep") or "not in the report")
            notes.append(f"the caverns couldn't be read this cycle ({err[:80]}): the ways into them stay "
                         "locked until they can")
        return
    great = cavern_great(s)
    # (item7) the great dangers below on tiles the fort hasn't seen (B: three
    # forgotten beasts, none in `dangers`): one that can walk to the dwarves is
    # sealed out as a seen one is; any of them keeps the seal on
    from planner_unseen import unseen_great, unseen_words
    unseen = unseen_great(s)
    from_unseen = False
    caverns = [c for c in _l(d.get("caverns")) if isinstance(c, dict)]
    ops = [o for o in _l(_d(t.get("openings")).get("list")) if isinstance(o, dict)]
    import planner_cavern_seal as pcs
    if not great:
        # (r138 G2) E 10:50: an unseen flier came up an open way: one that flies
        # counts as a walker while a way into the caverns stands open
        open_way = ALL_CAVERNS not in sealed or any(
            o.get("built") is not False and not o.get("locked") and not o.get("sealed")
            for o in seal_lockable_rows(ops))
        from planner_cavern_ways import seal_layers      # (0.111) none through rock into the AI's way's cavern
        walkers = [x for x in unseen if pcs.unseen_flier_walks(x, seal_layers(s, x, caverns), open_way)]
        if walkers:
            great, from_unseen = walkers, True
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    if great:
        beast = great[0]
        who = f"{beast.get('name') or 'a great beast'} ({beast.get('kind')}" + (
            f", in {beast['layer']}" if beast.get("layer") else "") + (
            ", not yet seen, its way open to the dwarves)" if from_unseen else ")")
        tiles, seen = [], set()
        for c in caverns:
            if c.get("open"):
                for p in seal_tiles(c):
                    k = tuple(p.get(q) for q in ("x", "y", "z"))
                    if all(_num(v) for v in k) and k not in seen:
                        seen.add(k)
                        tiles.append({"x": p["x"], "y": p["y"], "z": p["z"]})
        # (0.105.51) not a cavern well's door the seal leaves open (its shaft gate keeps the
        # cavern out, or a dwarf is beyond it): R3 counted "1 door on record, 1 open" and the
        # bridge refused "no door or hatch on the way down to lock" (A 12, B 9, C 7, E 7)
        lockable = seal_lockable_rows(ops)
        # (a door reads closed whenever nobody passes: only the lock, or the seal's own lever pull, counts)
        # (0.105.45) a door a lure holds open (lua/ai-lure.lua, its phase "open") is open on purpose:
        # the lure locks it again itself (planner_lure)
        unlocked = [o for o in lockable if o.get("built") is not False and not o.get("locked") and not o.get("sealed")
                    and not o.get("lure_open")]
        down = cavern_down(t, caverns)
        now = abs_tick(s)
        pcs.note_seen(memory, now)
        # (r138 G2) a seal refused for a dwarf on the far side: asked again at
        # once (the watcher meanwhile), and the wait it began kept
        refused_at = pcs.far_side_refused(memory, now)
        pcs.recall_refused(memory)      # (fb-round) a seal waiting on its recall: asked again at once
        pcs.not_held_refused(memory, now)   # (G1) "NOT HELD": the cavern way walled shut, the seal asked again at once
        breaks = pcs.beast_breaks_out(s, great)
        # (fb-round) every citizen below is called up by the seal (its recall
        # burrow) and waited on recall_ticks: shorter when a beast can come at them
        down0 = list(down)
        rticks = pcs.recall_ticks(bool(cavern_at_risk(down0, great, caverns)), cfg) if down0 else None
        if not down0 and refused_at is None:
            # (fb-round fix, verifier 141 #2) nobody below: no wait runs; an old one (an earlier
            # beast's, dead or lured before the lock) never shuts the next beast's dwarves out at once
            pcs.seal_book(memory).pop("wait", None)
        # (r140 G7) a building destroyer near a way down: the doors may not hold
        wrecker = pcs.beast_destroyer(s, great, caverns, cfg)
        shut_why = ""
        # (v35 fix) the alarm is held for them `cavern_alarm_max_days` at most:
        # then let down and the ways locked (whoever can't climb out is the
        # stranded rules': their gate opened once the caverns hold no great danger)
        held_days, over, rewait = 0, False, False
        if memory is not None:
            ca = memory.cavern_alarm if isinstance(getattr(memory, "cavern_alarm", None), dict) else {}
            now = abs_tick(s)
            # (0.105.51) the last let-down is kept (cavern_realarm_wait)
            lifted = {"lifted": ca["lifted"]} if cavern_realarm_wait(memory, now, cfg) else {}
            # (r140 verifier) the destroyer's alarm count is kept through these
            wk = {"wrecker": ca["wrecker"]} if isinstance(ca.get("wrecker"), int) else {}
            if down and (ALL_CAVERNS not in sealed or unlocked):
                since = ca.get("since")
                if not isinstance(since, int) or isinstance(since, bool) or since > now:
                    since = now
                    memory.cavern_alarm = dict(lifted, since=now, **wk)
                held_days = (now - since) // TICKS_PER_DAY
                over = held_days >= _c(cfg, "cavern_alarm_max_days")
                if over and not lifted:
                    memory.cavern_alarm = dict(memory.cavern_alarm, lifted=now)
                elif not over and lifted:
                    over = rewait = True
            elif ca != dict(lifted, **wk):
                memory.cavern_alarm = dict(lifted, **wk)
        if rewait:
            n = int(_d(t.get("cavern_citizens")).get("n") or len(down))
            notes.append(f"{who} is about and {n} citizen(s) went down into the caverns again: the alarm was let "
                         f"down for the caverns less than {_c(cfg, 'cavern_realarm_days')} days ago and isn't "
                         "raised again so soon (the whole fort would stop); the ways down are locked, and whoever "
                         "can't climb out is let in by their gate once the caverns hold no great danger")
            down = []
            reach = int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0)
            from planner_military import hazard_alert
            other = hazard_alert(s, cfg) or threat_alert(s, cfg)
            if (s.get("civ_alert") and getattr(memory, "ai_alert_raised", False) and not reach and not other
                    and not any(p.action == {"type": "civ_alert", "on": False} for p in proposals)):
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False},
                                          "the alarm was held for citizens in the caverns not long ago: it "
                                          "comes down, and the ways down are locked", 0))
            shut_why = "the fort can't wait on them"
        elif over:
            n = int(_d(t.get("cavern_citizens")).get("n") or len(down))
            # (0.105.36) not while another danger holds the alarm (a berserk
            # dwarf, a werebeast, fire, a cloud, the undead): every other
            # release checks them, and it flipped on and off
            from planner_military import hazard_alert
            other = hazard_alert(s, cfg) or threat_alert(s, cfg)
            notes.append(f"{who} is about and {n} citizen(s) are still in the caverns after {held_days} day(s) of "
                         + (f"the alarm: the AI locks the ways down (the fort can't wait on them; the alarm stays "
                            f"up for {other}); " if other else
                            "the alarm: the AI lets the alarm down and locks the ways down (the fort can't wait on "
                            "them); ")
                         + "whoever can't climb out is let in by their gate once the caverns hold no great danger")
            down = []
            reach = int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0)
            if (s.get("civ_alert") and getattr(memory, "ai_alert_raised", False) and not reach and not other
                    and not any(p.action == {"type": "civ_alert", "on": False} for p in proposals)):
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False},
                                          f"the alarm held {held_days} day(s) for citizens in the caverns: it comes "
                                          "down, and the ways down are locked", 0))
            shut_why = "the fort can't wait on them"
        # (0.105.54) the kill plan: the seal held open for a fight under way
        hunting = False
        try:
            # (item7) no kill plan for a beast not yet seen: sealed out first
            if not from_unseen:
                hunting = _beast_hunt(s, cfg, memory, t, great, ops, down, sealed, unlocked, proposals, notes)
        except Exception as e:  # noqa: BLE001  (the seal as before)
            notes.append(f"the beast plan failed ({type(e).__name__}: {str(e)[:80]})")
        if hunting:
            pass
        elif ALL_CAVERNS not in sealed or unlocked or (wrecker and not pcs.seal_may_not_hold(t)):
            def seal_proposal(shut: str) -> None:
                # (r138 G2) the far side per layer (the beasts' layers' levels and
                # ids) and shut_out: the bridge's watcher repeats this call
                act = {"type": "seal_cavern", "layer": ALL_CAVERNS, "openings": True}
                if tiles:
                    act["tiles"] = tiles[:20]
                zs = [(c["z_bottom"], c["z_top"]) for c in caverns if _num(c.get("z_top")) and _num(c.get("z_bottom"))]
                if zs:
                    act["z1"], act["z2"] = int(min(min(z) for z in zs)), int(max(max(z) for z in zs))
                bz, ids = pcs.beast_far_side(great, caverns)
                if bz:
                    act["beast_zs"] = bz
                if ids:
                    act["beast_ids"] = ids[:10]
                if shut:
                    act["shut_out"] = True
                if wrecker:
                    act["destroyer"] = wrecker[:80]       # (r140 G7) a drawbridge raised too; `holds` false
                if down0:
                    # (fb-round) the seal calls them up and waits (locks at once when a
                    # beast comes within recall_near of a way down)
                    act["recall"] = True
                    act["recall_ticks"] = rticks
                    act["recall_near"] = pcs.RECALL_NEAR_TILES
                still_open = seal_open_words(s, ops, caverns, off)   # (fb round, the stair group)
                from planner_switch import Switch
                sw = Switch(memory, "cavern_seal", cfg=cfg)
                sw.decide(True, s, observed=False, emergency=True)     # (a seal is never held)
                sw.expect("seal_cavern", {"type": "seal_cavern", "openings": True})
                proposals.append(Proposal("seal_cavern", act,
                                          f"{who} is on the map: lock every way into the caverns "
                                          f"({len(lockable)} door(s) and hatch(es) on record"
                                          + (f", {len(unlocked)} open" if unlocked else "")
                                          + "), whatever the squads could do"
                                          + still_open
                                          + (f"; {shut}: whoever is below is let back in by their gate once "
                                             "the caverns hold no great danger" if shut else "")
                                          + (f"; {wrecker} breaks buildings: the doors may not hold, so the "
                                             "alarm sounds with the seal" if wrecker else ""), 1))
            can_seal = bool(tiles or lockable) and not _seal_refused_none(memory, s)
            if down:
                risk = cavern_at_risk(down, great, caverns)
                # (fb-round) a beast that breaks buildings or flies no longer locks them
                # out at once: they are called up and waited on (rticks); the seal locks
                # at once when it comes near a way down
                if not shut_why and pcs.wait_over(memory, now, refused_at, start=True, ticks=rticks):
                    shut_why = f"the dwarves below were called up and waited on {rticks} ticks and more"
                n = int(_d(t.get("cavern_citizens")).get("n") or len(down))
                where = ", ".join(f"{_d(x).get('name')} at x{_d(x).get('x')} y{_d(x).get('y')} "
                                  f"elevation {(_d(x).get('z') or 0) + off}" for x in down[:3])
                # (0.105.35) the AI calls them up itself: the alarm sends the
                # civilians into the shelter (inside the fort), and holds while
                # they are down there; the ways are locked once they're out
                if risk:
                    proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]
                if not risk and not s.get("civ_alert"):
                    # (item4) F (13 Nov): 110 alarms for beasts in Cavern1 while a fisherdwarf was
                    # in another layer, each lifted a minute later: none for a beast that can't come at them
                    # (r138 G2) and the ways down locked now: the far side is judged per layer
                    notes.append(f"{who} is about and {n} citizen(s) are in the caverns ({where}), none where "
                                 "it is: no alarm (the whole fort would stop); the seal calls them up (its "
                                 f"recall burrow) and locks the ways down once they're out, at most {rticks} "
                                 "ticks from now, at once if it comes near a way down")
                elif s.get("civ_alert"):
                    notes.append(f"{who} is about and {n} citizen(s) are still in the caverns ({where}): the alarm "
                                 "calls them up; the ways down are locked once they're out")
                elif s.get("civ_alert_ready") is True:
                    if not any(p.action == {"type": "civ_alert", "on": True} for p in proposals):
                        proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True},
                                                  f"{who} is about and {n} citizen(s) are in the caverns ({where}): "
                                                  "sound the alarm to call them up, then lock the ways down", 0))
                    notes.append(f"{who} is about and {n} citizen(s) are in the caverns: the alarm calls them up "
                                 "before the ways down are locked")
                else:
                    from planner_military import no_shelter
                    no_shelter(s, memory, f"{who} is about and {n} citizen(s) are in the caverns ({where})",
                               proposals, notes)
                if can_seal:
                    # (r138 G2) asked all the same: the bridge seals unless one is in the
                    # beast's own layer or within its walk (then its watcher tries every 50 ticks)
                    seal_proposal(shut_why)
            elif ((not lockable or _seal_refused_none(memory, s)) and not _seal_has_lock(caverns)
                  and (tiles or any(c.get("open") for c in caverns))):
                # (item7) nothing on the way down to lock: B, E and A (13 Nov)
                # were refused "no door or hatch on the way down to lock" over
                # and over. The AI closes the way itself first (a door, or the
                # opening walled when nobody needs it), or says why it needn't
                _cavern_close_way(s, who, caverns, proposals, notes)
            elif can_seal:
                if not shut_why and breaks:
                    shut_why = f"{breaks} (no wait for the dwarves below)"
                if not shut_why and refused_at is not None and pcs.wait_over(memory, now, refused_at):
                    shut_why = f"the dwarves below were waited on {pcs.SEAL_WAIT_TICKS} ticks and more"
                seal_proposal(shut_why)
            elif any(c.get("open") for c in caverns):
                # (0.105.35) the AI maps the entrances again (a cavern opening it
                # finds gets its door or hatch, _cavern_doors); only when a fresh
                # map finds none is the player told, with what the AI does
                ent = _d(s.get("entrances"))
                age = (abs_tick(s) - ent["scanned_tick"]) if isinstance(ent.get("scanned_tick"), int) else None
                if age is None or not 0 <= age < TICKS_PER_DAY:
                    proposals.append(Proposal("cavern_scan", {"type": "scan_entrances"},
                                              f"{who} is about and the fort is open to the caverns with no door or "
                                              "hatch known on the way down: map the entrances again to find the "
                                              "openings and put doors on them", 1))
                else:
                    ask_player(notes, f"{who} is about and the fort is open to the caverns, but the entrances "
                                      "mapped today show no spot for a door or hatch on the way down, and the AI "
                                      "can't wall an opening it hasn't mapped; meanwhile it maps them again each "
                                      "day and puts a door on any opening it finds")
            elif not lockable and any(o.get("kind") == "well" or o.get("seal_skip") or o.get("well_blocked")
                                      for o in ops):
                # (r2h7) R3: the only ways down on record were the cavern well's: its shaft
                # hatch (worked by its watcher) and its door (left open: the shaft gate keeps
                # the cavern out). Said, not asked of the bridge (refused 24 of 24)
                notes.append(f"{who} is about: the only way down on record is the cavern well, whose shaft gate "
                             "shuts by itself when a danger comes near it; nothing else to lock")
            if (refused_at is not None and not shut_why.startswith("the fort can't wait") and not s.get("civ_alert")
                    and s.get("civ_alert_ready") is True
                    and not any(p.action == {"type": "civ_alert", "on": True} for p in proposals)):
                # (r138 G2) the seal refused for a dwarf on the far side: the alarm at once calls them up
                proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True},
                                          f"{who} is about and the seal was refused for a dwarf on the far side: "
                                          "sound the alarm to call them up, then lock the ways down", 0))
        else:
            pcs.seal_book(memory).pop("wait", None)         # (r138 G2) sealed: no far-side wait runs
        if wrecker:
            _destroyer_alarm(s, memory, wrecker, proposals, notes, cfg)
        else:
            _wrecker_clear(memory)
        shafts =[x for x in _l(_d(s.get("projects")).get("well_lids")) if isinstance(x, dict)
                  and x.get("gate") in ("open", "closed", "pulling")]
        # (group 2) a bridge that judges the shaft itself shuts it only for a
        # danger that could come up it (not for every beast in the caverns): said
        # only for a shaft shut now
        if shafts and any((x.get("watch_rule") or 0) >= 2 for x in shafts):
            shafts = [x for x in shafts if x.get("gate") in ("closed", "pulling")]
        if shafts:
            notes.append(f"the cavern well's shaft is shut while {who} is about: the well draws no water until "
                         "it's gone (then it's opened again)")
            patients = int(_d(s.get("dwarves")).get("needs_medical_care") or 0)
            from planner_well_truth import truth_on, wells_built, wells_giving      # (0.110 1.13)
            if patients and (not wells_giving(s) if truth_on() else wells_built(s) <= len(shafts)):
                # (0.105.35) said, not asked: the water rule marks the nearest
                # open water (not the caverns') a water source meanwhile, and the
                # wells rule places another well
                notes.append(f"{patients} injured dwarves need water and the only well is the cavern well, "
                             f"shut against {who}: the nearest open water outside the caverns is made a water "
                             "source meanwhile, and another well is placed when it can be")
    else:
        # (0.105.143) C 29 Nov 22:21-22:22: the hunt's beast went from the seen list to the
        # unseen one between two cycles; its record was ended, and with it the squads' post
        hb = _d(getattr(memory, "beast_hunt", None)) if memory is not None else {}
        if not (hb.get("id") is not None and any(_d(x).get("id") == hb.get("id") for x in unseen)):
            _hunt_over(s, memory, notes)
        _wrecker_clear(memory)
        pcs.seal_book(memory).pop("wait", None)     # (fb-round fix, verifier 141 #2) no great beast: no wait
        ca = getattr(memory, "cavern_alarm", None) if memory is not None else None
        if isinstance(ca, dict) and "since" in ca:
            # (the same: an earlier beast's alarm start counted the next beast's dwarves as held for days)
            memory.cavern_alarm = {k: v for k, v in ca.items() if k != "since"}
        if unseen:
            # (item12) C 5 Dec: the citizens below called up at once (the recall alone)
            from planner_unseen import unseen_recall
            unseen_recall(s, cfg, memory, unseen, cavern_down(t, caverns), caverns, sealed, proposals, notes,
                          ALL_CAVERNS)
            # (item7) below and not yet seen, none able to walk to the dwarves
            # (B: three forgotten beasts): the ways down stay locked; said
            notes.append(f"{len(unseen)} great beast(s) below the fort not yet seen ({unseen_words(unseen)}): "
                         "none can walk to the dwarves (no cavern ground joins the fort's)"
                         + ("; the ways into the caverns stay locked while they live" if sealed else
                            "; nothing to lock now, and a cavern well's shaft gate shuts as one comes near"))
        elif ALL_CAVERNS in sealed:
            _seal_reopen(s, cfg, memory, proposals, notes)
        else:
            from planner_unseen import recall_release      # (item12) the recall alone let go
            recall_release(s, cfg, memory, sealed, proposals, notes, ALL_CAVERNS)
    # seals from before 0.105.26, one per layer: opened once no great beast is in that layer
    here = {x.get("layer") for x in great} | {x.get("layer") for x in unseen}
    names = {c.get("name") for c in caverns}
    for name, rec in sealed.items():
        if name == ALL_CAVERNS:
            continue
        if name in names and name not in here:
            proposals.append(Proposal("seal_cavern", {"type": "seal_cavern", "layer": name, "open": True},
                                      f"no great beast left in {name}: unlock the way down again", 3))
        elif name not in names:
            # (0.105.0 review) a sealed layer the deep report no longer lists: unlocked after some days
            days = _d(rec).get("days")
            if _num(days) and days >= _c(cfg, "seal_missing_days"):
                proposals.append(Proposal("seal_cavern", {"type": "seal_cavern", "layer": name, "open": True},
                                          f"{name} sealed {days} days and no longer in the deep report: unlock "
                                          "the way down", 3))


def _seal_reopen(s, cfg, memory, proposals, notes) -> None:
    """(r138 G2) The ways into the caverns opened again only once no great
    danger or forgotten beast is on the map at all (any layer, seen or not: F
    07:11, one beast died with another about), a quiet hold after the last one
    (`seal_quiet_ticks`), and the Switch's hold since the seal went on."""
    import planner_cavern_seal as pcs
    from planner_switch import Switch
    now = abs_tick(s)
    left = pcs.great_on_map(s)
    # (0.105.139, the verifier) "never sealed in": a great danger on the surface or in the fort's upper
    # levels (a titan, a megabeast up top) doesn't keep the caverns locked: citizens shut out below were
    # held there for good. A forgotten beast still does, wherever it is (it comes from below).
    left = [x for x in left if str(_d(x).get("layer") or "") != "upper_levels"
            or _d(x).get("kind") == "forgotten beast" or "ForgottenBeast" in _l(_d(x).get("kinds"))]
    if left:
        pcs.note_seen(memory, now)
        b = _d(left[0])
        notes.append(f"{b.get('name') or 'a great beast'} ({b.get('kind') or ', '.join(_l(b.get('kinds'))) or 'great danger'}"
                     + (f", {b['layer']}" if b.get("layer") else "") + ") is still on the map: the ways into the "
                     "caverns stay locked until no great danger is left")
        return
    wait = pcs.quiet_left(memory, now, cfg)
    if wait > 0:
        notes.append(f"the last great danger left the map: the ways into the caverns open after a quiet hold "
                     f"({wait} ticks more)")
        return
    sw = Switch(memory, "cavern_seal", cfg=cfg)
    sw.decide(False, s, observed=True)
    if sw.held:
        notes.append(f"no great danger left: the ways into the caverns open again soon ({sw.held_words()})")
        return
    proposals.append(Proposal("seal_cavern", {"type": "seal_cavern", "layer": ALL_CAVERNS, "open": True},
                              "no forgotten beast or other great danger left on the map: the ways "
                              "into the caverns opened again", 3))
    sw.expect("seal_cavern", {"type": "seal_cavern", "open": True})


# --- (0.105.54) the beast killed, not only hidden from -------------------------

def _threat_row(s: dict, bid) -> dict:
    """The others_on_map row of a threat (its facts), {} if none."""
    for o in _l(_d(s.get("others_on_map")).get("threats")):
        if isinstance(o, dict) and o.get("id") == bid and bid is not None:
            return o
    return {}


def _pos(b: dict):
    p = _d(b.get("pos"))
    if all(_num(p.get(k)) for k in ("x", "y", "z")):
        return p
    if all(_num(b.get(k)) for k in ("x", "y", "z")):
        return {"x": b["x"], "y": b["y"], "z": b["z"]}
    return None


def _far(a, b) -> float:
    if not a or not b or not all(_num(_d(b).get(k)) for k in ("x", "y", "z")):
        return 1e9
    return abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]) + 3 * abs(a["z"] - b["z"])


def _hunt_doors(t: dict) -> list:
    """The seal's doors and hatches on the ways down (what the squads hold)."""
    # (r2h7) the seal's own test (seal_lockable_rows): what it can lock, the squads hold
    return [o for o in seal_lockable_rows(_l(_d(t.get("openings")).get("list")))
            if o.get("building") in ("Door", "Hatch") and o.get("built") is not False
            and all(_num(o.get(k)) for k in ("x", "y", "z"))]


def _cavern_posts(s: dict) -> list:
    """The cavern openings with fortifications and posts behind them (the kill
    zones report's survey): where crossbows shoot at a beast coming up."""
    return [e for e in _l(_d(s.get("killzones")).get("entrances")) if isinstance(e, dict) and e.get("kind") == "cavern"
            and int(e.get("posts") or 0) > 0 and e.get("id") is not None and not e.get("error")]


def beast_tactic(s: dict, memory, cfg: dict, beast: dict) -> dict:
    """(0.105.54) The kill plan for one great beast (planner_matchup.beast_plan
    on its facts and the squads not on the player's orders), checked against
    the fort: a ranged plan needs a fortified cavern opening, a melee one a
    door on the way down; a fight called off before isn't tried again while
    it is here. Adds `squads` (ids), `door` or `post`, `name`, `destroyer`."""
    from planner_matchup import beast_plan, fight_bar_of
    from planner_military import _players, called_off_ids
    from planner_beast_factor import learned_factor
    row = dict(_d(beast))
    # (0.119) one the fort hasn't seen stands in no threat list, but its body and attacks are in the hunt's: 28 Dec, all 9 unseen ones
    # read as 18 to beat, 66 to 446 by their facts ("the squads could take it once the fort sees it")
    for r in (next((x for x in _l(_d(s.get("hunt")).get("targets")) if isinstance(x, dict) and x.get("id") == row.get("id") is not None), {}),
              _threat_row(s, row.get("id"))):
        row.update({k: v for k, v in r.items() if v is not None})
    lure_b = next((b for b in _l(_d(s.get("lures")).get("beasts")) if isinstance(b, dict)
                   and b.get("id") == row.get("id")), {})
    avoid = lure_b.get("immune") if isinstance(lure_b.get("immune"), bool) else None
    if row.get("destroyer") is None and lure_b.get("destroyer") is not None:
        row["destroyer"] = lure_b.get("destroyer")
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)
              and can_fight(q, cfg) and not _players(q)]
    ff = _d(getattr(memory, "fight_factor", None)) if memory is not None else {}
    plan = beast_plan(row, squads, fight_bar_of(s, memory, cfg),
                      lambda x: learned_factor(ff, x), trap_avoid=avoid)
    plan["name"] = str(row.get("name") or row.get("kind") or "a great beast")
    plan["destroyer"] = bool(row.get("destroyer"))
    avoid = row.get("trap_avoid") if avoid is None else avoid

    # (item1, C 29 Nov) a hunt posted for it keeps its verdict (the Switch's band and hold)
    from planner_beast_commit import held_verdict, kept_door
    held_verdict(s, memory, cfg, row.get("id"), plan)

    def hold(missing):
        plan.update(ready=False, tactic="lure" if avoid else "cage")
        plan["missing"] = [missing] + [m for m in plan["missing"] if m != missing]
    if row.get("id") in called_off_ids(s, memory):
        hold("a fight it doesn't win (the last one was called off)")
    at = _pos(row)
    if plan["ready"] and plan["tactic"] == "ranged":
        posts = sorted(_cavern_posts(s), key=lambda e: _far(at, e))
        if posts:
            # (item1) the post the hunt chose is kept (planner_beast_commit.kept_door)
            plan["post"], moved = kept_door(memory, row.get("id"), at, posts, cfg, key="post")
            if moved:
                plan["moved"] = moved
            plan["squads"] = [q["id"] for q in squads if squad_ranged(q)]
        else:
            hold("fortifications at a cavern opening (the crossbows shoot through them)")
    if plan["ready"] and plan["tactic"] == "melee":
        doors = sorted(_hunt_doors(_d(s.get("threats"))), key=lambda o: _far(at, o))
        if doors:
            # (item1, C 29 Nov 22:52-23:01: squad 182 sent between two cavern doors as the
            # beast walked) the door the hunt chose is kept (planner_beast_commit.kept_door)
            door, moved = kept_door(memory, row.get("id"), at, doors, cfg)
            plan["door"] = {k: door[k] for k in ("x", "y", "z")}
            if moved:
                plan["moved"] = moved
            plan["squads"] = [q["id"] for q in squads]
        else:
            hold("a door on the way down for the squads to hold")
    plan.setdefault("squads", [])
    return plan


def squad_ranged(q: dict) -> bool:
    """A squad that shoots: the AI's crossbow uniform, or more ranged power than melee."""
    from planner_matchup import shoots
    return shoots(q)


def _plan_words(plan: dict) -> str:
    from planner_matchup import TACTIC_WORDS
    w = f"the plan is {TACTIC_WORDS.get(plan.get('tactic'), plan.get('tactic'))}"
    if not plan.get("ready") and plan.get("goal") and plan.get("goal") != plan.get("tactic"):
        w += f", building toward {TACTIC_WORDS.get(plan['goal'], plan['goal'])}"
    return w


def _hunt_over(s: dict, memory, notes: list) -> None:
    """No great beast left in the caverns: the plan's record ends (said once
    when the seal had been opened for it)."""
    if memory is None:
        return
    h = getattr(memory, "beast_hunt", None)
    if isinstance(h, dict) and h:
        if h.get("stage") == "open":
            notes.append(f"{h.get('name') or 'the great beast'} is gone from the caverns (killed or fled) after "
                         f"the seal was opened for the fight ({h.get('tactic')})")
        memory.beast_hunt = {}


def _hunt_split(s: dict, beasts: list) -> tuple[list, list]:
    """(r138) (below, inside) of these great beasts: inside the fort or above
    the first cavern (planner_inside_beast.beast_not_below, on the beast's
    own threat row too): no seal holds those."""
    from planner_inside_beast import beast_not_below as beast_inside
    out, ins = [], []
    for b in beasts:
        b = _d(b)
        (ins if beast_inside(s, b) or beast_inside(s, dict(_threat_row(s, b.get("id")), id=b.get("id")))
         else out).append(b)
    return out, ins


def _beast_hunt(s, cfg, memory, t, great, ops, down, sealed, unlocked, proposals, notes) -> bool:
    """(0.105.54) The sealed beast's kill plan, acted on. True while the seal is
    held open for the fight (the lock is not asked again meanwhile)."""
    if memory is None or not great:
        return False
    h = memory.beast_hunt if isinstance(getattr(memory, "beast_hunt", None), dict) else {}
    now = abs_tick(s)
    if not isinstance(now, int):
        return False
    loose = [b for b in great if not b.get("caged")]
    # (r138, the player 29 Nov) a great beast inside the fort, among the dwarves,
    # is no seal's or lure's: the squads' rule fights it (never "kept sealed")
    loose, inside = _hunt_split(s, loose)
    if inside:
        names = ", ".join(str(_d(b).get("name") or "a great beast") for b in inside[:3])
        notes.append(f"{names}: not down in the caverns (inside the fort or above it): no cavern seal or lure "
                     "holds it; the squads' rule has it (inside the fort: fought at about even odds)")
        if not loose:
            if h.get("id") in {_d(b).get("id") for b in inside}:
                memory.beast_hunt = {}
            return False
    if len(loose) != 1:
        if h.get("stage") == "open":
            h.update(stage="sealed", retry=now)
            memory.beast_hunt = h
            notes.append(f"{len(loose)} great beasts below: the seal is locked again (one is fought at a time)")
            return False
        notes.append(f"{len(loose)} great beasts below: the caverns stay sealed (the AI opens them for one at a time)")
        return False
    b = loose[0]
    if h.get("id") != b.get("id"):
        h = {"id": b.get("id"), "stage": "sealed", "since": now}
    was_committed = h.get("stage") in ("posting", "open")      # (item1) the verdict's flip booked once
    plan = beast_tactic(s, memory, cfg, b)
    who = plan["name"]
    h.update(name=who, tactic=plan["tactic"], goal=plan.get("goal"))
    memory.beast_hunt = h
    extra = " (it breaks doors: the seal may not hold it)" if plan.get("destroyer") else ""
    called = b.get("id") in __import__("planner_military").called_off_ids(s, memory)
    if h.get("stage") == "open":
        days = (now - int(h.get("opened") or now)) // TICKS_PER_DAY
        able = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)
                and q.get("id") in set(_l(h.get("squads"))) and can_post(q, cfg)]
        why = ("citizens went down into the caverns" if down else
               "the fight went badly (called off)" if called else
               "no squad able to fight is left" if not able else
               f"it was open {days} day(s) and {who} never came" if days >= _c(cfg, "beast_open_days") else "")
        if why:
            h.update(stage="sealed", retry=now + _c(cfg, "beast_retry_days") * TICKS_PER_DAY)
            notes.append(f"{who}: the seal opened for the fight is locked again ({why}); "
                         f"{_plan_words(plan)}")
            return False
        if s.get("civ_alert"):
            # (0.105.143) the alarm stays up while the seal is open for the fight (a worker
            # going back down locks it again)
            proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]
        if plan["tactic"] == "melee" or h.get("tactic") == "melee":
            on = {x for q in able for x in _l(q.get("kill_ids"))}
            if b.get("id") not in on:
                for q in able:
                    if not any(p.action.get("squad_id") == q["id"] for p in proposals):
                        proposals.append(Proposal("beast_hunt", {"type": "squad_orders", "squad_id": q["id"],
                                                                 "kill": [b["id"]]},
                                                  f"{who}: the seal is open for the fight: "
                                                  f"{q.get('name') or 'the squad'} goes at it", 0))
        notes.append(f"{who}{extra}: {_plan_words(plan)}"
                     + (f" ({plan.get('why')})" if plan.get("held") else "")      # (item1) the verdict held, said
                     + f"; stage: the seal is open for the fight ({days} day(s)), {len(able)} squad(s) on it")
        return True
    sealed_now = ALL_CAVERNS in sealed and not unlocked
    if not sealed_now:
        notes.append(f"{who}{extra}: {_plan_words(plan)}; stage: sealing it out first")
        return False
    retry = h.get("retry")
    if isinstance(retry, int) and now < retry:
        notes.append(f"{who}{extra}: kept sealed; {_plan_words(plan)}; stage: the last try was shut "
                     f"{max(1, (retry - now) // TICKS_PER_DAY)} day(s) before the next")
        return False
    if not plan["ready"]:
        h["stage"] = "trap"
        miss = "; ".join(plan.get("missing") or [])
        notes.append(f"{who}{extra}: kept sealed ({plan.get('why')}); {_plan_words(plan)}; stage: holding it"
                     + (f"; missing: {miss}" if miss else ""))
        return False
    if down:
        notes.append(f"{who}: {_plan_words(plan)} ({plan.get('why')}); stage: ready, waits until the citizens "
                     "are out of the caverns")
        return False
    others = [i for i in reachable_threats(s, _traits(s), cfg) if i != b.get("id")]
    if others:
        notes.append(f"{who}: {_plan_words(plan)}; stage: ready, waits while {len(others)} other threat(s) "
                     "can reach the dwarves")
        return False
    if any(isinstance(r, dict) and r.get("open") for r in _l(_d(s.get("lures")).get("lures"))):
        notes.append(f"{who}: {_plan_words(plan)}; stage: ready, waits while the lure is open")
        return False
    sq = {q.get("id"): q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)}
    ids = [i for i in plan["squads"] if i in sq]
    if not ids:
        return False
    if plan["tactic"] == "melee":
        at = plan["door"]
        h["door"] = dict(at)           # (item1) the door kept for this beast (planner_beast_commit.kept_door)
        posted = [i for i in ids if {k: _d(sq[i].get("stationed")).get(k) for k in ("x", "y", "z")} == at]
        todo = [i for i in ids if i not in posted]
        where = f"the cavern door at x{at['x']} y{at['y']} z{at['z']}"
    else:
        e = plan["post"]
        h["post"] = {k: e.get(k) for k in ("x", "y", "z")}
        posted = [i for i in ids if sq[i].get("guarding")]
        todo = [i for i in ids if i not in posted]
        where = f"the fortifications by the cavern opening at x{e.get('x')} y{e.get('y')} z{e.get('z')}"
    if s.get("civ_alert"):
        # (0.105.143) C 29 Nov 21:54-22:05: the alarm had called the cavern workers up, the
        # quiet rule lowered it while the squads walked to their post, the workers went back
        # down and the hunt waited on them again: the alarm stays up while the squads post
        proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]
    if todo:
        h.update(stage="posting", squads=ids, posted=h.get("posted") if h.get("stage") == "posting" else now)
        from planner_beast_commit import book_win, note_sent, station_due
        if plan["tactic"] == "melee":
            for i in todo:
                # (item1) an identical station already sent and in force: not sent again
                if not station_due(s, h, sq[i], at, cfg):
                    continue
                proposals.append(Proposal("beast_hunt", {"type": "squad_station", "squad_id": i, **at,
                                                         "what": f"cavern door, to fight {who}"[:60]},
                                          f"{who}: {_plan_words(plan)} ({plan.get('why')}): "
                                          f"{sq[i].get('name') or 'the squad'} takes its post at {where}"
                                          + (f" (the post moved: {plan['moved']})" if plan.get("moved") else ""), 1))
                note_sent(s, h, i, at)
                if not was_committed:
                    book_win(memory, b.get("id"), "beast_hunt", {"type": "squad_station", "squad_id": i})
        else:
            proposals.append(Proposal("beast_hunt", {"type": "archer_post", "entrance_id": e["id"], "squads": todo[:6]},
                                      f"{who}: {_plan_words(plan)} ({plan.get('why')}): the crossbows take their "
                                      f"post behind {where}", 1))
            if not was_committed:
                book_win(memory, b.get("id"), "beast_hunt", {"type": "archer_post", "entrance_id": e["id"]})
        notes.append(f"{who}{extra}: {_plan_words(plan)}"
                     + (f" ({plan.get('why')})" if plan.get("held") else "")      # (item1) the verdict held, said
                     + f"; stage: the squads take their posts at {where} (the seal opens once they're there)")
        return False
    h.update(stage="open", opened=now, squads=ids)
    if not was_committed:
        from planner_beast_commit import book_win
        book_win(memory, b.get("id"), "beast_hunt", {"type": "seal_cavern", "open": True})
    proposals.append(Proposal("beast_hunt", {"type": "seal_cavern", "layer": ALL_CAVERNS, "open": True},
                              f"{who}: {_plan_words(plan)} ({plan.get('why')}); the squads are posted at "
                              f"{where}: open the ways into the caverns for the fight", 1))
    if plan["tactic"] == "melee":
        for i in ids:
            proposals.append(Proposal("beast_hunt", {"type": "squad_orders", "squad_id": i, "kill": [b["id"]]},
                                      f"{who}: the seal opens for the fight: {sq[i].get('name') or 'the squad'} "
                                      "goes at it", 0))
    notes.append(f"{who}{extra}: {_plan_words(plan)}; stage: the squads are posted, the seal opens for the fight")
    return True


STAIRISH = ("STAIR", "RAMP")


def bare_reasons(bare: list, caverns: list) -> list:
    """(item3, C 30 Nov) Why each opening with nothing on it has no closer,
    from the deep report's junction on that tile (its own tile or its gate
    spot): C said "2 way(s) down with nothing on them to lock" every cycle
    and nothing more, while the junction search knew why (its halls under
    Cavern1 "could not be followed to the rest of the fort"). A gate spot
    there: its door, hatch or wall waits to be built. None known: the
    opening's own source (a cavern entrance's: the gates' scan doors it)."""
    by = {}
    for c in caverns:
        for j in _l(c.get("junctions")) if isinstance(c, dict) else []:
            if not isinstance(j, dict):
                continue
            g = _d(j.get("gate"))
            if g and all(isinstance(g.get(k), int) for k in ("x", "y", "z")):
                w = f"its {g.get('build') or 'gate'} is not built yet"
                if j.get("refused"):
                    w += " (refused lately: asked again after a day)"
                by.setdefault((g["x"], g["y"], g["z"]), w)
            k = tuple(j.get(q) for q in ("x", "y", "z"))
            if j.get("why"):
                by.setdefault(k, game_text(j.get("why"), 140))
    out = []
    for o in bare:
        w = by.get((o.get("x"), o.get("y"), o.get("z")))
        if not w:
            src = str(o.get("source") or "")
            if src.startswith("cavern entrance"):
                w = "a cavern entrance with no door: the gates' scan doors or walls it"
            elif src.startswith("cavern junction"):
                w = "its junction is no longer found there (walled, or moved)"
        out.append(w or "")
    return out


def seal_open_words(s: dict, ops: list, caverns: list, off: int = 0) -> str:
    """(29 Nov, the forgotten-beast round) What the seal can't shut, named in
    its reason, so "locked already" is never read as "closed": B 15:47 and
    19:16 said "every door and hatch on the way down is locked already" while
    Crawledace and Shoreperplex came up the cavern way's column.
      * openings on record with nothing standing on them (no door or hatch);
      * through stairs whose cavern side is not walled yet (their walls aren't
        on the openings record: walls need no locking);
      * the cavern way while its tunnel has no linked drawbridge (only its
        door holds it, and a forgotten beast breaks doors)."""
    parts = []
    bare = [o for o in ops if isinstance(o, dict) and not o.get("building") and o.get("kind") != "well"
            and all(isinstance(o.get(q), int) and not isinstance(o.get(q), bool) for q in ("x", "y", "z"))]
    # (item18) a cavern well's rescue stair whose hatch is placed but not built:
    # said as waiting on its hatch, not STILL OPEN (C: the stair's foot read
    # "STILL OPEN" every seal while the hatch on its top step was on record)
    waits = [o for o in bare if _d(o.get("rescue_hatch"))]
    bare = [o for o in bare if not _d(o.get("rescue_hatch"))]
    wait_words = ""
    if waits:
        wait_words = "; " + "; ".join(
            f"{o.get('source') or 'a rescue stair'} at x{o['x']} y{o['y']} elevation {o['z'] + off}: its hatch at "
            f"x{_d(o['rescue_hatch']).get('x')} y{_d(o['rescue_hatch']).get('y')} elevation "
            f"{(_d(o['rescue_hatch']).get('z') or 0) + off} is not built yet (it closes it once built)"
            for o in waits[:3])
    if bare:
        why = bare_reasons(bare, caverns)
        parts.append(f"{len(bare)} way(s) down with nothing on them to lock ("
                     + ", ".join(f"x{o['x']} y{o['y']} elevation {o['z'] + off}"
                                 + (f": {why[i]}" if why[i] else "") for i, o in enumerate(bare[:3])) + ")")
    unwalled = []
    for c in caverns:
        for j in _l(c.get("junctions")) if isinstance(c, dict) else []:
            if isinstance(j, dict) and j.get("through") and not j.get("closed"):
                gl = [g for g in _l(j.get("gates")) if isinstance(g, dict)]
                done = sum(1 for g in gl if g.get("done"))
                unwalled.append(f"x{j.get('x')} y{j.get('y')} ({done} of {len(gl)} "
                                + ("walls round the cavern's stair over it" if j.get("closer") == "cavern_column"
                                   else "cavern-side walls")
                                + (f", {j.get('uncovered')} tile(s) that take none" if j.get("uncovered") else "")
                                + ")")
    if unwalled:
        parts.append(f"{len(unwalled)} through stair(s) not walled off yet: " + "; ".join(unwalled[:3]))
    cw = _d(s.get("cavern_way"))
    if cw.get("state") not in (None, "none", "refused") and cw.get("guard") == "door only" \
            and cw.get("door"):
        dr = _d(cw.get("door"))
        # (G1, 2 Dec) never "locked already" as success for it: NOT HELD, and the plug is the answer
        plug = _d(cw.get("plug"))
        answer = ""
        if plug.get("error"):
            answer = f"; {plug.get('error')}: wall it by hand"
        elif plug:
            answer = (f"; walled shut at x{plug.get('x')} y{plug.get('y')} elevation {plug.get('elevation')} "
                      + ("(its plug waits for its builders)" if plug.get("state") == "planned" else
                         "now (the plug: a constructed wall, which no beast breaks)")
                      + (f"; {plug.get('unreachable')}" if plug.get("unreachable") else ""))
        parts.append(f"the cavern way (door at x{dr.get('x')} y{dr.get('y')} elevation {dr.get('elevation')}) "
                     "has no working drawbridge in its tunnel: only its door holds it, and a forgotten beast breaks "
                     "doors (NOT HELD)" + answer)
    return (("; STILL OPEN: " + "; ".join(parts)) if parts else "") + wait_words


def seal_lockable_rows(ops: list) -> list:
    """(r2h7) The openings the seal can lock, by the bridge's own test
    (ai-threats seal_lockable, which seal_cavern uses too): each row the
    openings report marks `lockable`. A row from an older bridge (no such
    field) is judged as 0.105.51 did: a door or hatch, not a cavern well's
    shaft hatch, not a well door the seal leaves open or a dwarf is beyond."""
    out = []
    for o in ops:
        if not isinstance(o, dict):
            continue
        if "lockable" in o:
            if o.get("lockable") is True:
                out.append(o)
        elif (o.get("kind") != "well" and o.get("building") in ("Door", "Hatch")
              and not o.get("seal_skip") and not o.get("well_blocked")):
            out.append(o)
    return out


SEAL_NONE_WHY = ("no door or hatch", "only cavern well doors")


def _seal_refused_none(memory, s) -> bool:
    """(0.105.51) The seal was refused "no door or hatch on the way down to
    lock" and its back-off still runs: not asked again meanwhile (R3: A 12,
    B 9, C 7, E 7, F 10 refusals) but the way down closed (a door built,
    _cavern_close_way) where the caverns are open to the fort."""
    for k, r in _d(getattr(memory, "refusals", None)).items():
        if (isinstance(k, str) and k.startswith("seal_cavern:") and isinstance(r, dict)
                and str(r.get("why") or "").startswith(SEAL_NONE_WHY)):
            until, now = r.get("until"), abs_tick(s)
            if isinstance(until, int) and isinstance(now, int) and now < until:
                return True
    return False


def _seal_has_lock(caverns: list) -> bool:
    """(item7) Is there anything seal_cavern could lock on the tiles it is
    given: a door or hatch in an open cavern's column, or junctions (the
    deep report doesn't say what stands on them: the bridge looks)."""
    for c in caverns:
        if not c.get("open"):
            continue
        if _l(c.get("junctions")):
            return True
        if any(isinstance(col, dict) and col.get("building") in ("Door", "Hatch") for col in _l(c.get("column"))):
            return True
    return False


CAVERN_SCAN_MAX_TILES = 250000          # lua/ai-gates.lua MAX_TILES: a map that stopped there is cut short


def cavern_way_state(s: dict) -> tuple[str, list]:
    """(item7) What the fort's own entrance map (the gates' walk from the
    citizens, through doors) says of the ways down to the caverns:
    ("stale", []) no map from today; ("none", []) the fort's ground reaches
    no cavern tile (a cavern 'open' to its walk is joined only through the
    cavern wells' lidded shafts or across the surface, behind the gates);
    ("closed", entrances) every cavern opening shut or being shut; ("open",
    entrances) the cavern openings nothing closes yet; ("unknown", []) the
    map stopped at its tile limit."""
    ent = _d(s.get("entrances"))
    st = ent.get("scanned_tick")
    if not isinstance(ent.get("entrances"), list) or not isinstance(st, int):
        return "stale", []
    if not 0 <= abs_tick(s) - st < TICKS_PER_DAY:
        return "stale", []
    if isinstance(ent.get("inside_tiles"), int) and ent["inside_tiles"] >= CAVERN_SCAN_MAX_TILES:
        return "unknown", []            # the map stopped at its limit: it can't say there is none
    cav = [e for e in ent["entrances"] if isinstance(e, dict) and e.get("kind") == "cavern"]
    if not cav:
        return "none", []
    open_ = [e for e in cav if not e.get("sealed") and not e.get("closing")]
    return ("open", open_) if open_ else ("closed", cav)


def _cavern_close_way(s, who, caverns, proposals, notes) -> None:
    """(item7) A great beast below and nothing on the way down to lock:
    the cavern openings the fort's walk finds get a door (lockable by a
    later seal) or, where no door can go, are walled for good (the bridge's
    sealed gate: refused while a citizen is beyond it, a cavern well or the
    cistern draws on that cavern, or the walls would cut the fort apart:
    nobody is shut out of drink or stranded); an older map is mapped anew
    first; with no way down from inside the fort, nothing is locked."""
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    state, ents = cavern_way_state(s)
    if state == "stale":
        if not any(p.action.get("type") == "scan_entrances" for p in proposals):
            proposals.append(Proposal("cavern_scan", {"type": "scan_entrances"},
                                      f"{who} is about and nothing on the way down to the caverns can be locked: "
                                      "map the entrances again to find the openings and close them", 1))
        return
    if state == "unknown":
        ask_player(notes, f"{who} is about and the fort is open to the caverns, but the entrance map stopped at "
                          "its limit before finding a way down; meanwhile the AI maps them again each day and puts a door "
                          "on any opening it finds")
        return
    if state == "none":
        names = ", ".join(str(c.get("name")) for c in caverns if c.get("open")) or "the caverns"
        notes.append(f"{who} is about: the fort's own ground has no way down to {names} (today's entrance map "
                     "finds none: the cavern joins the fort's walk only through the cavern wells' shafts, shut by "
                     "their lids, or across the surface, behind the fort's gates): nothing to lock")
        return
    if state == "closed":
        notes.append(f"{who} is about: the {len(ents)} cavern opening(s) are shut or being shut; the seal locks "
                     "their doors once built")
        return
    rules_ = player_rules(s)
    for e in ents:
        if e.get("id") is None:
            continue
        where = f"x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off}"
        if any(p.action.get("entrance_id") == e["id"] for p in proposals):
            return                       # the doors or a gate are asked for already this cycle
        if e.get("door_spots") and rules_.get("build_gate_doors", True):
            proposals.append(Proposal("cavern_openings", {"type": "build_gate_doors", "entrance_id": e["id"]},
                                      f"{who} is about and the cavern opening at {where} has nothing to lock: "
                                      f"{e['door_spots']} door(s) on it, for the seal to lock", 1))
        elif rules_.get("fortify_entrances", True):
            proposals.append(Proposal("cavern_openings", {"type": "fortify_entrance", "entrance_id": e["id"],
                                                          "style": "sealed"},
                                      f"{who} is about and the cavern opening at {where} ({e.get('width')} wide) "
                                      "takes no door: wall it up (not while a citizen is beyond it or the fort "
                                      "draws water from that cavern)", 1))
        else:
            notes.append(f"{who} is about and the cavern opening at {where} has nothing to lock; building doors "
                         "and gates is off on the Rules tab")
        return


def seal_tiles(c: dict) -> list:
    """(0.105.0 review) The tiles on the actual way down to a cavern: where
    it meets the fort (open_at), each junction (the fort's tile and the
    cavern's beside it), and the column above open_at only where it is a
    stair or ramp or holds a hatch - not every tile up to 6
    levels, whose doors may be any room's."""
    oa = _d(c.get("open_at"))
    out = [oa]
    for j in _l(c.get("junctions")):
        if isinstance(j, dict):
            if j.get("through"):
                # (0.105.140) a stair that goes on to fort levels: never its own tiles (a hatch
                # standing on its column would shut fort levels in); its cavern-side doors and
                # hatches instead (walls need no lock)
                for g in _l(j.get("gates")):
                    if isinstance(g, dict) and g.get("build") in ("door", "hatch"):
                        out.append({k: g.get(k) for k in ("x", "y", "z")})
                continue
            out.append({k: j.get(k) for k in ("x", "y", "z")})
            if isinstance(j.get("cave"), dict):
                out.append({k: j["cave"].get(k) for k in ("x", "y", "z")})
    for col in _l(c.get("column")):
        if isinstance(col, dict) and (any(w in str(col.get("shape") or "").upper() for w in STAIRISH)
                                      or col.get("building") == "Hatch"):
            out.append({"x": oa.get("x"), "y": oa.get("y"), "z": col.get("z")})
    return out


def _rescue(s, cfg, t, proposals, notes):
    r = _d(t.get("rescue"))
    if r.get("error") or not isinstance(r.get("holders"), int):
        return
    if r["holders"] == 0 and r.get("mode") not in ("NobodyDoesThis", "EverybodyDoesThis"):
        proposals.append(Proposal("rescue_labor", {"type": "assign_labor", "job": "RECOVER_WOUNDED", "count": 2},
                                  "nobody outside the squads fetches the wounded (DF's Recover wounded labour): "
                                  "put 2 dwarves on it", 3 if r.get("down") else 5))
    if r.get("down"):
        notes.append(f"{r['down']} wounded dwarf/dwarves lie down waiting to be fetched "
                     f"({r['holders']} may fetch them)")


def _threat_rules(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.0) Round 3's threats: fire, prisoners, thieves, the undead and
    evil weather, werebeasts, cavern beasts, surface dangers, the wounded."""
    t = _d(s.get("threats"))
    if not t or t.get("error"):
        return
    rules = threat_rules_of(s)
    for name, fn, args in (("fire", _fire, (s, cfg, t, proposals, notes)),
                           ("prisoners", _prisoners, (s, cfg, t, rules, proposals, notes)),
                           ("thieves", _thieves, (s, cfg, t, memory, proposals, notes)),
                           ("interrupters", _interrupters, (s, cfg, t, memory, proposals, notes)),
                           ("undead", _undead, (s, cfg, t, proposals, notes)),
                           ("were", _were, (s, cfg, t, rules, proposals, notes, memory)),
                           ("caverns", _cavern_beasts, (s, cfg, memory, t, rules, proposals, notes)),
                           ("rescue", _rescue, (s, cfg, t, proposals, notes))):
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001  (one part failing leaves the others)
            notes.append(f"threat rule {name} failed ({type(e).__name__}: {str(e)[:100]})")
    # the alarm: up for the undead, an evil cloud or a surface beast; kept up while they last
    why = threat_alert(s, cfg)
    # (0.105.0 review) held at most threat_alarm_max_days: past that the AI lets
    # it down (0.105.35: said, not put to the player)
    if why:
        held = memory.threat_alarm if isinstance(getattr(memory, "threat_alarm", None), dict) else {}
        now = abs_tick(s)
        since = held.get("since")
        if not isinstance(since, int) or since > now:
            memory.threat_alarm = {"since": now, "why": why}
            since = now
        days = (now - since) // TICKS_PER_DAY
        if days >= _c(cfg, "threat_alarm_max_days"):
            notes.append(f"{why} for {days} days: the AI no longer holds the alarm for it (the fort can't "
                         "stay indoors for ever); the danger is still watched, and a new threat sounds it again")
            return
    else:
        memory.threat_alarm = {}
    if why.startswith("an evil cloud"):
        from planner_weather import keep_in_active
        if keep_in_active(memory):
            # (item4) the weather rule keeps the civilians in by the burrow: no alarm for the cloud
            notes.append(f"{why}: the civilians are kept inside by the weather rule (no alarm)")
            return
    if why:
        proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]
        if not s.get("civ_alert") and not any(p.action == {"type": "civ_alert", "on": True} for p in proposals):
            if s.get("civ_alert_ready") is True:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True},
                                          f"{why}: sound the alarm (everyone inside, no work on the surface)", 0))
            else:
                from planner_military import no_shelter
                no_shelter(s, memory, why, proposals, notes)        # (0.105.35) the AI makes one
