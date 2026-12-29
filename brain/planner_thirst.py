"""(0.105.46, I2) The thirst watch: why each thirsty citizen doesn't drink,
the remedy for it, and every death of thirst told with its place and the
last reason known.

Why (the 8-13 Nov run): 186 died of thirst over the six forts (A 29, B 97,
C 10, D 10, E 26, F 14); B's 66 died beside 845 drinks. Access, not supply.
Each cause was found one at a time and got its own rule: an open gate DF
held shut (planner_gates gate_stuck), a wounded visitor in the way of every
Drink job (planner_threats _interrupters), jailed office holders with no
water (planner_society _prisoner_water_rule), cavern wells shut
(planner_wells), the stranded (planner_gates stranded / way_in), a shelter
with no drink (the shelter refresh), the insane (planner_insane). This rule
reads the bridge's `thirst` section (lua/ai-thirst.lua: one `reason` a
dwarf) and, per dwarf, uses the remedy that exists for that reason; a rule
that already acts on it this cycle is left to it (no second action):

  insane       nothing makes them drink: said; (item7) the melancholy and
               raving get their thirst set back by the insane rule
               (insane_water, planner_insane)
  mood         a strange mood: said (the mood rules bring the materials)
  chained, jailed   release_prisoners for them (unless the prisoners' water
               rule lets them go this cycle); (fix149) never for one chained
               in an AI cell (the cell's words); a chained dwarf the report
               shows off the jail list (no sentence to cut): no release,
               buckets when none, the player's once dehydrated; a refused
               release held for that dwarf 30 real minutes and a game day
  cell         the AI's killer cell lets them out to drink: said
  stranded     the gates rules (gate_stuck, way_in, stranded) open or dig
               their way: said, with what they do or why they wait;
               (item19) from the act level (thirst_act_timer) a way in dug
               for them, the gate's 6 tiles relaxed (dig_way_in thirsty), a
               few tries (cfg g2_thirst_wayin_tries, default 3); a way_in dig this cycle gets
               the flag; never with the gates shut against enemies or enemies
               able to reach the dwarves; no gate is opened by it
  interrupted  the threats rule's squad goes at whoever interrupts: said
  alert        the AI shelter is the alarm's burrow: refresh_shelter (it
               takes drink tiles back into it); a player's burrow: said
  burrow       the AI's burrows let the thirsty out at their own check;
               DF lets anyone out of a burrow once dehydrated: said
  forbidden    thirst_unforbid: the forbidden drink in their walk group
               let go, the nearest first (new: no existing action unforbids
               drink; never with the gates shut against enemies or near one)
  no_path      the gate rule's unstick when a gate is split; else
               join_levels (areas on one level joined) once, never again
               soon after one that joined nothing; then (R1 g2) thirst_way:
               the AI's own walls on the way taken down, its locked gate
               doors unlocked, else the shortest dig through natural rock
               (the dig guard); a few tries, then Needs you
  no_drink     brewing and a well (the drink and well rules): said
  injured      (R1 g2) thirst_patient: lifted out of the AI hospital burrow,
               the water carrying counted (carriers, buckets, water in
               reach); the fort's part once a cycle: the carrying labour
               when short, buckets when none, a chief medical dwarf and a
               diagnoser; (item2) the tries spread over the thirst (a step of
               thirst between them); no GiveWater job for them, or dehydrated:
               get_up (their Rest ended, they walk to drink) if they can
               stand; dehydrated: the lift asked each retry while they live;
               Needs you only when they can't stand; (item5) the fort's part
               also when every carrier is busy with no GiveWater for them, no
               bucket is free, or they lie outside a bed unable to stand (the
               Recover wounded labour: DF waters only a patient in bed); a
               labour its work detail gives everybody is not asked again
  unknown      (R1 g2) thirst_probe from the act line: their burrows, the
               alarm's, the AI's locked doors near, the drink forbidden or
               claimed: each finding said (the AI's own undone); a few
               tries, then every safety_held_thirst_probe_days; (0.119 n5) what holds
               them (a meeting, a job) is ended by planner_held_thirst
  cancelled, drinking   said only once dehydrated

(R1 g2) Every remedy for a dwarf is counted (thirst_book["ladder"]) and
stops after its tries: a no-op is never asked 37 times (F: join_levels,
dead_ends 0, while four founders died behind the AI's own wall). The
bridge's answers are kept (note_thirst, a record hook): what the last try
changed, what it found missing, so the next step and the Needs you say it.

A drink brought to a dwarf: DF's only job that carries drink to someone is
GiveWater (a bucket from a well or water zone, for a patient resting in
bed); no job brings booze to a dwarf, and DFHack can't make a hauling job
deliver to a unit. So no `drink_to` action: a dwarf with no way to drink
gets a way (gates, joins, unforbid) or water nearby (the well rules).

Each remedy for a dwarf is tried again after `thirst_retry_ticks` at the
soonest (memory.thirst_book). An emergency rule: no action limit, cooldown,
loop guard or strategist hold.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (EMERGENCY, LIMIT_EXEMPT, MULTI_PER_CYCLE, NO_COOLDOWN, STEER_PROTECTED, Proposal,
                          abs_tick, ask_player, player_rules)

__all__ = ["RULE", "REASONS", "thirst_rows", "thirst_journal", "_thirst_rule", "note_thirst"]

RULE = "thirst"
for _s in (EMERGENCY, NO_COOLDOWN, LIMIT_EXEMPT, STEER_PROTECTED, MULTI_PER_CYCLE):
    _s.add(RULE)

DEHYDRATED = 50000
YEAR = 403200
LABOR_ALL_TICKS = 12000     # (item5) a labour the bridge said everybody does: not asked again for 10 days
PRISONERS_LISTED = 20       # (fix149) the report's justice.prisoners holds at most this many
RELEASE_HOLD_S = 1800       # (fix149) a refused release not asked again for 30 real minutes ...
RELEASE_HOLD_TICKS = 1200   # ... and a game day, the longer
JOURNALED_KEEP = 500        # (0.105.51) thirst deaths remembered as journaled (ids), the newest kept

REASONS = {
    "insane": "insane: they don't drink",
    "mood": "in a strange mood: they drink once the artifact is done",
    "chained": "in chains: only water carried from a well reaches them",
    "jailed": "in the jail: only water carried from a well reaches them",
    "cell": "held in an AI cell (a killer's, a werebeast's moon cell) or the calm-down room",
    "stranded": "shut outside with no way in",
    "drinking": "on the way to a drink",
    "interrupted": "their Drink job dropped",
    "alert": "the alarm keeps them in a burrow with no drink nor well",
    "burrow": "their burrow holds no drink nor well",
    "forbidden": "the only drink they can reach is forbidden",
    "no_path": "no path from where they stand to drink or a well",
    "no_drink": "no drink nor well in the fort",
    "injured": "a patient: water is carried to them from a well",
    "cancelled": "their Drink job dropped",
    "unknown": "drink in reach, nothing seen in the way",
}
# reasons acted on from the first thirsty report (no wait for thirst_act_timer):
# nothing else will get them their drink
# (item19) stranded: its dig_way_in (from the act level, its own threshold) not held
# behind thirst_act_timer's other uses
ACT_EARLY = {"forbidden", "no_path", "alert", "stranded"}
GATE_ACTIONS = {"open_entrance", "unstick_gate", "dig_way_in", "open_gates", "free_gate_jobs"}


def thirst_rows(s: dict) -> list:
    return [r for r in _l(_d(s.get("thirst")).get("list"))
            if isinstance(r, dict) and isinstance(r.get("id"), int) and not isinstance(r.get("id"), bool)
            and r.get("reason") in REASONS]


# (0.105.113 item13) the rules whose refused labour ("everybody already does this") is booked
LABOR_ALL_RULES = (RULE, "care_feed")


def labor_all_done(memory, job: str, now: int) -> bool:
    """(0.105.113 item13) The bridge said lately (LABOR_ALL_TICKS) that `job`'s work
    detail is set to everybody: asking for more hands changes nothing (B, 24-25 Nov:
    care_feed proposed every cycle and was refused "everybody already does this
    (Orderlies set to everybody)")."""
    b = getattr(memory, "thirst_book", None) if memory is not None else None
    t = _d(_d(b).get("labor_all")).get(job)
    return isinstance(t, int) and not isinstance(t, bool) and 0 <= now - t < LABOR_ALL_TICKS


def _book(memory) -> dict:
    if memory is None:
        return {"acted": {}, "told": {}, "journaled": {}, "ladder": {}, "results": {}}
    b = getattr(memory, "thirst_book", None)
    if not isinstance(b, dict):
        b = {}
    for k in ("acted", "told", "journaled", "ladder", "results"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    try:
        memory.thirst_book = b
    except AttributeError:
        pass
    return b


def _prune(d: dict, now: int, span: int) -> None:
    for k in [k for k, t in d.items() if not isinstance(t, int) or not 0 <= now - t < span]:
        d.pop(k, None)


def _where(r: dict) -> str:
    if all(isinstance(r.get(k), int) for k in ("x", "y", "z")):
        return f"x{r['x']} y{r['y']} z{r['z']}"
    return "?"


def _cancel_words(c) -> str:
    c = _d(c)
    if not c.get("why"):
        return ""
    return f"last Drink dropped: \"{c['why']}\"" + (f" x{c['n']}" if isinstance(c.get("n"), int) and c["n"] > 1 else "")


def death_words(d: dict) -> str:
    bits = [f"{d.get('name') or 'a dwarf'} died of thirst at {_where(d)}"]
    if d.get("reason") in REASONS:
        bits.append(f"last reason: {d['reason']} ({REASONS[d['reason']]})")
    if d.get("cancel"):
        bits.append(f"last cancelled Drink: \"{d['cancel']}\"")
    if isinstance(d.get("timer"), int):
        bits.append(f"thirst {d['timer']} when last seen")
    return "; ".join(bits)


def thirst_journal(s: dict, memory) -> list[dict]:
    """Each death of thirst once, for the journal: {id, name, x, y, z,
    reason, cancel, timer, text}. Marks it in memory.thirst_book."""
    if memory is None:
        return []
    b = _book(memory)
    now = abs_tick(s)
    # (0.105.51) a death is journaled once for good: pruned after a year (or
    # on an older autosave's clock), A re-recorded unit 17408's thirst death
    # every summer y252-257 while the bridge still listed it. Only the oldest
    # past JOURNALED_KEEP ids are let go.
    jb = b["journaled"]
    if len(jb) > JOURNALED_KEEP:
        for k in sorted(jb, key=lambda k: jb[k] if isinstance(jb[k], int) else -1)[:len(jb) - JOURNALED_KEEP]:
            jb.pop(k, None)
    out = []
    for d in _l(_d(s.get("thirst")).get("deaths")):
        if not isinstance(d, dict) or not isinstance(d.get("id"), int):
            continue
        k = str(d["id"])
        if k in b["journaled"]:
            continue
        b["journaled"][k] = now
        out.append({k2: d.get(k2) for k2 in ("id", "name", "x", "y", "z", "reason", "cancel", "timer")}
                   | {"text": death_words(d)})
    return out


def _existing(proposals: list) -> dict:
    """What the other rules propose this cycle that a thirsty dwarf's remedy
    would duplicate."""
    ex = {"types": set(), "gate_acts": set(), "release_all": False, "release_ids": set(), "squad_attack": False, "way_in": []}
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        t = a.get("type")
        ex["types"].add(t)
        if t == "dig_way_in" and a.get("second") is not True:
            ex["way_in"].append(a)          # (item19) flagged thirsty for a stranded dwarf seriously thirsty
        if t in GATE_ACTIONS and not (t == "dig_way_in" and a.get("second") is True):
            ex["gate_acts"].add(t)             # (item19) the second way to the surface holds no one
        if t == "release_prisoners":
            if a.get("ids") is None:
                ex["release_all"] = True
            else:
                ex["release_ids"] |= {i for i in _l(a.get("ids")) if isinstance(i, int)}
        if p.rule == "squad_attack" or (t == "squad_orders" and a.get("kill")):
            ex["squad_attack"] = True
    return ex


# (R1 g2) the per-dwarf actions a ladder counts (a fort-wide one is counted for the dwarf it was asked for)
LADDER_ACTIONS = ("join_levels", "thirst_way", "thirst_patient", "thirst_probe")


WAY_PASSING = ("a danger is near", "a danger at", "nothing on it could be changed", "siege", "enem")     # refusals that pass
WAY_WORK_DAYS = 2        # (0.118) a way marked to dig: this long before it is asked for again


def _danger(error) -> bool:
    """(0.118) Refused for a danger or a siege: over one day, so no try is spent on it."""
    return any(w in str(error or "") for w in WAY_PASSING if w != "nothing on it could be changed")


def _last(b: dict, key: str) -> dict:
    return _d(_d(b.get("results")).get(key))


def _tries(lad: dict, atype: str) -> int:
    return int(_d(lad.get("n")).get(atype) or 0)


def _no_path_step(r: dict, cfg: dict, ex: dict, b: dict, lad: dict, now: int,
                  s: dict | None = None) -> tuple[dict | None, str, str | None]:
    """(R1 g2) no_path, one step: join_levels once (unless one lately joined
    nothing), then thirst_way a few times; then nothing more but Needs you.
    (X1, V8) neither while the gates are shut or the alarm is up for an enemy
    that can reach the dwarves (s: the state)."""
    uid = r["id"]
    # (X1, V8) never a level joined, a way dug, taken down or unlocked while the gates are shut
    # against an enemy or the alarm is up for one that can reach the dwarves
    # (the bridge refuses it too): said, and the player's once dehydrated
    st = s if isinstance(s, dict) else {}
    reach = int(_d(st.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0)
    armed = bool(_d(st.get("entrances")).get("armed"))
    if armed or (reach > 0 and st.get("civ_alert")):
        why = "the gates are shut against enemies" if armed else "the alarm is up for an enemy that can reach the dwarves"
        needs = None
        if int(r.get("timer") or 0) >= DEHYDRATED:
            needs = (f"{r.get('name') or 'a dwarf'} at {_where(r)} is dehydrated with no way to drink, and {why}: "
                     "the AI opens no way through the fort's defences now; bring drink to them or open a way yourself")
        return None, f"{why}: no way is opened till it is over", needs
    noop = b.get("join_noop")
    noop_recent = isinstance(noop, int) and 0 <= now - noop < int(cfg.get("g2_thirst_join_noop_days", 7)) * 1200
    if "join_levels" in ex["types"]:
        return None, "areas on one level are joined this cycle", None
    if "join_levels" in ex.get("shared", ()):
        return {"type": "join_levels"}, "join the areas of their level that meet only through the stairs", None
    joined = _d(b.get("acted")).get("join_levels:all")
    join_recent = isinstance(joined, int) and 0 <= now - joined < int(cfg.get("thirst_retry_ticks", 600))
    if (_tries(lad, "join_levels") < int(cfg.get("g2_thirst_join_tries", 1)) and not noop_recent
            and not join_recent):
        return {"type": "join_levels"}, "join the areas of their level that meet only through the stairs", None
    way_max = int(cfg.get("g2_thirst_way_tries", 3))
    last = _last(b, f"thirst_way:{uid}")
    why_join = ("the last join of the levels joined nothing" if noop_recent and not _tries(lad, "join_levels")
                else "joining the levels did not reach them")
    # (0.118) marked to dig or take down: the miners' time first, not another try spent every half day
    if (last.get("ok") is not False and any(w in str(last.get("did") or "") for w in ("dig", "marked", "walls"))
            and 0 <= now - int(last.get("tick") or 0) < WAY_WORK_DAYS * 1200):
        return None, f"the way to drink is being opened ({last['did']})", None
    # (0.118) what may be over tomorrow is tried again; "no way found" is the answer at once
    final = last.get("ok") is False and last.get("error") and not last.get("capped") and not any(w in last["error"] for w in WAY_PASSING)
    if _tries(lad, "thirst_way") >= way_max or final:
        err = last.get("error") or "each try changed nothing"
        return None, f"the AI could not open a way to drink ({err})", (
            f"{r.get('name') or 'a dwarf'} at {_where(r)} has no way to drink and the AI could not open one "
            f"({err}): dig or open a way to them, or bring drink or a well within their reach")
    needs = None
    if last.get("ok") is False and _danger(last.get("error")) and int(r.get("timer") or 0) >= DEHYDRATED:
        needs = (f"{r.get('name') or 'a dwarf'} at {_where(r)} is dehydrated with no way to drink, and none is opened while "
                 f"{last['error']}: bring drink to them or open a way yourself")
    words = (f"{why_join}: open the way to drink: the AI's own walls on it taken down, its locked doors unlocked, "
             "else the shortest dig through natural rock")
    if last.get("changed"):
        words += f" (the last try: {last.get('did') or 'changed the way'})"
    return {"type": "thirst_way", "unit_id": uid, "max_dig": int(cfg.get("g2_thirst_way_dig", 30))}, words, needs


def _patient_found(last: dict) -> str:
    """(item2) What the last thirst_patient answer found, in words: the
    GiveWater jobs for them, the hospital's buckets, the free carriers, what
    was missing (every field optional: an older bridge sends fewer)."""
    if not last:
        return ""
    bits = []
    gw, gw_all = last.get("give_water_for_them"), last.get("give_water_jobs")
    ft = gw if isinstance(gw, int) else gw_all
    if ft == 0:
        bits.append("no GiveWater job seen for them" + (f" ({gw_all} in the fort)" if isinstance(gw_all, int) and gw_all > 0
                                                        and isinstance(gw, int) else ""))
    elif isinstance(ft, int):
        bits.append(f"{ft} GiveWater job(s) for them")
    h = _d(last.get("hospital"))
    if isinstance(h.get("count_buckets"), int):
        des = h.get("desired_buckets")
        bits.append(f"hospital buckets {h['count_buckets']}/{des if isinstance(des, int) else '?'}")
    if isinstance(last.get("carriers_free"), int):
        bits.append(f"carriers free {last['carriers_free']}")
    elif isinstance(last.get("carriers"), int):
        bits.append(f"carriers {last['carriers']}")
    if isinstance(last.get("buckets_free"), int) and not h:
        bits.append(f"free buckets {last['buckets_free']}")
    what = {"carriers": "too few dwarves carry water", "buckets": "no free bucket",
            "water": "no well or water zone they can be brought water from"}
    bits += [what.get(m, m) for m in _l(last.get("missing")) if isinstance(m, str)]
    if last.get("can_stand") is False:
        bits.append("they can't stand")
    if last.get("in_bed") is False and last.get("resting") is not True:
        # (item5) DF waters only a patient resting in bed (B 24 Nov: 17182 on the floor, no GiveWater)
        bits.append("they lie outside a bed (DF brings water only to a patient resting in one)")
    if last.get("got_up"):
        bits.append("they got up from rest")
    elif last.get("get_up") and last.get("ok") is False:
        bits.append(f"getting them up failed: {last.get('error') or 'refused'}")
    return "; ".join(bits) or "nothing missing seen"


def _patient_step(r: dict, s: dict, cfg: dict, ex: dict, b: dict, lad: dict) -> tuple[dict | None, str, str | None]:
    """(R1 g2) a patient: thirst_patient (lifted out of the hospital burrow, the
    carrying counted) a few times; (item2) the tries spread over the thirst
    window (`g2_thirst_patient_step` of thirst between them: B's Uvash had his
    three in 2500 ticks, then nothing for 36000 till he died). When the last
    answer saw no GiveWater job for them, or once dehydrated, a patient resting
    who can stand is got up (get_up: their Rest ended, they walk to drink); once
    dehydrated the lift is asked again each retry while they live. Needs you
    only when the bridge says they can't stand (with what it found)."""
    uid, timer = r["id"], int(r.get("timer") or 0)
    last = _last(b, f"thirst_patient:{uid}")
    tries, tmax = _tries(lad, "thirst_patient"), int(cfg.get("g2_thirst_patient_tries", 3))
    getups, gmax = _tries(lad, "thirst_patient_get_up"), int(cfg.get("g2_thirst_getup_tries", 2))
    step = int(cfg.get("g2_thirst_patient_step", 6000))
    at = lad.get("patient_at")
    dehyd = timer >= DEHYDRATED
    gw = last.get("give_water_for_them")
    ft = gw if isinstance(gw, int) else last.get("give_water_jobs")
    no_gw = ft == 0
    getup_failed = bool(last.get("get_up")) and last.get("ok") is False
    cant = (last.get("can_stand") is False or r.get("can_stand") is False
            or (getup_failed and last.get("resting") is not False))
    can_get_up = (not cant and not getup_failed and last.get("resting") is True and getups < gmax)
    found = _patient_found(last)
    name = r.get("name") or "a patient"
    needs = None
    if cant and (dehyd or no_gw):
        needs = (f"{name} at {_where(r)} is {'dehydrated' if dehyd else 'thirsty'} in bed, can't stand to walk to a "
                 f"drink and the AI could not get water to them ({found}): a well or water zone the carriers reach, "
                 "a bucket, dwarves on the Orderlies work")
    from planner_patient_water import words as cheat_words      # (0.109.1) lying unconscious: no carrier can help
    cheat = cheat_words(s, cfg, uid)
    if cheat:
        return None, cheat, None
    tail = "; a well is placed this cycle" if "place_well" in ex["types"] else ""
    if (dehyd or no_gw) and can_get_up:
        why = "dehydrated" if dehyd else "no GiveWater job brings them water"
        return ({"type": "thirst_patient", "unit_id": uid, "get_up": True},
                f"{why} ({found}): end their rest so they walk to a drink, the hospital burrow lifted" + tail, needs)
    if dehyd:
        return ({"type": "thirst_patient", "unit_id": uid},
                "dehydrated: let them out of the AI hospital burrow again and count what carries water to them"
                + (f" (the last try found: {found})" if found else "") + tail, needs)
    due = not isinstance(at, int) or timer - at >= step or timer < at
    if tries < tmax and due:
        return ({"type": "thirst_patient", "unit_id": uid},
                "let them out of the AI hospital burrow and count what carries water to them (carriers, buckets, a "
                "well in reach)" + (f" (the last try found: {found})" if found else "") + tail, needs)
    if tries < tmax:
        return None, (f"next try once their thirst reaches {at + step} (the last try found: {found or 'nothing yet'}); "
                      "the well and supply rules go on"), needs
    return None, (f"tried {tries} times (the last found: {found or 'nothing'}); asked again once dehydrated; "
                  "the well and supply rules go on"), needs


def _probe_step(r: dict, cfg: dict, b: dict, lad: dict, now: int = 0, s: dict | None = None) -> tuple[dict | None, str, str | None]:
    """(R1 g2) "unknown": thirst_probe a few times, each finding said; (0.119 n5) then again
    every safety_held_thirst_probe_days, never given up, while planner_held_thirst ends what holds them
    and at the last sets the timer back. Needs you only where that is off or not in the report."""
    uid, timer = r["id"], int(r.get("timer") or 0)
    last = _last(b, f"thirst_probe:{uid}")
    found = "; ".join(str(x) for x in _l(last.get("findings"))[:4] if isinstance(x, str))
    if _tries(lad, "thirst_probe") >= int(cfg.get("g2_thirst_probe_tries", 3)):
        from planner_held_thirst import words as held_words      # (0.119 n5) fort A, 29 Dec: four died after the third look
        at, every = last.get("tick"), int(cfg.get("safety_held_thirst_probe_days", 5)) * 1200
        if not isinstance(at, int) or not 0 <= now - at < every:      # (its answer lost, or of a later day than the save loaded: due)
            return ({"type": "thirst_probe", "unit_id": uid},
                    "look again at what holds them" + (f" (last time: {found})" if found else ""), None)
        held = held_words(s if isinstance(s, dict) else {}, cfg, uid)
        if held:
            return None, held, None
        if timer >= DEHYDRATED:
            return None, f"looked into {_tries(lad, 'thirst_probe')} times" + (f" (found: {found})" if found else ""), (
                f"{r.get('name') or 'a dwarf'} at {_where(r)} is dehydrated with drink in reach and the AI found "
                f"nothing it can undo" + (f" ({found})" if found else "") + ": look at them in the game")
        return None, "looked into already" + (f" (found: {found})" if found else ""), None
    if timer < int(cfg.get("g2_thirst_probe_timer", 35000)):
        return None, "nothing seen in the way", None
    return ({"type": "thirst_probe", "unit_id": uid},
            "look at what holds them: their burrows, the alarm's, the AI's locked doors near, the drink forbidden "
            "or claimed" + (f" (last time: {found})" if found else ""), None)


def _remedy(r: dict, s: dict, cfg: dict, ex: dict, b: dict | None = None, lad: dict | None = None,
            now: int = 0) -> tuple[dict | None, str, str | None]:
    """(action or None, words, Needs you text or None) for one dwarf by its reason."""
    reason, uid = r["reason"], r["id"]
    timer = int(r.get("timer") or 0)
    b = b if b is not None else {"results": {}}
    lad = lad if lad is not None else {}
    act, words = _remedy_old(r, s, cfg, ex)
    if reason == "no_path" and sum(int(r.get(k) or 0) for k in ("drink_group", "wells_group", "water_group")) > 0:
        return _probe_step(r, cfg, b, lad, now, s)      # (0.118t) DF found no path to what lies in their own walk group: no way to open
    if reason == "no_path" and act is not None:
        return _no_path_step(r, cfg, ex, b, lad, now, s)
    if reason == "injured":
        return _patient_step(r, s, cfg, ex, b, lad)
    if reason in ("unknown", "cancelled"):      # (0.118t) a job dropped again and again was never looked into
        return _probe_step(r, cfg, b, lad, now, s)
    if reason == "stranded":
        got = _stranded_step(r, s, cfg, ex, lad)
        if got is not None:
            return got
    if (reason == "chained" and act is None and timer >= DEHYDRATED and not r.get("cell")
            and uid not in ex["release_ids"] and not ex["release_all"] and off_jail_list(s, r)):
        # (fix149) chained with no sentence: the AI can't unchain them
        return act, words, (f"{r.get('name') or 'a dwarf'} at {_where(r)} is dehydrated in chains with no sentence "
                            "running: the AI can't unchain them; free them from the chain in the game, or bring them "
                            "water")
    if reason in ("cell", "chained", "jailed") and r.get("cell") == "moon" and timer >= DEHYDRATED:
        # (X1, V5) the moon cell lets nobody out for thirst: the player's
        return act, words, (f"{r.get('name') or 'a werebeast'} at {_where(r)} is dehydrated in the AI's moon cell: "
                            "bring water to the cell, or let them out once the moon has waned")
    return act, words, None


def _stranded_step(r: dict, s: dict, cfg: dict, ex: dict, lad: dict) -> tuple | None:
    """(item19, C 5 Dec: Avuz died of thirst shut outside after way_in was refused 7
    times, "the nearer spots are within 6 tiles of the gate") From the act level
    (thirst_act_timer): a way in dug for them with the gate's 6 tiles relaxed
    (dig_way_in thirsty: the bridge allows a column 3 tiles from the gate). A way_in
    dig proposed this cycle gets the flag instead (one dig). Never while the gates are
    shut against enemies or enemies can reach the dwarves (the bridge refuses then
    too), nor for a gate of the AI's that the stranded rule opens, nor while a way in
    is being dug; no gate is opened or kept open by it. g2_thirst_wayin_tries tries,
    then the player's once dehydrated. None: the words as before (_remedy_old)."""
    timer = int(r.get("timer") or 0)
    if timer < int(cfg.get("thirst_act_timer", 35000)):
        return None
    name = r.get("name") or "a dwarf"
    if ex.get("way_in"):
        for a in ex["way_in"]:
            a["thirsty"] = True
        return None, ("a way in is dug for them this cycle, with the gate's 6 tiles relaxed for their thirst "
                      "(a column from 3 tiles of the gate allowed)"), None
    if ex.get("gate_acts"):
        return None
    # (0.118; B, 258: three digs asked for a captain up a tree) no stair can start from a tree, the water or a cavern: the tries
    # are kept for when they stand on the ground
    from planner_gates_open import off_ground, up_tree
    row = next((x for x in _l(_d(s.get("entrances")).get("stranded")) if _d(x).get("id") == r["id"]), {})
    if up_tree(row, cfg):
        return None, "up a tree: no way in helps them; the gates rules have the tree felled", None
    if off_ground(row, cfg) or _d(row).get("in_cavern"):
        return None
    st = _d(r.get("stranded"))
    if st.get("by_ai") and st.get("cause") in ("gate_shut", "lockdown"):
        return None                         # the AI's own gate: the stranded rule opens it
    reach = int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0)
    if reach > 0 or _d(s.get("entrances")).get("armed"):
        why = (f"{reach} enemy(ies) can reach the dwarves" if reach else "the gates are shut against enemies")
        needs = None
        if timer >= DEHYDRATED:
            needs = (f"{name} at {_where(r)} is dehydrated, shut outside, and {why}: the AI digs no new way in "
                     "now; bring drink to them or let them in yourself")
        return None, f"{why}: no way in is dug for them until that is over", needs
    if any(isinstance(p, dict) and p.get("kind") in ("way_in", "dig_way_in") and not _d(p.get("summary")).get("second")
           for p in _l(_d(s.get("projects")).get("open"))):
        return None, "a way in is being dug", None
    if not all(isinstance(r.get(k), int) and not isinstance(r.get(k), bool) for k in ("x", "y", "z")):
        return None
    tries = int(cfg.get("g2_thirst_wayin_tries", 3))
    if _tries(lad, "dig_way_in") >= tries:
        needs = None
        if timer >= DEHYDRATED:
            needs = (f"{name} at {_where(r)} is dehydrated and shut outside; the AI tried {tries} times to dig them "
                     "a way in (the gate's 6 tiles relaxed) and could not: dig or open a way in, or bring drink to "
                     "them")
        return None, f"the AI tried {tries} times to dig them a way in and could not", needs
    return ({"type": "dig_way_in", "x": r["x"], "y": r["y"], "z": r["z"], "thirsty": True},
            "dig them a way in from where they stand, the gate's 6 tiles relaxed for their thirst (a column from "
            "3 tiles of the gate allowed)", None)


def off_jail_list(s: dict, r: dict) -> bool:
    """(fix149) True only when the report read the jail list and this dwarf is not
    on it: not serving time (thirst's own `jailed`, the justice section's
    prisoners, read from DF's punishments like the bridge's release). Unknown
    (no list, or the list cut at 20): False, the release asked as before."""
    if r.get("jailed"):
        return False
    pr = _d(s.get("justice")).get("prisoners")
    if isinstance(pr, dict) and not pr:
        pr = []                              # an empty Lua table comes as {}
    if not isinstance(pr, list) or len(pr) >= PRISONERS_LISTED:
        return False
    return not any(isinstance(p, dict) and p.get("id") == r["id"] for p in pr)


def _chained_water(r: dict, s: dict, cfg: dict, ex: dict) -> tuple[dict | None, str]:
    """(fix149) Chained, no sentence running: the bridge can't let them go (it cuts
    only a sentence; DF's chain is not unassigned through DFHack here). The
    carried water is their way: buckets when the fort has none; the well rules
    keep a well usable. Dehydrated: the player's (_remedy)."""
    head = "chained with no sentence running (not on the jail list): the AI can't unchain them; "
    if (_d(s.get("supplies")).get("buckets") == 0 and "work_order" not in ex["types"]
            and not _queued(s, "wooden_bucket")):
        return ({"type": "work_order", "recipe": "wooden_bucket", "amount": int(cfg.get("g2_thirst_buckets", 3))},
                head + "no bucket to carry water to them: buckets made")
    return None, head + "only water carried from a well reaches them (the well rules keep one usable)"


def _remedy_old(r: dict, s: dict, cfg: dict, ex: dict) -> tuple[dict | None, str]:
    """(action or None, words) for one dwarf by its reason (before R1 g2)."""
    reason, uid = r["reason"], r["id"]
    timer = int(r.get("timer") or 0)
    if reason == "insane":
        from planner_insane import watered_kinds
        if r.get("insane") in watered_kinds(cfg) and cfg.get("insane_water", True):
            # (item7) DF lets no insane dwarf drink: the insane rule sets their thirst back (DFHack)
            return None, (f"{r.get('insane')}: DF lets no insane dwarf drink; the insane rule sets their thirst "
                          f"back to 0 directly through DFHack from {int(cfg.get('insane_water_thirst', 40000))} "
                          "(insane_water)")
        return None, (f"{r.get('insane') or 'insane'}: nothing makes them drink (the insane rule keeps the AI's "
                      "doors between them and deadly ground)")
    if reason == "mood":
        return None, f"a {r.get('mood') or 'strange'} mood: the mood rules bring its materials"
    if reason in ("chained", "jailed") and r.get("cell"):
        # (fix149) chained inside an AI holding cell (a killer's, a werebeast's): held
        # on purpose, never let go by the thirst rule (DF's "chained" comes first)
        return _remedy_old(dict(r, reason="cell"), s, cfg, ex)
    if reason in ("chained", "jailed"):
        if ex["release_all"] or uid in ex["release_ids"]:
            return None, "the prisoners' water rule lets them go this cycle"
        if uid in ex.get("release_held", ()):
            # (fix149) the bridge refused their release lately: not asked again in the hold
            return None, ("the bridge refused to let them go lately (no sentence of theirs to cut): only water "
                          "carried from a well reaches them")
        if reason == "chained" and off_jail_list(s, r):
            # (fix149, C 30 Nov) chained with no sentence running: the bridge's release
            # cuts only a sentence ("no citizen is serving time in the jail" ~21 an hour)
            return _chained_water(r, s, cfg, ex)
        # (fix148 X2) a sentence on its last day: the bridge's release cuts only longer
        # ones (to 1 day) and DF lets them go tomorrow; asked every cycle before
        from planner_society import prisoner_last_day
        if prisoner_last_day(s, uid):
            return None, "their sentence ends tomorrow: DF lets them go then"
        return {"type": "release_prisoners", "ids": [uid]}, "let them go before they die of thirst"
    if reason == "cell":
        # (X1, V5) any AI holding cell (a killer's, a werebeast's moon cell) or
        # the tantrum's calm-down room: held on purpose, no way opened out of it
        kind = r.get("cell")
        if kind == "calm":
            return None, ("the AI's calm-down room lets them out to drink" if timer < DEHYDRATED else
                          "the AI's calm-down room should have let them out to drink: look at it")
        if kind == "moon":
            return None, ("held in the AI's moon cell for the full moon: no way is opened out of it; it lets them "
                          "out when the moon wanes" if timer < DEHYDRATED else
                          "held in the AI's moon cell and dehydrated: bring them water, or let them out once the "
                          "moon has waned")
        return None, ("the AI's cell lets them out to drink" if timer < DEHYDRATED else
                      "the AI's cell should have let them out to drink: look at it")
    if reason == "stranded":
        st = _d(r.get("stranded"))
        if ex.get("gate_acts"):
            return None, "the gates rules open or dig their way in this cycle"
        why = f" ({st.get('cause')})" if st.get("cause") else ""
        return None, (f"the gates rules decide{why}: they open the gate, unstick it or dig a way in, and wait "
                      "only while an enemy is near")
    if reason == "interrupted":
        by = _d(r.get("cancel")).get("by") or "someone"
        if ex["squad_attack"]:
            return None, f"{by} interrupts them; a squad goes after the interrupter this cycle"
        return None, (f"{by} interrupts them; the threats rule sends a squad once DF names it by enough "
                      "dropped jobs")
    if reason == "alert":
        if s.get("civ_alert_shelter") == "ai":
            from planner_table import dry_alarm_at
            # (0.105.52) the shelter, redrawn over the whole fort, still holds no
            # drink (R3 15 Nov: B's 20 thirst deaths): a dehydrated dwarf gets the
            # AI's alarm lowered for half a day, not another dry redraw
            if ex.get("shelter_dry") and timer >= dry_alarm_at(s, cfg, DEHYDRATED):      # (0.112) sooner with nothing in reach
                if "civ_alert" in ex["types"]:
                    return None, "the alarm is changed this cycle"
                return ({"type": "civ_alert", "on": False, "why": "thirst"},
                        "the shelter holds no drink even over the whole fort: the AI's alarm comes down for half "
                        "a day so the thirsty can drink")
            if "refresh_shelter" in ex["types"]:
                return None, "the AI shelter is redrawn this cycle"
            return {"type": "refresh_shelter"}, "redraw the AI shelter over the fort as it is now (drink taken back in)"
        return None, "the alarm's burrow is the player's: DF lets them out once dehydrated"
    if reason == "burrow":
        if r.get("burrow_ai"):
            return None, "the AI's burrow lets the thirsty out at its own check"
        return None, "a player's burrow (left alone): DF lets them out once dehydrated"
    if reason == "forbidden":
        mx = int(cfg.get("thirst_unforbid_max", 10))
        n = r.get("forbidden_group")
        return ({"type": "thirst_unforbid", "unit_id": uid, "max": mx},
                f"let go the forbidden drink in their reach ({n} there), the nearest first")
    if reason == "no_path":
        if ex.get("gate_acts"):                      # (0.118t) not the second way up: it leads nobody to a drink
            return None, "the gates rules open or unstick a gate this cycle"
        if "join_levels" in ex["types"]:
            return None, "areas on one level are joined this cycle"
        return {"type": "join_levels"}, "join the areas of their level that meet only through the stairs"
    if reason == "no_drink":
        return None, "the drink and well rules come first (brewing is urgent, a well)"
    if reason == "injured":
        if "place_well" in ex["types"]:
            return None, "a well is placed this cycle"
        return None, "water is carried to them from a well (the well rules keep one usable)"
    if reason == "cancelled":
        return None, _cancel_words(r.get("cancel")) or "their Drink job dropped"
    if reason == "drinking":
        return None, "on a Drink job"
    return None, "nothing seen in the way"


def _queued(s: dict, recipe: str) -> bool:
    return any(isinstance(o, dict) and o.get("recipe") == recipe and int(o.get("amount_left") or 0) > 0
               for o in _l(s.get("orders")))


def _patient_support(s: dict, cfg: dict, proposals: list, b: dict, now: int, patients: list) -> list:
    """(R1 g2) The fort's part in getting water to thirsty patients, each at
    most once a cycle and once every thirst_retry_ticks (memory.thirst_book):
    the water-carrying labour when the last count found too few carriers,
    buckets when the fort has none, a chief medical dwarf when the office is
    empty, a diagnoser when nobody diagnoses. Returns the words said."""
    retry = int(cfg.get("thirst_retry_ticks", 600))
    said = []
    types = {(p.action.get("type"), p.action.get("job"), p.action.get("office"), p.action.get("recipe"))
             for p in proposals if isinstance(p.action, dict)}
    jobs = {t[1] for t in types if t[0] == "assign_labor"}
    offices = {t[2] for t in types if t[0] == "appoint"}
    recipes = {t[3] for t in types if t[0] == "work_order"}
    who = patients[0].get("name") or "a patient"
    n = len(patients)

    def offer(key: str, action: dict, why: str) -> None:
        last = b["acted"].get(key)
        if isinstance(last, int) and 0 <= now - last < retry:
            return
        b["acted"][key] = now
        proposals.append(Proposal(RULE, action, f"{n} patient(s) thirsty ({who} first): {why}", 0))
        said.append(why)

    # (item5) the last answers for these patients (fresh ones only)
    recs = [(r, _last(b, f"thirst_patient:{r.get('id')}")) for r in patients]
    recs = [(r, v) for r, v in recs if v and 0 <= now - int(v.get("tick") or 0) < 4 * retry]
    every = _d(b.get("labor_all"))

    def all_do(job: str) -> bool:
        # (item5) the bridge said the job's work detail is set to everybody: asking again changes nothing
        t = every.get(job)
        return isinstance(t, int) and 0 <= now - t < LABOR_ALL_TICKS

    short = [r for r, v in recs if isinstance(v.get("carriers"), int) and "carriers" in _l(v.get("missing"))]
    # (item5) every carrier busy and no GiveWater for them: more hands, as when too few
    busy = [r for r, v in recs if v.get("carriers_free") == 0 and v.get("give_water_for_them") == 0]
    if (short or busy) and "FEED_WATER_CIVILIANS" not in jobs and not all_do("FEED_WATER_CIVILIANS"):
        why = ("too few dwarves carry water to the bedridden" if short else
               "every dwarf who carries water to the bedridden is busy and none brings it to them")
        offer("assign_labor:FEED_WATER_CIVILIANS", {"type": "assign_labor", "job": "FEED_WATER_CIVILIANS", "count": 2},
              f"{why}: two more given the labour")
    # (item5) a patient who can't stand lying outside a bed gets no GiveWater (DF waters only one
    # resting in bed): the Recover wounded labour carries them to one
    # (0.118t) with sound legs too: a patient who is up is no patient here (lua is_up), so these lie
    floor = [r for r, v in recs if v.get("in_bed") is False and v.get("resting") is not True]
    rescue = _d(_d(s.get("threats")).get("rescue"))
    if (floor and "RECOVER_WOUNDED" not in jobs and rescue.get("mode") != "EverybodyDoesThis"
            and not all_do("RECOVER_WOUNDED")):
        offer("assign_labor:RECOVER_WOUNDED", {"type": "assign_labor", "job": "RECOVER_WOUNDED", "count": 2},
              f"{floor[0].get('name') or 'a patient'} lies outside a bed, and DF brings water only "
              "to a patient resting in bed: two more given the Recover wounded labour, to carry them to one")
    buckets = _d(s.get("supplies")).get("buckets")
    # (item5) no free bucket at the last count (all in jobs or forbidden) is as bad as none
    no_free = [r for r, v in recs if v.get("buckets_free") == 0 or "buckets" in _l(v.get("missing"))]
    if (buckets == 0 or no_free) and "wooden_bucket" not in recipes and not _queued(s, "wooden_bucket"):
        offer("work_order:wooden_bucket", {"type": "work_order", "recipe": "wooden_bucket",
                                           "amount": int(cfg.get("g2_thirst_buckets", 3))},
              "no bucket to carry water to them: buckets made" if buckets == 0 else
              "no free bucket to carry water to them: more buckets made")
    vacant = _l(_d(s.get("society")).get("vacant"))
    if "CHIEF_MEDICAL_DWARF" in vacant and "CHIEF_MEDICAL_DWARF" not in offices and player_rules(s)["appoint_nobles"]:
        offer("appoint:CHIEF_MEDICAL_DWARF", {"type": "appoint", "office": "CHIEF_MEDICAL_DWARF"},
              "nobody is chief medical dwarf: the best-suited appointed")
    diag = _d(s.get("infection")).get("diagnosers")
    if diag == 0 and "DIAGNOSE" not in jobs:
        offer("assign_labor:DIAGNOSE", {"type": "assign_labor", "job": "DIAGNOSE", "count": 1},
              "nobody outside the military diagnoses: the best civilian at it given the labour")
    return said


def note_thirst(p, r, memory, now: int) -> None:
    """(R1 g2) A record hook: what the bridge answered to the thirst rule's
    actions (and to any join_levels), kept for the next step and its words:
    {tick, ok, changed, did, error, missing, carriers, findings}."""
    a = p.action if isinstance(getattr(p, "action", None), dict) else {}
    t = a.get("type")
    if memory is None:
        return
    if t == "assign_labor" and getattr(p, "rule", None) in LABOR_ALL_RULES:
        # (item5) B 24 Nov: care_feed asked 33 times for a labour its work detail gave everybody
        # (0.105.113 item13) care_feed's own refusals booked too: it reads labor_all_done
        err = str(_d(r).get("error") or "")
        if _d(r).get("ok") is False and "everybody already" in err and isinstance(a.get("job"), str):
            b = _book(memory)
            b.setdefault("labor_all", {})
            if isinstance(b["labor_all"], dict):
                b["labor_all"][a["job"]] = now
        return
    if t == "release_prisoners" and getattr(p, "rule", None) == RULE:
        # (fix149, C 30 Nov) a refused release booked for its dwarf: held (_release_held)
        rec = _d(_d(_book(memory).get("release")).get(str((_l(a.get("ids")) or [None])[0])))
        if rec:
            if _d(r).get("ok") is False:
                rec["refused"] = str(_d(r).get("error") or "refused")[:120]
            elif _d(r).get("ok") is True:
                rec.pop("refused", None)
        return
    if t not in LADDER_ACTIONS:
        return
    r = r if isinstance(r, dict) else {}
    b = _book(memory)
    if t == "join_levels":
        changed = bool(r.get("joined") or r.get("widened"))
        if not changed and r.get("ok") is not False:
            b["join_noop"] = now
        if getattr(p, "rule", None) != RULE:
            return
    did = []
    for k, w in (("removed", "the AI's walls taken down"), ("unlocked", "doors unlocked"), ("dug", "tiles marked to dig"),
                 ("pending", "tiles already marked"), ("acted", "undone"), ("lifted", "out of the hospital burrow"),
                 ("got_up", "got up from rest")):
        v = r.get(k)
        if v is True or (isinstance(v, int) and not isinstance(v, bool) and v > 0):
            did.append(w if v is True else f"{v} {w}")
    if t == "join_levels":
        changed = bool(r.get("joined") or r.get("widened"))
    else:
        changed = bool(did)
    old = _d(b["results"].get(f"{t}:{a.get('unit_id')}"))
    key = f"{t}:{a.get('unit_id') if a.get('unit_id') is not None else 'all'}"
    b["results"][key] = {"tick": now, "ok": r.get("ok"), "changed": changed, "did": ", ".join(did) or None,
                         "error": str(r.get("error") or "")[:200] or None, "capped": r.get("capped") is True or None,
                         "missing": [m for m in _l(r.get("missing")) if isinstance(m, str)][:4] or None,
                         "carriers": r.get("carriers") if isinstance(r.get("carriers"), int) else None,
                         "findings": [str(f)[:120] for f in _l(r.get("findings"))[:6]] or None}
    if t == "thirst_way" and r.get("ok") is False and _danger(r.get("error")):
        n = _d(_d(_d(b.get("ladder")).get(str(a.get("unit_id")))).get("n"))
        if n.get(t):
            n[t] -= 1
    if t == "thirst_patient":
        # (item2) what the bridge saw of the patient (every field optional: an older bridge sends none)
        rec = b["results"][key]
        rec["get_up"] = bool(a.get("get_up"))
        for k in ("resting", "can_stand", "in_bed", "got_up"):
            if isinstance(r.get(k), bool):
                rec[k] = r[k]
        for k in ("give_water_jobs", "give_water_for_them", "carriers_free", "buckets_free"):
            if isinstance(r.get(k), int) and not isinstance(r.get(k), bool):
                rec[k] = r[k]
        h = _d(r.get("hospital"))
        if a.get("get_up") and r.get("ok") is False and "carriers" not in r:
            # (0.118) refused before anything was counted: the last count of carriers and buckets stands
            rec.update({k: old[k] for k in ("missing", "carriers", "carriers_free", "buckets_free") if old.get(k) is not None})
        hosp = {k: h[k] for k in ("id", "count_buckets", "desired_buckets")
                if isinstance(h.get(k), int) and not isinstance(h.get(k), bool)}
        if hosp:
            rec["hospital"] = hosp


def _wall(s: dict) -> float:
    from planner_switch import wall_now
    return wall_now(s)


def _release_held(b: dict, s: dict, now: int) -> set:
    """(fix149) The dwarves whose release the bridge refused lately: held
    RELEASE_HOLD_S real seconds and RELEASE_HOLD_TICKS, the longer (a game day
    passes in 15-40 real seconds). Records past both are let go."""
    rel = b.get("release")
    if not isinstance(rel, dict):
        return set()
    from real_hold import hold_s
    release_s = hold_s(RELEASE_HOLD_S, s, days=3)     # (0.107.2) thirst kills in days
    wall, held = _wall(s), set()
    for k in list(rel):
        v = _d(rel.get(k))
        w, tk = v.get("wall"), v.get("tick")
        in_wall = isinstance(w, (int, float)) and not isinstance(w, bool) \
            and release_s.on(w, wall, now - tk if isinstance(tk, int) and not isinstance(tk, bool) else None)
        in_game = isinstance(tk, int) and not isinstance(tk, bool) and 0 <= now - tk < RELEASE_HOLD_TICKS
        if not (in_wall or in_game):
            rel.pop(k, None)
        elif v.get("refused"):
            try:
                held.add(int(k))
            except ValueError:
                pass
    return held


def _thirst_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """One note a thirsty dwarf (the thirstiest first, `thirst_notes_max`)
    with the reason and the remedy; a remedy action where one exists and no
    other rule acts on it this cycle; each death of thirst told once."""
    t = _d(s.get("thirst"))
    if not t:
        return
    now = abs_tick(s)
    b = _book(memory)
    _prune(b["acted"], now, max(int(cfg.get("thirst_retry_ticks", 600)), 1) * 4)
    # (0.119) told once for good, as the journal's: pruned after a year, two dead of 255 were told dead again in 257 and in 258
    for k in sorted(b["told"], key=lambda k: b["told"][k] if isinstance(b["told"][k], int) else -1)[:max(0, len(b["told"]) - JOURNALED_KEEP)]:
        b["told"].pop(k)
    if isinstance(b.get("labor_all"), dict):
        _prune(b["labor_all"], now, YEAR)       # (item5) the work details set to everybody, as last told
    for d in _l(t.get("deaths")):
        if isinstance(d, dict) and isinstance(d.get("id"), int) and str(d["id"]) not in b["told"]:
            b["told"][str(d["id"])] = now
            notes.append(death_words(d))
    rows = sorted(thirst_rows(s), key=lambda r: -int(r.get("timer") or 0))
    # (R1 g2) a dwarf no longer thirsty (drank, or gone) starts afresh next time
    here = {str(r["id"]) for r in rows}
    for k in [k for k in b["ladder"] if k not in here]:
        b["ladder"].pop(k, None)
        b["results"].pop(f"thirst_way:{k}", None)      # (0.118) an old refusal is no answer to the next thirst
    for k in [k for k, v in b["results"].items()
              if not isinstance(_d(v).get("tick"), int) or not 0 <= now - _d(v)["tick"] < YEAR]:
        b["results"].pop(k, None)
    if not rows:
        return
    note_at = int(cfg.get("thirst_note_timer", 25000))
    act_at = int(cfg.get("thirst_act_timer", 35000))
    retry = int(cfg.get("thirst_retry_ticks", 600))
    acts_max = int(cfg.get("thirst_actions_max", 6))
    notes_max = int(cfg.get("thirst_notes_max", 8))
    ex = _existing(proposals)
    ex["release_held"] = _release_held(b, s, now)
    ex["shelter_dry"] = bool(_d(getattr(memory, "shelter_supply", None)).get("dry")) if memory is not None else False
    acts, said, rest = 0, 0, {}
    patients: list = []
    shared = set()          # actions for the whole fort (refresh_shelter, join_levels): once a cycle
    ex["shared"] = shared
    for r in rows:
        timer = int(r.get("timer") or 0)
        reason = r["reason"]
        if timer < note_at:
            continue
        quiet = reason in ("drinking", "unknown", "cancelled") and timer < DEHYDRATED
        lad = b["ladder"].setdefault(str(r["id"]), {"since": now, "n": {}})
        if not isinstance(lad.get("n"), dict):
            lad["n"] = {}
        action, words, needs_you = _remedy(r, s, cfg, ex, b, lad, now)
        if reason == "injured" and timer >= act_at:
            patients.append(r)
        proposed = False
        if action is not None and (timer >= act_at or reason in ACT_EARLY) and acts < acts_max:
            # (0.118) the alarm lowered or a bucket ordered for one is for all (six of the same took every place)
            whole = action["type"] in ("refresh_shelter", "join_levels", "civ_alert", "work_order")
            key = f"{action['type']}:{'all' if whole else r['id']}"
            last = b["acted"].get(key)
            if whole and action["type"] in shared:
                words = "the fort-wide remedy is proposed this cycle"
                if action["type"] in LADDER_ACTIONS:      # (R1 g2) asked for them too: counted
                    lad["n"][action["type"]] = int(lad["n"].get(action["type"]) or 0) + 1
            elif isinstance(last, int) and 0 <= now - last < retry:
                words = f"{words} (tried {max(1, (now - last) // 50)} hour(s) ago; again after {retry // 50})"
            else:
                level = "dehydrated" if timer >= DEHYDRATED else "thirsty"
                proposals.append(Proposal(RULE, action, f"{r.get('name') or 'a dwarf'} is {level} ({timer}): "
                                          f"{REASONS[reason]}: {words}", 0))
                b["acted"][key] = now
                acts += 1
                proposed = True
                if action["type"] in LADDER_ACTIONS or action["type"] == "dig_way_in":
                    # (item2) a patient got up is counted apart from the plain lift
                    n_key = "thirst_patient_get_up" if action.get("get_up") else action["type"]
                    lad["n"][n_key] = int(lad["n"].get(n_key) or 0) + 1
                if action["type"] == "thirst_patient":
                    lad["patient_at"] = timer            # (item2) the next try only after the thirst rose a step
                if whole:
                    shared.add(action["type"])
                if action["type"] == "release_prisoners":
                    ex["release_ids"].add(r["id"])
                    # (fix149) asked: a refusal (note_thirst) holds it in real time
                    rel = b.setdefault("release", {})
                    if isinstance(rel, dict):
                        rel[str(r["id"])] = {"tick": now, "wall": _wall(s)}
        if needs_you and timer >= act_at:
            # (R1 g2) every remedy tried: the player's, said each cycle while it holds
            ask_player(notes, needs_you)
            continue
        if quiet and not proposed:
            continue
        if said >= notes_max:
            rest[reason] = rest.get(reason, 0) + 1
            continue
        said += 1
        bits = [f"{r.get('name') or 'a dwarf'} thirsty ({timer}{', dehydrated' if timer >= DEHYDRATED else ''}) "
                f"at {_where(r)}: {REASONS[reason]}"]
        cw = _cancel_words(r.get("cancel"))
        if cw and cw not in words:
            bits.append(cw)
        bits.append(("proposed: " if proposed else "") + words)
        notes.append("; ".join(bits))
    if rest:
        notes.append(f"{sum(rest.values())} more thirsty: " + ", ".join(f"{k} {v}" for k, v in sorted(rest.items())))
    if patients:
        for w in _patient_support(s, cfg, proposals, b, now, patients):
            notes.append(f"thirsty patients: proposed: {w}")
