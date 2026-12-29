"""(item4) The civilian alarm kept from flapping.

One run (13 Nov) raised the alarm 153 times in C, 121 in F, 41 in B: a fire
9-14 tiles from a dwarf (122 of C's), a forgotten beast in the caverns while
a fisherdwarf was down there (110 of F's), an evil cloud on the surface, DF's
record of an intruder nobody had seen. Each was lifted three cycles later
("no threat has been able to reach the dwarves for 3 cycles and 3+ days":
the rule that lowers it counts enemies only, and fire or a beast far below
is none) and raised again minutes later. Every raise sent everyone into the
shelter, stopped the work and drew the shelter burrow again.

The governor runs once after every alarm rule (plan()), on the proposals:

  * a minimum time on: an alarm the AI raised stays up `alarm_min_on_ticks`
    (half a game day) before any of the AI's own rules may lower it;
  * a cooldown for the same cause: after the AI lowered an alarm raised for
    fire, a gas cloud, a cavern beast (each beast its own), an unseen
    intruder or evil weather, that cause doesn't raise it again for
    `alarm_cause_cooldown_ticks` (two game days);
  * a cap a game month: those causes raise it `alarm_month_cap` times a game
    month at most (counted when the alarm actually went up);
  * never for a real danger: enemies that can reach the dwarves (a siege),
    the walking dead, a necromancer siege, a berserk dwarf, a great beast on
    the surface, spilt magma, anything it doesn't know: always raised,
    whatever the counts (they are still counted). Nothing waits for the
    player: what is held back is said in the notes, and the danger's own
    answers (the fire guard, the cavern seal, the gates, the squads) go on.

(0.105.47) Caution sets the cooldown, the cap and which causes count (an
unseen lone intruder sounds nothing below `alarm_intruder_caution`), and how
near fire and clouds sound it: brain/alarm_caution.py. At Caution 0 the
numbers above are as they were.

Evil weather keeps the civilians in without the alarm (planner_weather: the
`weather_burrow` action); fire sounds it only this close (`fire_alarm_near`)
and is held while within `hazard_near` (planner_military.hazard_alert).
"""

from __future__ import annotations

from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick
import planner_switch  # noqa: F401,E402  (F2a) its config keys into PLANNER_CONFIG at import
from planner_lurkers import on as lurkers_on  # noqa: E402  (0.111)
import planner_alarm_held as held_off  # noqa: E402  (0.109.1) enemies held off outside, or far

__all__ = ["ALARM_CONFIG", "alarm_cause", "govern_alarm", "note_alarm_change", "GOVERNED", "REACH_CAP_WHY",
           "reach_near", "reach_never_capped", "reach_alarm_over", "reach_raise_held", "SNATCH_CAP_WHY", "snatch_alarm",
           "reach_gates_lift"]

ALARM_CONFIG = {
    "alarm_min_on_ticks": TICKS_PER_DAY // 2,       # an AI alarm stays up this long before the AI lowers it
    "alarm_cause_cooldown_ticks": 2 * TICKS_PER_DAY,  # the same cause doesn't raise it again this soon after
    "alarm_month_cap": 4,                           # governed raises a game month at most
    "fire_alarm_near": 8,                           # fire this close (tiles; levels count 3) sounds the alarm
    # (0.105.48, K16) a snatcher inside or in reach: the alarm (the children in) this long at most
    "snatcher_alert_ticks": TICKS_PER_DAY // 2,
    # (0.105.48, K16) after the reach alarm's cap: the gates open again when no enemy is this close to one
    "reach_gate_clear_tiles": 60,
    # (fix148 S1) lowering slow, raising fast: an alarm the AI raised comes down no
    # sooner than this many REAL seconds after (a game day passes in ~25 s)
    "alarm_off_hold_s": 600,
    # (fix148 S1) a cavern beast doesn't raise it again this many real seconds after
    # the AI lowered it for the same beast (beside the game-tick cooldown: both)
    "alarm_cavern_cooldown_s": 900,
    # (fix149) an alarm raised for a cavern beast and the citizens in its cavern
    # comes down only once the beast is gone, or nobody has been in its cavern
    # this many REAL seconds (one stepping out and back doesn't end it)
    "alarm_cavern_clear_s": 300,
    # (fix149) and held so at most max(cavern_alarm_max_days game days, this many
    # REAL seconds) from the cause's first raise: then the all clear may lower it
    "alarm_cavern_max_s": 3600,
    # (item15) after the AI lowered the alarm, enemies in reach raise it again
    # no sooner than this many game ticks AND real seconds after (both must
    # pass), unless one is a real emergency (reach_near: within
    # reach_alarm_near_tiles of a dwarf or inside; reach_never_capped: a great
    # danger, a building destroyer, one within near_threat_tiles). B (5 Dec):
    # up and down 4 times an hour, each raise for one far enemy
    "alarm_rehold_ticks": 2 * TICKS_PER_DAY,
    "alarm_rehold_s": 1800,
    # (0.107.2) a siege party in reach: this many armed invaders that can walk to the dwarves are
    # no far lone enemy the alarm's cap (reach_alarm_max_days, 3) is for. 0: off
    "reach_alarm_siege_min": 8,
    "reach_alarm_siege_days": 56,       # ...the alarm stays up for them this long at most
    # (inbox2) with enemies still in reach it comes down only once none has been near (what
    # raises it again at once) for this long, twice and four times as long once it has gone up
    # again within a month of coming down: one that wandered in and out had it down and up
    # six times in 72 game days. At most this long after it went up, never with the shelter dry
    "alarm_near_quiet_on": True,
    "alarm_near_quiet_ticks": 5 * TICKS_PER_DAY,
    "alarm_near_quiet_most_ticks": 28 * TICKS_PER_DAY,
    "alarm_near_quiet_food": 1,         # ...nor with less food than this a dwarf (a season's meals are two)
}
PLANNER_CONFIG.update({k: v for k, v in ALARM_CONFIG.items() if k not in PLANNER_CONFIG})

TICKS_PER_MONTH = 28 * TICKS_PER_DAY
GOVERNED = ("fire", "cloud", "cavern", "intruder", "weather")
FACTS_WHY = "every enemy it was up for is gone"      # (0.106) features/f_alarm.facts_over's lowering
ON = {"type": "civ_alert", "on": True}
OFF = {"type": "civ_alert", "on": False}


from util import conf_get as _c  # noqa: E402  (r6 c2) was a copy here


from util import is_int as _int  # noqa: E402  (r6 c2) was a copy here
from util import is_num as _num  # noqa: E402
from planner_switch import wall_now, enemy_within  # noqa: E402  (fix148 S1)
from real_hold import hold_s, switch_hold_s  # noqa: E402  (0.107.2)


def alarm_cause(reason: str) -> tuple[str, str]:
    """(cause, key) of an alarm raise from its reason. The key is what the
    cooldown is kept by: each cavern beast its own."""
    r = str(reason or "")
    if "threat(s) can reach the dwarves" in r:
        return "reach", "reach"
    if "snatcher" in r and "among the dwarves" in r:
        return "snatcher", "snatcher"
    if r.startswith("DF reports"):
        return "intruder", "intruder"
    if r.startswith("fire ") and "tiles from the dwarves" in r:
        return "fire", "fire"
    if r.startswith("a cloud (gas or vapour)"):
        return "cloud", "cloud"
    if "citizen(s) are in the caverns" in r:
        who = r.split(" is about", 1)[0].strip()[:60]
        return "cavern", "cavern:" + who
    if "evil cloud" in r or "evil rain" in r or "blood rain" in r:
        return "weather", "weather"
    return "other", r[:40]


def _gov(memory) -> dict:
    g = getattr(memory, "alarm_gov", None)
    return g if isinstance(g, dict) else {}


def _month_count(g: dict, now: int) -> int:
    m = g.get("month")
    if isinstance(m, dict) and m.get("m") == now // TICKS_PER_MONTH and _int(m.get("n")):
        return m["n"]
    return 0


def govern_alarm(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """Hold back an AI lowering inside the minimum time on, and a raise for a
    governed cause inside its cooldown or past the month's cap (in place)."""
    if memory is None:
        return
    now = abs_tick(s)
    if not _int(now):
        return
    alert_on = s.get("civ_alert") is True
    _held_rules(s, memory, cfg, proposals)
    g = _gov(memory)
    on = g.get("on") if isinstance(g.get("on"), dict) else {}
    # 0. (0.106) every enemy it was raised for dead, caged or gone, and no other danger: down
    facts = _facts_off(s, memory, cfg, proposals, notes, alert_on)
    # 1. the minimum time on
    offs = [p for p in proposals if p.action == OFF]
    if offs and alert_on and getattr(memory, "ai_alert_raised", False) and _int(on.get("tick")):
        age = now - on["tick"]
        least = _c(cfg, "alarm_min_on_ticks")
        if 0 <= age < least:
            proposals[:] = [p for p in proposals if p not in offs]
            notes.append(f"the alarm stays up a while yet: raised {age // 50} game hour(s) ago "
                         f"({str(on.get('why') or on.get('cause') or '')[:80]}), held {least // 50} at least "
                         f"(it would have come down: {offs[0].reason[:80]})")
    _near_quiet(s, memory, cfg, proposals, notes, alert_on, now)
    # 2. raises for a governed cause: the cooldown and the month's cap
    ons = [p for p in proposals if p.action == ON]
    if ons and not alert_on:
        _govern_raises(s, memory, cfg, proposals, notes, g, now, ons)
    # 2b. (fix149) a lower whose reason doesn't cover the raise's cause waits for that cause to end
    _cause_holds(s, memory, cfg, proposals, notes, alert_on)
    _watch_first(s, memory, cfg, proposals)
    # 3. (F2a) the planner's one Switch: the alarm flips at most once a hold
    _alarm_switch(s, memory, cfg, proposals, notes, alert_on, facts)


def _foe_ids(memory) -> list:
    """Whom features/f_alarm watches for the alarm that is up."""
    from digest import _d
    up = _d(_d(_d(getattr(memory, "ext", None)).get("alarm")).get("up"))
    return [int(k) for k in _d(up.get("foes")) if str(k).isdigit()]


def _watch_stands(s: dict) -> bool:
    return isinstance(s.get("alarm_foes"), dict) and bool(s["alarm_foes"].get("held"))


def _watch_first(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.119 n5) Whatever lowers the alarm: the game's own watch over the ways in stands, and says so, before it."""
    g, off = getattr(memory, "alarm_gov", None), any(p.action == OFF for p in proposals)
    if isinstance(g, dict) and s.get("civ_alert") is True:
        g.pop("watched", None)
    if not off:
        return
    from planner_core import Proposal
    from planner_alarm_walled import arm_first
    may, w = arm_first(s, memory, cfg, _foe_ids(memory))
    if not may:
        proposals[:] = [p for p in proposals if p.action != OFF]
    elif not w and _watch_stands(s) and isinstance(g, dict):
        g["watched"] = True                          # (kept while it is down, whatever brought it down)
    if w:
        proposals[:] = [p for p in proposals if p.action.get("type") != "alarm_watch"]
        proposals.append(Proposal("alarm_watch", {"type": "alarm_watch", **w}, "the game's own watch over the ways in, before the alarm comes down", 0))


def _held_rules(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.109.1) planner_alarm_held: down with every enemy held off; up before the squads' sortie."""
    from planner_core import Proposal
    from planner_alarm_walled import raise_for_squads, raise_for_way
    way = raise_for_way(s, memory, cfg)              # (0.119 n5) first: no other word on the alarm may stand before this one
    if way:
        proposals[:] = [p for p in proposals if p.action != OFF]
        proposals.append(Proposal("threat_alert", dict(ON), way, 0))
        return
    if any(p.action in (ON, OFF) for p in proposals):
        return
    down = held_off.held_over(s, memory, cfg)
    from planner_siegecraft import alarm_up          # (0.112)
    from planner_lastout import alarm_why           # (0.119)
    from planner_beast_gate import alarm_why as beast_why
    up = alarm_why(s, memory, cfg) or beast_why(s, memory, cfg) or raise_for_squads(s, memory, cfg) or held_off.sortie_raise(s, memory, cfg) or held_off.out_raise(s, memory, cfg) or alarm_up(s, memory, cfg)
    if down or up:
        proposals.append(Proposal("threat_alert", dict(OFF if down else ON), down or up, 0))


def _near_quiet(s: dict, memory, cfg: dict, proposals: list, notes: list, alert_on: bool, now: int) -> None:
    """(inbox2) The two lowerings with enemies still in reach (the cap, the few ordinary
    ones) looked at this cycle alone: none near now. But one near raises it again at once,
    past every hold (_rehold), so an enemy that comes and goes had the alarm down and up
    every 10-12 game days. They wait until none has been near for `alarm_near_quiet_ticks`.
    Near is what each would be raised again for: the few within few_alert_near_tiles."""
    g = _gov(memory)
    on = g.get("on") if isinstance(g.get("on"), dict) else {}
    if not alert_on or not _c(cfg, "alarm_near_quiet_on") or not getattr(memory, "ai_alert_raised", False) \
            or not _int(on.get("tick")):
        return
    ids = _reach_ids(s, cfg)
    from planner_core_fort import ALL_FOOD, food_per_dwarf
    from planner_gates_lockdown import few_near
    seen = {"few": bool(ids) and few_near(s, cfg, ids),
            "near": bool(ids) and bool(reach_near(s, cfg, ids) or reach_never_capped(s, cfg, ids))}
    if any(seen.values()):
        on = dict(on, **{f"{k}_at": now for k, v in seen.items() if v})
        memory.alarm_gov = dict(g, on=on)
    offs = [p for p in proposals if p.action == OFF
            and (str(p.reason).startswith(REACH_CAP_WHY) or FEW_WHY in str(p.reason))]
    if not offs or not 0 <= now - on["tick"] < _c(cfg, "alarm_near_quiet_most_ticks"):
        return
    st, sup = s.get("stocks"), getattr(memory, "shelter_supply", None)
    if (isinstance(st, dict) and st.get("drink") == 0) or (isinstance(sup, dict) and any(
            sup.get(k) for k in ("no_water", "drink_short", "dry", "water_short", "no_food"))):
        return                                      # shut in with nothing to drink is no safety
    if isinstance(st, dict) and any(k in st for k in ALL_FOOD) and food_per_dwarf(s) < _c(cfg, "alarm_near_quiet_food"):
        return                                      # (review) nor with the food out: no fishing, gathering or hunting under it
    least = _c(cfg, "alarm_near_quiet_ticks") * 2 ** min(on.get("back") or 0, 2)
    last = on.get("few_at" if FEW_WHY in str(offs[0].reason) else "near_at")
    if not _int(last) or not 0 <= now - last < least:
        return
    proposals[:] = [p for p in proposals if p not in offs]
    notes.append(f"the alarm stays up: an enemy still in reach was near the dwarves {(now - last) // 50} game "
                 f"hour(s) ago (it comes down {least // TICKS_PER_DAY} days after the last time, "
                 f"{_c(cfg, 'alarm_near_quiet_most_ticks') // TICKS_PER_DAY} days after it went up at most)")


def _facts_off(s: dict, memory, cfg: dict, proposals: list, notes: list, alert_on: bool):
    """(0.106) True when the alarm's own enemies are known to be gone and
    nothing else threatens (features/f_alarm.facts_over): the lowering is
    proposed if no rule did, and waits only `alarm_facts_hold_s`. A raise
    wanted this cycle is another danger. Else why they aren't known to be
    gone, for the hold's note ("": nothing to say). 5 Dec: 28-52 game days of alarm
    after an enemy dead on the first."""
    if not alert_on or any(p.action == ON for p in proposals):
        return ""
    from feature_part import call
    over, why = call("alarm", "facts_over", (False, ""), s, memory, cfg)
    offs = [p for p in proposals if p.action == OFF]
    if not over:
        return why if offs else ""
    if offs:
        offs[0].reason = why + ": the alarm comes down"
    else:
        from planner_core import Proposal
        proposals.append(Proposal("threat_alert", dict(OFF), why + ": the alarm comes down", 0))
    return True


def _alarm_switch(s: dict, memory, cfg: dict, proposals: list, notes: list, alert_on: bool,
                  facts=False) -> None:
    """(F2a) The alarm on the planner's one Switch (planner_switch), looked at
    every cycle: up or down at most once a hold (real seconds and planner
    cycles; the minimum time on above is game ticks, and a game day now
    passes in about a cycle). A raise for a cause outside GOVERNED (a
    snatcher, the walking dead...) is the emergency: at once. The thirst's
    lowering (its own action) is not governed here.

    (fix148 S1) Lowering slow, raising fast. C (29 Nov): raised 23:08 for a
    cavern beast, lowered 23:10:12 (all clear), raised 23:10:36 ("1 threat
    can reach", an emergency), lowered 23:13, raised 23:16. Now an AI alarm
    comes down no sooner than `alarm_off_hold_s` real seconds after it went
    up; a raise waits only the Switch's short hold; and enemies in reach are
    the emergency only with one within `switch_emergency_tiles` of a dwarf
    (that one always raises it at once, past any hold)."""
    from planner_switch import Switch
    ons = [p for p in proposals if p.action == ON]
    offs = [p for p in proposals if p.action == OFF]
    signal = True if ons else False if offs else None
    near = enemy_within(s, _c(cfg, "switch_emergency_tiles"))
    urgent = any((near if alarm_cause(p.reason)[0] == "reach" else alarm_cause(p.reason)[0] not in GOVERNED)
                 for p in ons)
    from planner_alarm_walled import WAY_WHY
    urgent = urgent or any(WAY_WHY in str(p.reason) for p in ons)      # (0.119 n5) a beast at a hatch it breaks
    if ons and not urgent:
        from feature_part import call
        urgent = bool(call("alarm", "new_great", "", s, memory, cfg)        # (0.107.3)
                      or call("alarm", "new_band", 0, s, memory, cfg))      # (0.109)
    # (0.106) its enemies known to be gone: the short hold
    # (0.109.1) and for one held off, or capped with none near since it went up: both come back only
    # for one that gets near or a new one (reach_raise_held), so the long hold has nothing to stop
    short = facts is True or bool(offs) and (str(offs[0].reason).startswith(held_off.HELD_WHY) or (
        _c(cfg, "alarm_far_on") and str(offs[0].reason).startswith(REACH_CAP_WHY) and not _int(
            (_gov(memory).get("on") or {}).get("near_at")))) \
        or bool(offs) and str(offs[0].reason).startswith(SNATCH_CAP_WHY) and lurkers_on(cfg, "thief")      # (0.111)
    off_s = _facts_hold(cfg, memory if facts is True else None) if short else switch_hold_s(_c(cfg, "alarm_off_hold_s"), s, cfg)
    sw = Switch(memory, "alarm", cfg=cfg, hold_s=off_s if signal is False else None)
    sw.decide(signal, s, observed=alert_on, emergency=True if urgent else None)
    if signal is None or signal == alert_on:
        return
    if signal and not alert_on and not sw.held:
        why = _rehold(s, memory, cfg, sw, ons)
        if why:
            proposals[:] = [p for p in proposals if p not in ons]
            notes.append(why)
            return
    if not sw.held:
        sw.expect(None, ON if signal else OFF)          # record() books the flip that went
        return
    gone = ons if signal else offs
    proposals[:] = [p for p in proposals if p not in gone]
    notes.append(f"the alarm stays {'down' if alert_on is False else 'up'} a while yet: it changed a moment ago "
                 f"({sw.held_words()}); it would have gone {'up' if signal else 'down'}: {gone[0].reason[:80]}"
                 + (f"; not known to be over: {facts[:80]}" if isinstance(facts, str) and facts else ""))


def _facts_hold(cfg, memory=None) -> float:
    from feature_part import call
    if memory is not None and call("alarm", "all_dead", False, memory, cfg):       # (0.112)
        return call("alarm", "_c", _c(cfg, "alarm_off_hold_s"), cfg, "alarm_dead_hold_s")
    return call("alarm", "_c", _c(cfg, "alarm_off_hold_s"), cfg, "alarm_facts_hold_s")


def _reach_ids(s: dict, cfg: dict) -> list:
    """What the alarm would go up for. (0.118y) Every row not known to be out of reach was taken: a forgotten beast
    swimming in a cavern (its reach unknown) or a lone agitated bird was "near" each cycle, held a lowering for its
    28 days and let every far enemy past the hold after one."""
    if not isinstance(s.get("others_on_map"), dict):
        return []
    from planner_core import reachable_threats
    st = s.get("settings") if isinstance(s.get("settings"), dict) else {}
    return [i for i in reachable_threats(s, st.get("traits") if isinstance(st.get("traits"), dict) else {}, cfg) if _int(i)]


def _rehold(s: dict, memory, cfg: dict, sw, ons: list) -> str:
    """(item15) Why a raise for enemies in reach waits after the AI's own
    lowering ("" if it may go): inside `alarm_rehold_ticks` game ticks or
    `alarm_rehold_s` real seconds of it, and none of them a real emergency.
    B (5 Dec, 0.105.150): lowered 19:47, raised 20:03 for a thief far off,
    lowered 20:13, raised 20:57 for a weremole child: each raise a new enemy
    nowhere near a dwarf, each sending the whole fort to the shelter. The
    gates still shut and the squads still go for them; only the alarm waits.
    Only the "can reach" raise is held here (the governed causes have their
    own cooldowns; a snatcher, the walking dead... are emergencies)."""
    from planner_alarm_walled import WAY_WHY
    if not ons or not all(alarm_cause(p.reason)[0] == "reach" for p in ons) or any(WAY_WHY in str(p.reason) for p in ons):
        return ""
    rec = sw.record()
    if rec.get("on") is not False:
        return ""                                   # the last flip on record wasn't the AI's lowering
    last = _gov(memory).get("last_off") if isinstance(_gov(memory).get("last_off"), dict) else {}
    now_t, now_s = abs_tick(s), wall_now(s)
    off_s = last.get("wall") if _num(last.get("wall")) else rec.get("at")
    age_s = now_s - off_s if _num(off_s) else None
    age_t = now_t - last["tick"] if _int(last.get("tick")) and _int(now_t) else None
    if age_t is not None and age_t < 0:
        return ""                                   # (0.109) an older save: that lowering hasn't happened
    least_t, least_s = _c(cfg, "alarm_rehold_ticks"), hold_s(_c(cfg, "alarm_rehold_s"), s, days=10)
    if age_s is not None and age_s >= 0:
        left = least_s.left_since(off_s, now_s, age_t)      # (0.107.4) by the days that passed, whatever the speed since
        least_s = max(least_s, age_s + left) if left else min(least_s, age_s)
    # (0.106) an alarm that came down early (its enemies gone) is held down as
    # long as if it had stood its `alarm_off_hold_s`: no shorter protection
    if _num(last.get("facts_age")):
        least_s += max(0, switch_hold_s(_c(cfg, "alarm_off_hold_s"), s, cfg) - last["facts_age"])
    t_short = age_t is not None and 0 <= age_t < least_t
    s_short = age_s is not None and 0 <= age_s < least_s
    if not t_short and not s_short:
        return ""
    ids = _reach_ids(s, cfg)
    if ids and siege_party(s, cfg, ids):
        return ""                                   # a siege that can walk in is no far lone enemy
    from feature_part import call
    if call("alarm", "new_band", 0, s, memory, cfg):
        return ""                                   # (0.109) nor is a new band
    near = reach_near(s, cfg, ids) if ids else []
    big = reach_never_capped(s, cfg, ids) if ids else ""
    if near or big or enemy_within(s, _c(cfg, "reach_alarm_near_tiles")):
        return ""                                   # a real emergency: at once
    return (f"{ons[0].reason.split(':')[0][:80]}, none within {_c(cfg, 'reach_alarm_near_tiles')} tiles of a "
            f"dwarf or inside: the alarm stays down a while yet (lowered "
            f"{int(now_s - off_s) if age_s is not None else '?'} s / {(age_t or 0) // 50} game hour(s) ago; raised again "
            f"after {int(least_s) // 60} min and {least_t // TICKS_PER_DAY} game days, or at once for one that comes "
            "near); the gates still shut on them and the squads still go")


def _cavern_who(reason: str) -> tuple[str, str]:
    """(beast's name, layer) from a cavern raise's reason: "Simo, Forgotten
    Beast (forgotten beast, in Cavern1) is about and 15 citizen(s) are in the
    caverns (...)" -> ("Simo, Forgotten Beast", "Cavern1")."""
    who = str(reason or "").split(" is about", 1)[0].strip()
    name, layer = who, ""
    if who.endswith(")") and " (" in who:
        name, inner = who[:-1].split(" (", 1)
        for bit in inner.split(","):
            bit = bit.strip()
            if bit.startswith("in "):
                layer = bit[3:].strip()
    return name.strip(), layer


def covers_cause(cause: str, reason: str) -> bool:
    """(fix149) Does a lowering's reason speak to the cause the alarm was
    raised for? The all clear counts enemies that can reach the dwarves only;
    for a cavern beast only the caverns' own let-downs (their caps) do."""
    if cause == "cavern":
        return "for citizens in the caverns" in str(reason or "")
    return True


def cavern_cause_state(s: dict, cfg: dict, on: dict) -> tuple[str, int, str] | None:
    """(fix149) The cavern cause now: (beast's name, citizens in its cavern,
    its layer), (name, 0, layer) with nobody there, ("", 0, "") with the beast
    gone (dead, caged, lured off); None when the deep report wasn't read
    (can't be told: the lowering goes as before)."""
    from planner_threats import cavern_great, cavern_down, cavern_at_risk, deep_read
    if not deep_read(s):
        return None
    from planner_unseen import unseen_great
    name, layer = on.get("beast") or "", on.get("layer") or ""
    rows = [x for x in cavern_great(s) + unseen_great(s) if isinstance(x, dict)]
    named = [x for x in rows if str(x.get("name") or "") == name] if name else []
    if not named and (not name or name.startswith("a ")):
        # an unnamed beast ("a great beast", "a Forgotten Beast"): any great danger in its layer
        named = [x for x in rows if not layer or x.get("layer") in (None, "", layer)]
    if not named:
        return "", 0, ""
    t = s.get("threats") if isinstance(s.get("threats"), dict) else {}
    deep = s.get("deep") if isinstance(s.get("deep"), dict) else {}
    caverns = [c for c in deep.get("caverns") or [] if isinstance(c, dict)]
    down = cavern_down(t, caverns)
    there = cavern_at_risk(down, named, caverns) if down else []
    where = str(named[0].get("layer") or layer or "the caverns")
    return str(named[0].get("name") or name or "a great beast"), len(there), where


def _cause_holds(s, memory, cfg, proposals, notes, alert_on) -> None:
    """(fix149) An alarm comes down only when the cause it went up for no
    longer holds. C (30 Nov, 0.105.148): raised for a forgotten beast in
    Cavern1 with 15 citizens there, lowered 600 s later (the off-hold's end)
    by the all clear ("no threat has been able to reach the dwarves"), which
    counts enemies in reach only; raised again minutes later, all day. A
    cavern beast's alarm now waits for the beast gone (dead, caged, lured
    off) or nobody in its cavern for `alarm_cavern_clear_s` real seconds.

    The cap: held at most max(`cavern_alarm_max_days` game days,
    `alarm_cavern_max_s` real seconds) from the cause's first raise (citizens
    stranded beyond a full seal can't keep the fort sheltered for ever); then
    the all clear may lower it, said with the beast and those still below.
    Each cause (beast and layer: alarm_cause's key) its own clock
    (alarm_gov["cav_clock"]), kept through a re-raise until the cause has
    ended once (looked at every cycle, the alarm up or down). Never touches
    a raise."""
    if memory is None:
        return
    g = _gov(memory)
    clocks = g.get("cav_clock") if isinstance(g.get("cav_clock"), dict) else {}
    if not clocks:
        return
    now_s, now_t = wall_now(s), abs_tick(s)
    hold = hold_s(_c(cfg, "alarm_cavern_clear_s"), s, days=3)
    on = g.get("on") if isinstance(g.get("on"), dict) else {}
    cur_key = on.get("key") if on.get("cause") == "cavern" else None
    clocks = {k: dict(v) for k, v in clocks.items() if isinstance(v, dict)}
    word, here = "", None
    for key, c in list(clocks.items()):
        st = cavern_cause_state(s, cfg, c)
        if st is None:
            continue                            # the deep report unread: can't be told
        name, n, where = st
        if not name:
            clocks.pop(key)                     # the beast gone: the cause ended
            continue
        if n:
            c.pop("clear_wall", None)
            if key == cur_key:
                here, word = (name, n, where), f"{name} still in {where} with {n} citizen(s) there"
            continue
        cw = c.get("clear_wall")
        if not _num(cw) or cw > now_s:
            c["clear_wall"], c["clear_tick"] = now_s, now_t
            cw = now_s
        ct = c.get("clear_tick")
        if not hold.on(cw, now_s, now_t - ct if _int(ct) and _int(now_t) else None):
            clocks.pop(key)                     # nobody in its cavern long enough: the cause ended
        elif key == cur_key:
            here = (name, 0, where)
            word = (f"{name} still in {where}; nobody has been there for {int(now_s - cw)} s only "
                    f"(held {int(hold)} s, so one stepping out and back doesn't end it)")
    memory.alarm_gov = dict(g, cav_clock=clocks)
    if here is None or not alert_on or not getattr(memory, "ai_alert_raised", False):
        return
    offs = [p for p in proposals if p.action == OFF and not covers_cause("cavern", p.reason)]
    if not offs:
        return
    c = clocks.get(cur_key) or {}
    from planner_threats import THREAT_CONFIG
    days_t = cfg.get("cavern_alarm_max_days", THREAT_CONFIG["cavern_alarm_max_days"]) \
        if isinstance(cfg, dict) else THREAT_CONFIG["cavern_alarm_max_days"]
    least_t, least_s = days_t * TICKS_PER_DAY, hold_s(_c(cfg, "alarm_cavern_max_s"), s, days=14)
    age_t = now_t - c["tick"] if _int(c.get("tick")) and _int(now_t) else None
    age_s = now_s - c["wall"] if _num(c.get("wall")) else None
    if (age_t is None or age_t >= least_t) and (age_s is None or not least_s.on(c["wall"], now_s, age_t)) \
            and (age_t is not None or age_s is not None):
        name, n, where = here
        notes.append(f"the alarm comes down though {name} is still in {where}"
                     + (f" with {n} citizen(s) there" if n else "")
                     + f": held for it {int(age_s or 0) // 60} min and {(age_t or 0) // TICKS_PER_DAY} game day(s), "
                       f"at most max({days_t} days, {int(least_s) // 60} min) (the fort can't stay sheltered for "
                       "ever); the ways down stay locked")
        return
    proposals[:] = [p for p in proposals if p not in offs]
    notes.append(f"the alarm stays: {word} (it would have come down: {offs[0].reason[:80]})")


def _govern_raises(s, memory, cfg, proposals, notes, g, now, ons) -> None:
    # (0.105.47) Caution sets the cooldown, the month's cap and which causes count (brain/alarm_caution.py)
    from alarm_caution import alarm_settings
    st = s.get("settings") if isinstance(s.get("settings"), dict) else {}
    lean = alarm_settings(st.get("traits") if isinstance(st.get("traits"), dict) else {}, cfg)
    keep, dropped = [], []
    for p in ons:
        cause, key = alarm_cause(p.reason)
        if cause not in GOVERNED:
            keep.append(p)
            continue
        if cause == "intruder" and not lean["intruder"] and str(p.reason).startswith("DF reports an intruder"):
            dropped.append((p, f"a bold fort (Caution {lean['caution']:+d}) waits until a lone intruder is seen "
                               "(the alarm sounds then, as for every enemy in reach)"))
            continue
        last = (g.get("off") or {}).get(key) if isinstance(g.get("off"), dict) else None
        cool = lean["cooldown_ticks"]
        if _int(last) and 0 <= now - last < cool:
            dropped.append((p, f"it was lowered {(now - last) // 50} game hour(s) ago for the same cause; "
                               f"not raised again for it within {cool // 50}"))
            continue
        if cause == "cavern":
            # (fix148 S1) and in real seconds: two game days pass in about a minute
            wl = (g.get("off_wall") or {}).get(key) if isinstance(g.get("off_wall"), dict) else None
            cool_s = hold_s(_c(cfg, "alarm_cavern_cooldown_s"), s, days=10)
            age_s = wall_now(s) - wl if _num(wl) else None
            if age_s is not None and cool_s.on(wl, wall_now(s), now - last if _int(last) else None):
                dropped.append((p, f"it was lowered {int(age_s)} s ago for the same cavern beast; "
                                   f"not raised again for it within {int(cool_s)} s"))
                continue
        cap = lean["month_cap"]
        n = _month_count(g, now)
        if n >= cap:
            dropped.append((p, f"raised {n} time(s) this game month already for fire, clouds, cavern beasts, "
                               f"unseen intruders or weather (at most {cap})"))
            continue
        keep.append(p)
    if not dropped:
        return
    proposals[:] = [p for p in proposals if p.action != ON or p in keep]
    if not keep:
        p, why = dropped[0]
        notes.append(f"no alarm for {p.reason.split(':')[0][:120]}: {why}; the danger's own answer goes on "
                     "(fire guarded, the caverns locked, the gates and squads as ever) and enemies that can "
                     "reach the dwarves still sound it")


# --- (0.105.48, K1) the "can reach" alarm's maximum time -------------------------------
# War-hold (audit A6, finding 3): a falcon in reach kept the alarm up 30 game
# days; with 1-2 ordinary enemies the alarm comes down after half a day
# (few_ordinary), with anything else only when nothing reaches. Now any AI
# alarm with enemies in reach comes down after `reach_alarm_max_days` when
# none of them is near a dwarf or inside the fort; it is not raised again for
# the same enemies until one comes near or a new one comes.
REACH_CAP_WHY = "the alarm has been up"
FEW_WHY = "ordinary enemy/enemies about for half a day"      # (planner_plan_parts.threat_alert's words)
SIEGE_CAP_WHY = "a siege party among them"          # ...in its reason when it came down with one in reach


def reach_near(s: dict, cfg: dict, ids) -> list:
    """The names of these enemies that are near a dwarf
    (`reach_alarm_near_tiles`; `reach_alarm_near_tiles_fast` for a great
    danger or a flier) or inside the fort. A stand-in id (unlisted) is never near."""
    want = set(ids)
    inside = {x for x in (s.get("entrances") or {}).get("intruders_inside") or [] if _int(x)} \
        if isinstance(s.get("entrances"), dict) else set()
    o = s.get("others_on_map") if isinstance(s.get("others_on_map"), dict) else {}
    out = []
    # (0.105.51) and the wild pack's rows (the hunt's and the field watch's,
    # not in the threats rows: planner_core.wild_rows)
    from planner_core import wild_rows
    rows = [t for t in o.get("threats") or [] if isinstance(t, dict)]
    have = {t.get("id") for t in rows}
    rows += [t for t in wild_rows(s, cfg) if t.get("id") not in have]
    for t in rows:
        if t.get("id") not in want:
            continue
        lim = _c(cfg, "reach_alarm_near_tiles_fast" if (t.get("great_danger") or t.get("flier"))
                 else "reach_alarm_near_tiles")
        d = t.get("distance_to_nearest_dwarf")
        if t.get("id") in inside or (isinstance(d, (int, float)) and not isinstance(d, bool) and d <= lim):
            out.append(str(t.get("name") or "an enemy"))
    return out


def reach_never_capped(s: dict, cfg: dict, ids) -> str:
    """(0.105.51) What the cap never lowers the alarm for ("" if nothing):
    a great danger on the map (great_present) or among these, a building
    destroyer among them, or one that can reach within `near_threat_tiles`
    of a dwarf. C (R3, 08:39): the alarm came down after 29 days with a
    Hill Titan about, the gates opened, and it went up again 15 s later."""
    from planner_core import great_present, GREAT_LIKE_KINDS
    if great_present(s):
        return "a great danger is on the map"
    want = set(ids)
    o = s.get("others_on_map") if isinstance(s.get("others_on_map"), dict) else {}
    near = max(_c(cfg, "near_threat_tiles"), _c(cfg, "reach_alarm_near_tiles"))
    for t in o.get("threats") or []:
        if not isinstance(t, dict) or t.get("id") not in want:
            continue
        name = str(t.get("name") or "an enemy")
        kinds = set(t.get("kinds") if isinstance(t.get("kinds"), list) else [])
        if t.get("great_danger") or kinds & (GREAT_LIKE_KINDS - {"Undead", "NightCreature"}):
            return f"{name} is a great danger"
        if t.get("destroyer"):
            return f"{name} breaks buildings"
        d = t.get("distance_to_nearest_dwarf")
        if (t.get("can_reach_dwarves") is True and isinstance(d, (int, float)) and not isinstance(d, bool)
                and d <= near):
            return f"{name} can reach the dwarves and is {d} tiles from one"
    return ""


def siege_party(s: dict, cfg: dict, ids) -> int:
    """(0.107.2) The invaders among these when they are a siege party
    (`reach_alarm_siege_min` or more that can walk to the dwarves), else 0. DF's
    sieges stand at the map's edge for days: after three the cap lowered the alarm
    and the dwarves went out to work with twenty goblins in reach. Not with the
    store empty of drink: shut in with none is no safety either."""
    st = s.get("stocks")
    return 0 if isinstance(st, dict) and st.get("drink") == 0 else _siege_size(s, cfg, ids)


def _siege_size(s: dict, cfg: dict, ids) -> int:
    least, o = _c(cfg, "reach_alarm_siege_min"), s.get("others_on_map")
    if not least or not isinstance(o, dict):
        return 0
    want = set(ids)
    n = sum(1 for t in o.get("threats") or [] if isinstance(t, dict) and t.get("id") in want
            and t.get("invader") is True and t.get("can_reach_dwarves") is True)
    return n if n >= least else 0


def reach_alarm_over(s: dict, memory, cfg: dict, ids) -> str:
    """Why the AI's alarm comes down for its maximum time ("" if not): up
    `reach_alarm_max_days` or more, enemies in reach, none near."""
    if memory is None or not ids or s.get("civ_alert") is not True or not getattr(memory, "ai_alert_raised", False):
        return ""
    now, on = abs_tick(s), _gov(memory).get("on")
    if not _int(now) or not isinstance(on, dict) or not _int(on.get("tick")):
        return ""
    days = (now - on["tick"]) // TICKS_PER_DAY
    if siege_party(s, cfg, ids) and days < _c(cfg, "reach_alarm_siege_days"):
        return ""
    if days < _c(cfg, "reach_alarm_max_days") or reach_near(s, cfg, ids) or reach_never_capped(s, cfg, ids):
        return ""
    return (f"{REACH_CAP_WHY} {days} days and none of the {len(ids)} enemy/enemies that can reach the dwarves "
            f"has come within {_c(cfg, 'reach_alarm_near_tiles')} tiles of one or into the fort: it comes down "
            "(the gates still close when one comes near; it sounds again for one that comes near or a new one)"
            + (f"; {SIEGE_CAP_WHY}" if _siege_size(s, cfg, ids) else ""))


def reach_raise_held(s: dict, memory, cfg: dict, ids) -> str:
    """Why the alarm isn't raised again for enemies in reach ("" if it may
    be): the AI lowered it for its maximum time, no new enemy came since, and
    none of them is near. Not for a siege party that came into reach since
    (known all along, out of reach, or too few of them when it came down)."""
    if memory is None or not ids:
        return ""
    capped = _gov(memory).get("reach_capped")
    if not _int(capped) or (_int(abs_tick(s)) and abs_tick(s) < capped):      # (0.109) (or an older save)
        return ""
    if siege_party(s, cfg, ids) and not _gov(memory).get("reach_capped_siege"):
        return ""
    from planner_gates import _lockdown
    new = _lockdown(memory).get("new")
    from planner_alarm_walled import view, walled_ids      # (0.119) nor one near but behind the raised bridges
    shut = walled_ids(s, cfg)
    loud = [i for i in ids if i not in shut]
    if not _int(new) or new > capped or reach_near(s, cfg, loud) or reach_never_capped(view(s, cfg), cfg, loud):
        return ""
    return (f"{len(ids)} threat(s) can reach the dwarves, none near them and none new since the alarm came down "
            f"for its maximum time: it stays down (it sounds for one within {_c(cfg, 'reach_alarm_near_tiles')} "
            "tiles of a dwarf, inside the fort, or a new one)")


def note_alarm_change(memory, now, on: bool, reason: str, wall=None, raiser=None) -> None:
    """record(): the AI's alarm went up or came down (the game said so).
    wall: the cycle's wall clock (planner_switch.wall_now), for the cavern
    beast's real-time cooldown (fix148 S1). raiser: {id, name} when it is known
    apart from the reports (0.106: the game's own watch)."""
    if memory is None or not _int(now):
        return
    g = dict(_gov(memory))
    if on:
        cause, key = alarm_cause(reason)
        g["on"] = {"tick": now, "cause": cause, "key": key, "why": str(reason or "")[:100]}
        near = g.pop("raise_near", None)
        if cause == "reach" and isinstance(near, dict):
            g["on"].update(near)
        if _num(wall):
            g["on"]["wall"] = float(wall)
        # (inbox2) how many times running enemies in reach raised it soon after it came down (_near_quiet)
        off_t = (g.get("last_off") or {}).get("tick") if isinstance(g.get("last_off"), dict) else None
        if held_off.OUT_WHY in str(reason):
            g["out_raise"] = now
        g.pop("held_down", None)
        g.pop("watched", None)
        g.pop("held", None)                          # (0.119 n5) held off anew from here: the days before it came near don't count
        soon = (cause == "reach" or held_off.OUT_WHY in str(reason)) and _int(off_t) and 0 <= now - off_t <= 28 * TICKS_PER_DAY
        g["on"]["back"] = min((g["last_off"].get("back") or 0) + 1, 9) if soon else 0
        if cause == "cavern":
            # (fix149) the beast and its layer kept: the alarm comes down when they no longer hold
            g["on"]["beast"], g["on"]["layer"] = _cavern_who(reason)
            # its clock: from the first raise, kept through a re-raise until the cause has ended once
            clocks = dict(g.get("cav_clock") or {}) if isinstance(g.get("cav_clock"), dict) else {}
            if key not in clocks:
                clocks[key] = {"tick": now, "wall": float(wall) if _num(wall) else None,
                               "beast": g["on"]["beast"], "layer": g["on"]["layer"]}
            g["cav_clock"] = dict(sorted(clocks.items(), key=lambda kv: kv[1].get("tick") or 0)[-10:])
        if cause in GOVERNED:
            g["month"] = {"m": now // TICKS_PER_MONTH, "n": _month_count(g, now) + 1}
    else:
        on_ = g.get("on") if isinstance(g.get("on"), dict) else {}
        off = dict(g.get("off") or {}) if isinstance(g.get("off"), dict) else {}
        if on_.get("key"):
            off[on_["key"]] = now
        # the oldest forgotten (a cooldown is two days; the keys stay few)
        off = {k: v for k, v in off.items() if _int(v) and 0 <= now - v < 28 * TICKS_PER_DAY}
        g["off"] = dict(sorted(off.items(), key=lambda kv: kv[1])[-20:])
        ow = dict(g.get("off_wall") or {}) if isinstance(g.get("off_wall"), dict) else {}
        if on_.get("key") and _num(wall):
            ow[on_["key"]] = float(wall)
        g["off_wall"] = dict(sorted(((k, v) for k, v in ow.items() if _num(v)), key=lambda kv: kv[1])[-20:])
        g["on"] = {}
        g["last_off"] = {"tick": now, "wall": float(wall) if _num(wall) else None,   # (item15) _rehold
                         "back": on_.get("back") or 0}
        # (0.106) how long it had been up: _rehold adds what was left of the long hold
        up_s = wall - on_["wall"] if _num(wall) and _num(on_.get("wall")) else None
        if str(reason or "").startswith(FACTS_WHY) and up_s is not None and up_s >= 0:
            g["last_off"]["facts_age"] = up_s
        if str(reason or "").startswith((REACH_CAP_WHY, held_off.HELD_WHY)):
            g["reach_capped"] = now             # (0.105.48, K1) reach_raise_held
            if str(reason).startswith(held_off.HELD_WHY):
                g["held_down"] = now
            g["reach_capped_siege"] = SIEGE_CAP_WHY in str(reason)
    if on:
        g.pop("reach_capped", None)
        g.pop("reach_capped_siege", None)
    memory.alarm_gov = g
    from feature_part import call
    call("alarm", "on_change", None, memory, now, on, reason, wall, raiser)       # (0.106) who raised it, what became of them


# --- (0.105.48, K16) a snatcher keeps the civilians in ---------------------------------
# Round 1's triage took a lone thief out of the alarm, the gates and the
# defence (planner_core.reachable_threats), snatchers with them. A snatcher
# takes children: the alarm goes up for one inside the fort or in reach (the
# civilians in), held `snatcher_alert_ticks` at most; the gates and the
# sortie stay as for a thief (the thieves rule's one squad goes). Lowered at
# its cap (or by the player), it is not raised again for the same snatchers,
# only a new one.
SNATCH_CAP_WHY = "a snatcher has kept the alarm up"


def snatch_alarm(s: dict, memory, cfg: dict) -> dict:
    """{ids, raise, keep, cap}: the snatchers now, and why the alarm goes up
    for them, stays up, or comes down for its maximum time ("" each if not).
    Books the snatchers seen while the alarm is up (memory.alarm_gov)."""
    from planner_core import snatcher_ids
    out = {"ids": [], "raise": "", "keep": "", "cap": ""}
    ids = [i for i in snatcher_ids(s) if _int(i)]
    g = _gov(memory) if memory is not None else {}
    if not ids:
        if memory is not None and "snatch_ids" in g:
            g = dict(g)
            g.pop("snatch_ids", None)
            memory.alarm_gov = g
        return out
    out["ids"] = ids
    names = f"{len(ids)} snatcher(s)"
    alert_on = s.get("civ_alert") is True
    seen = [x for x in _l_(g.get("snatch_ids")) if _int(x)]
    if not alert_on:
        # the alarm was up for these and came down (its cap, the player, another
        # rule): not raised again for them, only for a new one
        from planner_lurkers import far
        off = far(s, cfg)                              # (0.111) none within reach of a civilian yet: no alarm for the fort
        new = [i for i in ids if i not in seen and i not in off]
        if new:
            out["raise"] = (f"{names} among the dwarves (a snatcher takes children): the alarm keeps the "
                            "civilians in; one squad goes after it (no gates, no sortie)")
        return out
    if memory is not None:
        g = dict(g)
        g["snatch_ids"] = sorted(set(seen) | set(ids))[-20:]
        memory.alarm_gov = g
    now, on = abs_tick(s), g.get("on")
    tick = on.get("tick") if isinstance(on, dict) else None
    lim = _c(cfg, "snatcher_alert_ticks")
    if (getattr(memory, "ai_alert_raised", False) and _int(now) and _int(tick)
            and now - tick >= lim):
        out["cap"] = (f"{SNATCH_CAP_WHY} {(now - tick) // 50} game hour(s) ({names} still about, a squad on "
                      f"them): it comes down after {lim // 50} hours at most; a new snatcher sounds it again")
    else:
        out["keep"] = f"the alarm stays up: {names} among the dwarves (a snatcher takes children)"
    return out


def _l_(v) -> list:
    return v if isinstance(v, list) else []


def reach_gates_lift(s: dict, memory, cfg: dict, ids) -> str:
    """(0.105.48, K16) Why the gates the watcher shut open again after the
    reach alarm came down at its cap ("" if not): the cap holds
    (reach_raise_held: no new enemy, none near a dwarf), the watcher armed
    with a gate shut, and no enemy (in reach or held off) within
    `reach_gate_clear_tiles` of a gate. The watcher's own lift waits for no
    invader or great danger anywhere on the map, so a siege camped far off
    kept the gates shut for good after the alarm was lowered. The gates are
    armed again next cycle (they close when one comes within 12 tiles, or
    near with every citizen inside)."""
    ent = s.get("entrances") if isinstance(s.get("entrances"), dict) else {}
    if not ent.get("armed") or not ids or not reach_raise_held(s, memory, cfg, ids):
        return ""
    es = [e for e in _l_(ent.get("entrances")) if isinstance(e, dict) and _l_(e.get("equipment"))]
    if not any(e.get("closed") for e in es):
        return ""
    from planner_core import held_off_threats
    from planner_alarm_walled import walled_ids
    want = set(ids)
    if want & walled_ids(s, cfg) or reach_never_capped(s, cfg, ids):
        return ""                                   # (0.119) the raised bridges are all that holds it (a great one far off too)
    o = s.get("others_on_map") if isinstance(s.get("others_on_map"), dict) else {}
    rows = [t for t in _l_(o.get("threats")) if isinstance(t, dict) and t.get("id") in want]
    rows += [t for t in held_off_threats(s) if t.get("id") not in want]
    lim = _c(cfg, "reach_gate_clear_tiles")
    near = None
    for t in rows:
        p = t.get("pos") if isinstance(t.get("pos"), dict) else {}
        for e in es:
            if not all(isinstance(v.get(k), (int, float)) for v in (p, e) for k in ("x", "y", "z")):
                return ""                       # where it is isn't known: the gates stay as they are
            d = max(abs(p["x"] - e["x"]), abs(p["y"] - e["y"])) + 3 * abs(p["z"] - e["z"])
            near = d if near is None else min(near, d)
    if near is not None and near <= lim:
        return ""
    return (f"the alarm came down at its maximum time and no enemy is within {lim} tiles of a gate: the gates "
            "the watcher shut open (armed again, they close when one comes within 12 tiles, or near with "
            "everyone inside)")
