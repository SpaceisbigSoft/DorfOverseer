"""(0.106, alarm) The civilian alarm comes down when its own enemies are gone.

5 Dec: 30 alarms of 28-73 game days, 1,363 of about 10,000 fort-days, nearly
all of it `alarm_off_hold_s` (600 real seconds, ~45 game days at that speed)
served out after the enemy was dead. The hold was there because "no enemy
listed" says little: an enemy hidden, underground or unread is not listed
either. So here the alarm keeps the ids of the enemies that raised it (and of
any that could reach the dwarves while it is up), the bridge says of each what
became of it (lua/ai-feat-alarm.lua, the section alarm_foes), and only when
every one is dead, caged or off the map, and nothing else threatens, does the
short hold (`alarm_facts_hold_s`) stand in for the long one
(planner_alarm.govern_alarm asks `facts_over`). Anything else, an unread
section, an enemy not found, one merely out of sight, a raise with no enemy to
name (fire, a cloud): the old hold as before.

The hold against raising it again is not shortened: it is counted as if the
alarm had come down at the end of the old hold (planner_alarm._rehold).

memory.ext["alarm"]:
  cand  this cycle's enemies, for the raise that may follow
  up    {t, w, cause, why, raiser, foes: {id: [name, fate]}, blind, clear: {w, n}, work, work_sig, work_full}
  log   the last raises: {t, cause, by, off_t, off_why, fates}
  out   journal lines not written yet
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _traits, abs_tick, great_present, held_off_threats, reachable_threats, wildlife_threat
from planner_switch import wall_now
from util import is_int as _int, is_num as _num, paced_age

CONFIG = {
    "alarm_on": True,                  # the alarm comes down on facts (False: the 600 s hold alone)
    "alarm_facts_hold_s": 30,          # ...no sooner than this many real seconds after it went up
    "alarm_facts_clear_s": 10,         # ...its enemies gone and no other danger this long, real seconds
    # (0.112) every one of them dead or caged, nobody merely out of sight: 25 Dec, five fights of 0.2 to 1 day, and the
    # alarm up 2.1 to 2.4 days each time, half the fort's hands in the shelter for the 30 seconds alone
    "alarm_dead_on": True,
    "alarm_dead_hold_s": 12,
    "alarm_dead_clear_s": 4,
    "alarm_facts_cycles": 2,           # ...and this many reports in a row
    # (0.107 firstyear) on: 23 Dec, six forts: one cloud on the map for 1-2 days, the civilians in for 45-47
    # (600 real seconds at 13 s a game day), 13% of the year with no work outside. It came back in none.
    "alarm_weather_on": True,          # the evil weather's keep-in: let out soon after the cloud is gone
    "alarm_weather_hold_s": 60,        # ...kept in this long at least, real seconds
    "alarm_weather_absent_s": 30,      # ...and the cloud gone this long
    "alarm_work_on": True,             # indoor food and drink work let into the shelter under a long alarm
    "alarm_work_days": 3,              # ...an alarm up this many game days
    "alarm_work_dry_days": 1,          # ...or this many with no drink in the shelter
    "alarm_work_smithy_on": True,      # ...the forges and furnaces too, while a soldier holds no weapon
    "alarm_work_clear_tiles": 40,      # ...and no live enemy this close to the place
    "alarm_grips_tiles": 8,            # a lone grazer (no predator, not agitated) whose last target was a dwarf raises
                                       # it only this near one (planner_core.wild_pack; 0: at any distance)
    "alarm_lone_on": True,             # (0.109.1) one ordinary ambusher, gone to ground: over once unseen this long
    "alarm_lone_days": 2,
    "alarm_many_on": True,             # (0.118y) an army of more than the bridge watches: every one of those watched gone and
    "alarm_many_days": 0.5,            # ...no other enemy listed, hidden or held off for so long: over (0.119: half a day, a day before)
    "alarm_beaten_on": True,           # (0.119) an army beaten but for a few nobody finds any more: over after...
    "alarm_beaten_days": 1,            # ...so long with no enemy listed (the quiet rule's three days before)
    "alarm_beaten_share": 0.1,         # ...at most this part of those watched, and of hidden ones as many
    "alarm_unseen_on": True,           # (0.118y) raised on DF's word of an intruder: over with that word's days, nobody seen
}
CONFIG["alarm_band_min"] = 3           # this many new invaders in reach raise it past the holds after a lowering (0: off)
GONE = ("dead", "caged", "left")
SIGN = {"others_on_map": "threats", "hazards": "berserk", "threats": "thieves", "alarm_foes": "n"}   # always written
FOES_MAX = 40                          # the bridge watches this many
LOG_KEEP = 6
WORK_TILES = 1500                      # the bridge adds this many a call: fewer, and it was all of them
REDRAWS = ("refresh_shelter", "setup_shelter", "shelter_pick", "civ_alert")    # the shelter drawn afresh: the work tiles dropped


def _c(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def _ext(memory, create=False) -> dict:
    x = getattr(memory, "ext", None) if memory is not None else None
    if not isinstance(x, dict):
        if not create or memory is None:
            return {}
        x = memory.ext = {}
    e = x.get("alarm")
    if not isinstance(e, dict):
        e = {}
        if create:
            x["alarm"] = e
    return e


def _unread(s: dict, *sections) -> str:
    """The first of these sections not read this cycle ("" if all were): failed,
    or not in the report (normalize puts an empty default for a missing one, so
    hazards and threats must hold what the bridge always writes in them)."""
    err = _d(s.get("_errors"))
    for k in sections:
        v = s.get(k)
        if k in err or not isinstance(v, bool if k == "civ_alert" else dict):
            return k
        if k != "civ_alert" and (v.get("error") or SIGN.get(k, "n") not in v):
            return k
    return ""


def _row(t: dict) -> dict:
    """An enemy as the journal tells it: what raised the alarm, and where."""
    r = {"id": t.get("id"), "name": str(t.get("name") or "?")[:40]}
    for k in ("animal", "agitated", "invader", "thief", "hidden", "flier", "great_danger", "destroyer", "transformed",
              "were_curse", "layer", "kinds", "size",
              "can_reach_dwarves", "distance_to_nearest_dwarf"):
        if t.get(k) not in (None, False, [], ""):
            r[k] = t[k]
    return r


def enemies_now(s: dict, cfg: dict) -> dict:
    """{reach: rows, named: rows, blind: bool}: the enemies that can reach the
    dwarves; the others an alarm may name (a berserk dwarf, a cavern beast, a
    snatcher, the walking dead); blind: some counted but not listed."""
    from planner_core import snatcher_ids, wild_rows
    from planner_threats import cavern_great
    from planner_unseen import unseen_great
    o = _d(s.get("others_on_map"))
    rows = {}
    for t in (_l(o.get("threats")) + wild_rows(s, cfg) + _l(_d(_d(s.get("threats")).get("thieves")).get("list"))
              + _l(_d(s.get("hazards")).get("berserk")) + cavern_great(s) + unseen_great(s)):
        if isinstance(t, dict) and _int(t.get("id")):
            rows.setdefault(t["id"], t)
    ids = reachable_threats(s, _traits(s), cfg)
    reach = [i for i in ids if _int(i)]
    snatch = [i for i in snatcher_ids(s) if _int(i)]
    return {"reach": [_row(rows.get(i) or {"id": i}) for i in reach],
            "named": [dict(_row(t), snatcher=i in snatch) for i, t in rows.items() if i not in reach],
            "blind": len(reach) != len(ids)}


def _plain_invader(r: dict) -> bool:
    return r.get("invader") is True and not any(r.get(k) for k in ("kinds", "great_danger", "flier", "animal", "thief", "hidden",
                                                                   "destroyer", "transformed", "were_curse"))


def _add(up: dict, rows: list) -> None:
    foes = up["foes"]
    for r in rows:
        k = str(r["id"])
        if k in foes:
            continue
        if len(foes) >= FOES_MAX:
            up["many"] = True               # more than the bridge watches: not all can be told by name
            return
        foes[k] = [str(r.get("name") or "?")[:30], ""]
        if r.get("plain") or _plain_invader(r):
            up.setdefault("plain", []).append(k)
        if r.get("wild") or wildlife_threat(r, any_size=True):      # (a pack, or one at grips with a dwarf)
            up.setdefault("wild", []).append(k)


def other_danger(s: dict, memory, cfg: dict) -> str:
    """Why the alarm is still needed, its own enemies apart ("" if it isn't):
    a danger, or a report that can't rule one out."""
    bad = _unread(s, "others_on_map", "hazards", "threats", "alarm_foes", "civ_alert")
    if bad:
        return f"{bad} couldn't be read"
    o, f = s.get("others_on_map"), s.get("alarm_foes")
    if not isinstance(o, dict) or not isinstance(o.get("threats"), list) or not isinstance(f, dict):
        return "the enemies on the map weren't reported"
    if f.get("lurk_unread") or not _int(f.get("lurk")):
        return "the hidden creatures couldn't be read"
    if f["lurk"] > 0:
        return f"{f['lurk']} hostile creature(s) out of sight on the upper levels"
    if reachable_threats(s, _traits(s), cfg):
        return "an enemy can reach the dwarves"
    if held_off_threats(s):
        return "an enemy is held off outside"
    if great_present(s):
        return "a great danger is about"
    from planner_threats import alarm_held, unseen_intrusion
    if unseen_intrusion(s, memory, cfg):
        return "DF reported an intruder nobody has seen"
    return alarm_held(s, memory, cfg)


def _calm(s: dict, up: dict, memory, cfg: dict) -> list:
    """(0.106.2) The alarm's plain wild animals, once nothing has reached the
    dwarves for the quiet days (all_clear): they never leave, and one grazing out
    of reach is no danger. B on the bench, 23 Dec: a Giant Hoary Marmot 39 tiles
    off, the alarm up for the whole 600 s hold (over 40 game days) with it alive."""
    from planner_core import all_clear
    from planner_fliers import busy, calm
    quiet = all_clear(s, memory, cfg)[0]
    about = busy(s, cfg)                     # (0.109.1) never a bird that is about
    return ([k for k in _l(up.get("wild")) if k not in about] if quiet else []) + calm(s, cfg, quiet, list(up["foes"]))


def _lone_gone(s: dict, up: dict, memory, cfg: dict) -> str:
    """(0.109.1) The name of the one ordinary invader left, alive but unseen for `alarm_lone_days`
    (F, 24 Dec: two spotted ambushers hid again, and the alarm stood 10.5 days for each: the
    game knew them alive, so the long hold ran)."""
    from planner_fliers import killed_at
    now, seen = abs_tick(s), getattr(memory, "last_threat_tick", None)
    left = [k for k, (_, fate) in up["foes"].items() if fate not in GONE]
    wait = _c(cfg, "alarm_lone_days") * TICKS_PER_DAY
    if (not _c(cfg, "alarm_lone_on") or up.get("cause") != "reach" or len(left) != 1 or left[0] not in _l(up.get("plain"))
            or not _int(now) or not _int(seen) or not seen or not now - seen >= wait
            or _unread(s, "others_on_map", "hazards", "threats", "alarm_foes", "civ_alert")):
        return ""
    f, kill = s["alarm_foes"], killed_at(memory, left[0])
    if f.get("lurk_unread") or not _int(f.get("lurk")) or f["lurk"] > 1 or (_int(kill) and 0 <= now - kill < 5 * TICKS_PER_DAY):
        return ""
    other = other_danger(dict(s, alarm_foes=dict(f, lurk=0)), memory, cfg)
    return "" if other else up["foes"][left[0]][0]


def _beaten(s: dict, up: dict, memory, cfg: dict) -> str:
    """(0.119) An army of ten or more is dead but for a few the report doesn't list any more ("" else). The second battle of 28 Dec:
    39 of the 40 watched dead, Kib the Marksdwarf neither dead, caged nor seen to leave, and the alarm up 3.2 days after the last fight.
    `_lone_gone` is for one alone, and asks two days."""
    from planner_fliers import killed_at
    foes, now, seen = up["foes"], abs_tick(s), getattr(memory, "last_threat_tick", None)
    left = [k for k, (_n, fate) in foes.items() if fate not in GONE]
    few = max(1, int(len(foes) * _c(cfg, "alarm_beaten_share")))
    if (not _c(cfg, "alarm_beaten_on") or up.get("cause") != "reach" or len(foes) < 10 or not 0 < len(left) <= few or not _int(now)
            or not _int(seen) or not seen or not now - seen >= _c(cfg, "alarm_beaten_days") * TICKS_PER_DAY
            or _unread(s, "others_on_map", "hazards", "threats", "alarm_foes", "civ_alert")):
        return ""
    listed = {str(t.get("id")) for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict)}
    kills = [killed_at(memory, k) for k in left]
    f = s["alarm_foes"]
    if (listed & set(left) or any(_int(k) and 0 <= now - k < 5 * TICKS_PER_DAY for k in kills)
            or f.get("lurk_unread") or not _int(f.get("lurk")) or f["lurk"] > few
            or other_danger(dict(s, alarm_foes=dict(f, lurk=0)), memory, cfg)):
        return ""
    return (f"{len(foes) - len(left)} of the {len(foes)} enemies watched are dead or gone and nobody has seen "
            f"{', '.join(foes[k][0] for k in left[:3])} for a day: over (it sounds again for one that comes)")


def _unseen_over(s: dict, up: dict, memory, cfg: dict) -> str:
    """(0.118y) Why an alarm raised on DF's record of an intruder is over ("" if it isn't): the record's days are past
    and nothing has reached the dwarves for as long. No id stands for him, so the long hold ran: 10.2 days for "2 days at
    most" (27 Dec)."""
    now, seen = abs_tick(s), getattr(memory, "last_threat_tick", None)
    days = cfg.get("intrusion_alert_days", 2) if isinstance(cfg, dict) else 2
    if (not _c(cfg, "alarm_unseen_on") or up.get("cause") != "intruder" or up.get("blind") or up.get("many") or not _int(now)
            or not _int(up.get("t")) or now - max(up["t"], seen if _int(seen) else 0) < max(1, days or 0) * TICKS_PER_DAY
            or _still(up) or other_danger(s, memory, cfg)):
        return ""
    return f"DF's intruder has not been seen for {(now - up['t']) // TICKS_PER_DAY} days and no other danger is about"


def _still(up: dict, calm=()) -> str:
    """The first of the alarm's enemies not known to be gone ("" if all are)."""
    for k, (name, fate) in up["foes"].items():
        if fate not in GONE and not (fate == "here" and k in calm):
            return f"{name} " + {"here": "is alive on the map"}.get(fate, "can't be found (nobody knows where it is)")
    return ""


def note_cycle(s: dict, memory, cfg: dict) -> None:
    """Each cycle before planning: who is about, and what became of them."""
    if memory is None:
        return
    e = _ext(memory, create=True)
    if _unread(s, "civ_alert"):              # up or down isn't known: its enemies kept, the clear reports counted anew
        _d(e.get("up")).pop("clear", None)
        e.pop("cand", None)
        return
    read = not _unread(s, "others_on_map") and isinstance(s.get("others_on_map"), dict)
    now = enemies_now(s, cfg) if read else {"reach": [], "named": [], "blind": True}
    up = e.get("up") if isinstance(e.get("up"), dict) else None
    if s.get("civ_alert") is not True or not getattr(memory, "ai_alert_raised", False):
        if up:                               # lowered by the player or the game (the AI's own goes through on_change)
            _close(e, up, abs_tick(s), "not lowered by the AI")
        short = [{"id": r["id"], "name": r["name"][:30], **({"wild": True} if wildlife_threat(r, any_size=True) else {}),
                  **({"plain": True} if _plain_invader(r) else {})} for r in now["reach"][4:FOES_MAX]]
        e["cand"] = {"reach": now["reach"][:4] + short, "blind": now["blind"], "many": len(now["reach"]) > FOES_MAX,
                     "named": [{k: r[k] for k in ("id", "name", "layer", "animal", "snatcher") if r.get(k)}
                               for r in now["named"][:12]]}
        return
    e.pop("cand", None)
    if not up:
        return
    _add(up, now["reach"])
    if now["blind"] and read:
        up["blind"] = True
    seen = _d(_d(s.get("alarm_foes")).get("watch")) if not _unread(s, "alarm_foes") else {}
    for k, foe in up["foes"].items():
        got = seen.get(k)
        if got:
            foe[1] = got if got in GONE or got == "here" else "dead" if foe[1] == "dead" else "unknown"      # (0.119) a body cleared away
        elif foe[1] != "dead":
            foe[1] = ""                     # not answered for this cycle: only the dead stay dead
    if up["foes"] and not _still(up, _calm(s, up, memory, cfg)) and not other_danger(s, memory, cfg):
        c = up.setdefault("clear", {"w": wall_now(s), "n": 0})
        c["n"] += 1
        c.setdefault("t", abs_tick(s))
    else:
        up.pop("clear", None)


def all_dead(memory, cfg: dict) -> bool:
    """(0.112) Every enemy the alarm is up for was seen dead or caged: none left the map, none is only out of sight."""
    foes = _d(_d(_ext(memory).get("up")).get("foes"))
    return bool(_c(cfg, "alarm_dead_on") and foes and all(f in ("dead", "caged") for _n, f in foes.values()))


def facts_over(s: dict, memory, cfg: dict) -> tuple[bool, str]:
    """(True, why) when the AI's alarm may come down now on what is known of
    its enemies; else (False, why not; "" when it isn't for this to say)."""
    up = _ext(memory).get("up")
    if not _c(cfg, "alarm_on") or s.get("civ_alert") is not True or not getattr(memory, "ai_alert_raised", False) \
            or not isinstance(up, dict):
        return False, ""
    unseen = _unseen_over(s, up, memory, cfg)
    if unseen:
        return True, unseen
    if not up.get("raiser"):
        return False, ""                     # raised for no enemy it could name: the long hold
    beaten = _beaten(s, up, memory, cfg)
    if beaten:
        return True, beaten
    if up.get("blind"):
        return False, "not every enemy could be told apart"
    why = _still(up, _calm(s, up, memory, cfg)) or other_danger(s, memory, cfg)
    if why:
        lone = _lone_gone(s, up, memory, cfg)
        if lone:
            return True, (f"{lone}, one ambusher alone, hasn't been seen for {_c(cfg, 'alarm_lone_days')} days "
                          "(it sounds again when he is)")
        return False, why
    c = _d(up.get("clear"))
    if not _num(c.get("w")) or c.get("n", 0) < _c(cfg, "alarm_facts_cycles") \
            or not paced_age(c["w"], wall_now(s)) >= _c(cfg, "alarm_dead_clear_s" if all_dead(memory, cfg) else "alarm_facts_clear_s"):
        return False, "its enemies are gone only a moment ago"
    if up.get("many"):
        now = abs_tick(s)
        if not _c(cfg, "alarm_many_on") or not _int(c.get("t")) or not _int(now) \
                or not now - c["t"] >= _c(cfg, "alarm_many_days") * TICKS_PER_DAY:
            return False, f"more than {FOES_MAX} came and not every one could be told apart"
    from planner_alarm import FACTS_WHY
    from planner_fliers import rest_words
    birds = rest_words(s, memory, cfg)
    if birds:
        return True, birds
    return True, f"{FACTS_WHY} ({_fates(up)}) and no other danger is about"


def _fates(up: dict) -> str:
    rows = [f"{n} {f or 'unknown'}" for n, f in up["foes"].values()]
    return ", ".join(rows[:4]) + (f" and {len(rows) - 4} more" if len(rows) > 4 else "")


def on_change(memory, now: int, on: bool, reason: str, wall=None, raiser=None) -> None:
    """The AI's alarm went up or came down (planner_alarm.note_alarm_change)."""
    if memory is None:
        return
    e = _ext(memory, create=True)
    if not on:
        from planner_gates import _lockdown
        e["was_seen"] = [i for i in _l(_d(_lockdown(memory)).get("seen")) if _int(i)]      # (0.109) new_band
        if isinstance(e.get("up"), dict):
            _close(e, e["up"], now, str(reason or ""))
        return
    from planner_alarm import alarm_cause
    cand, cause = _d(e.pop("cand", None)), alarm_cause(reason)[0]
    reach, named = _l(cand.get("reach")), _l(cand.get("named"))
    up = {"t": now, "w": float(wall) if _num(wall) else None, "cause": cause, "why": str(reason or "")[:100], "foes": {}}
    for k in ("blind", "many"):
        if cand.get(k):
            up[k] = True
    by = [r for r in named if r.get("snatcher")] if cause == "snatcher" else \
        [] if cause == "reach" else [r for r in named + reach if r["name"] != "?" and r["name"] in str(reason or "")]
    if cause != "reach" and not by:
        reach = []                           # raised for something no id stands for: never over on facts
    if raiser:                               # the reports may never have listed it
        by = [next((r for r in named + reach if r["id"] == raiser["id"]), raiser)] + by
    _add(up, by + reach)
    up["raiser"] = bool(up["foes"])          # an enemy that only came later is no raiser (a fire's alarm)
    e["up"] = up
    rows = (by or reach)[:4]
    e["log"] = (_l(e.get("log")) + [{"t": now, "cause": cause, "by": [[r["id"], r["name"][:30]] for r in rows[:3]]}])[-LOG_KEEP:]
    _say(e, {"kind": "alarm", "what": "raised", "tick": now, "cause": cause, "why": up["why"], "by": rows,
             "n": len(up["foes"]), "blind": bool(up.get("blind") or up.get("many"))})


def _close(e: dict, up: dict, now, why: str) -> None:
    e.pop("up", None)
    e["was"] = [int(k) for k in _d(up.get("foes"))][:FOES_MAX]
    days = round((now - up["t"]) / TICKS_PER_DAY, 1) if _int(now) and _int(up.get("t")) else None
    if _l(e.get("log")):
        e["log"][-1].update(off_t=now, off_why=why[:60])
    _say(e, {"kind": "alarm", "what": "lowered", "tick": now, "days": days, "cause": up.get("cause"), "why": why[:200],
             "foes": [[int(k), n, f or "unknown"] for k, (n, f) in list(up["foes"].items())[:6]]})


def new_great(s: dict, memory, cfg: dict) -> str:
    """(0.107.3) The name of a great danger that can reach the dwarves and was no enemy of the
    alarm that last came down ("" if none): it is raised at once. The switch's hold (120 s, ten
    game days at speed) is there for one enemy that flickers, and held it for a new titan."""
    was = _l(_ext(memory).get("was"))
    reach = set(reachable_threats(s, _traits(s), cfg))
    return next((str(t.get("name") or "a great danger") for t in _l(_d(s.get("others_on_map")).get("threats"))
                 if isinstance(t, dict) and t.get("great_danger") and t.get("id") in reach and t.get("id") not in was), "")


def new_band(s: dict, memory, cfg: dict) -> int:
    """(0.109) How many invaders in reach are new since the alarm last came down, when a band
    (`alarm_band_min`; else 0). The holds after a lowering are for one far enemy that comes and
    goes. The bench's `two` (23 Dec): the alarm down after three marmots, ten game days on five
    goblins came, and "3 min and 2 game days" kept it down for the rest of the run."""
    least, st = int(_c(cfg, "alarm_band_min") or 0), s.get("stocks")
    if not least or memory is None or (isinstance(st, dict) and st.get("drink") == 0):
        return 0                            # (shut in with nothing to drink is no safety: siege_party)
    off, now = _d(_d(getattr(memory, "alarm_gov", None)).get("last_off")).get("tick"), abs_tick(s)
    e = _ext(memory)                        # (known when it came down; an older save knows none of them)
    known = set() if _int(off) and _int(now) and now < off else set(_l(e.get("was"))) | set(_l(e.get("was_seen")))
    n = len({t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)
             and t.get("invader") is True and t.get("can_reach_dwarves") is True and t.get("id") not in known})
    return n if n >= least else 0


def _say(e: dict, row: dict) -> None:
    e["out"] = (_l(e.get("out")) + [row])[-4:]


def journal(s: dict, memory) -> list:
    return _l(_ext(memory).pop("out", None))


# --- the rules --------------------------------------------------------------------

def watch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The bridge told whose fate to report (again after a reload lost it)."""
    f = s.get("alarm_foes")
    if not _c(ctx.cfg, "alarm_on") or _unread(s, "alarm_foes") or not isinstance(f, dict) or "n" not in f:
        return                              # an older bridge: the old hold
    up = _d(_ext(ctx.memory).get("up"))
    want = [int(k) for k in _d(up.get("foes"))]
    have = set(_d(f.get("watch")))
    if not want:                            # (0.119 n5) the alarm down with a beast outside: the game's own watch over the ways in
        from planner_alarm_walled import watch_for, watch_sig
        if f.get("held") and (_unread(s, "entrances") or _unread(s, "others_on_map") or _d(s.get("entrances")).get("scanned") is not True):
            return                          # (one report not read is no reason to end the watch)
        w = watch_for(s, ctx.memory, ctx.cfg)
        if w:
            w["ids"] = w["ids"][:40]
            sig = watch_sig(w)
            if f.get("held") != sig or have != {str(i) for i in w["ids"]}:
                proposals.append(Proposal("alarm_watch", {"type": "alarm_watch", **w},
                                          f"the alarm is down with {len(w['ids'])} beast(s) outside the shut gates: the game itself looks "
                                          f"every hour whether one comes within {w['held']['near']} tiles of a way in it may break or burn", 1))
            return
    if want and any(str(i) not in have for i in want) and not (f.get("held") and len(have) >= 40):      # (full: the beasts at the ways in first)
        proposals.append(Proposal("alarm_watch", {"type": "alarm_watch", "ids": want},
                                  f"the alarm is up for {len(want)} enemy/enemies: watch what becomes of them", 1))
    elif not want and have and not (s.get("civ_alert") is True and f.get("held")):      # (up: the watch may be asked for before the alarm comes down)
        proposals.append(Proposal("alarm_watch", {"type": "alarm_watch", "ids": []},
                                  "the alarm is down: its enemies are no longer watched", 6))


def _work_sig(s: dict):
    """[stills, kitchens, stockpiles] of the fort; None when not in this report."""
    b = _d(s.get("buildings"))
    w = _d(b.get("workshops"))
    return [w.get("Still") or 0, w.get("Kitchen") or 0, b.get("stockpiles") or 0] if w or b.get("stockpiles") else None


def _unarmed(s: dict) -> bool:
    """(0.109 review) A soldier with no weapon in hand: the forge's work is needed under the alarm."""
    from planner_muster import held_n
    sq = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)]
    return any(held_n(q) is not None and held_n(q) < (q.get("members") or 0) for q in sq)


def work_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """A long alarm: the stills, kitchens and stores under the roof, left out of
    the shelter only for standing near the way in, let in while no enemy is
    near them (the bridge looks at every enemy, hidden ones too). (0.106.2) Once
    all of it is in, only again after a redraw of the shelter or with another
    still, kitchen or stockpile (B, 23 Dec: ten times, seven of them for nothing);
    and not while one of the fort's own is a beast in there (the bridge's enemies
    don't count a changed citizen)."""
    m, cfg = ctx.memory, ctx.cfg
    up = _ext(m).get("up")
    if (not _c(cfg, "alarm_work_on") or not isinstance(up, dict) or s.get("civ_alert") is not True
            or s.get("civ_alert_shelter") != "ai" or "n" not in _d(s.get("alarm_foes"))
            or _unread(s, "others_on_map", "alarm_foes", "civ_alert")):
        return
    sup, now = _d(getattr(m, "shelter_supply", None)), abs_tick(s)
    dry = bool(sup.get("no_water"))
    from planner_parley import standing        # (0.109.4) an army that only waits to talk: no three days first
    wait = 0 if standing(s, m, cfg) else _c(cfg, "alarm_work_dry_days" if dry else "alarm_work_days")
    if not _int(now) or now - up["t"] < wait * TICKS_PER_DAY:
        return
    from planner_switch import enemy_within
    if any(p.action == {"type": "civ_alert", "on": False} for p in proposals) \
            or enemy_within(s, _c(cfg, "alarm_work_clear_tiles")):
        return
    from planner_military_weres import loose_berserk      # (0.115) not one shut in their cell
    if any(b.get("changed") is True for b in loose_berserk(s)):
        return
    last, drawn, sig = up.get("work"), sup.get("tick"), _work_sig(s)
    # (review) one near an open way in was shut to the smith as long as the alarm stood: 28 days now, not 3
    smithy = bool(_c(cfg, "alarm_work_smithy_on")) and _unarmed(s)
    if smithy and sig is not None:
        w = _d(s["buildings"].get("workshops"))
        sig = sig + ["smithy", sum(int(v or 0) for k, v in w.items() if "Forge" in str(k))]
    if _int(last) and now >= last and not (_int(drawn) and drawn > last):
        if now - last < TICKS_PER_DAY or (up.get("work_full") and (sig is None or sig == up.get("work_sig"))):
            return
    if sig is not None:
        up["work_sig"] = sig
    proposals.append(Proposal("alarm_work", {"type": "alarm_work_in", "clear": _c(cfg, "alarm_work_clear_tiles"),
                                             **({"smithy": True} if smithy else {})},
                              f"the alarm has been up {(now - up['t']) // TICKS_PER_DAY} days: the stills, kitchens"
                              + (", forges (a soldier has no weapon)" if smithy else "") + " "
                              "and stores under the roof are let into the shelter, so eating, brewing and cooking go on"
                              + (" (the shelter holds no drink)" if dry else ""),
                              3))      # (0.107.3) after the shelter's own redraw (2) of the same cycle, which drops it


def record(action: dict, reply, memory, now) -> None:
    up = _ext(memory).get("up")
    if action.get("type") == "alarm_work_in" and isinstance(up, dict) and _int(now):
        up["work"] = now                    # not all in, or refused: again in a day, or after the shelter is redrawn
        r = _d(reply)
        up["work_full"] = (r.get("ok") is True and not r.get("error") and r.get("near_enemy") == 0
                           and _int(r.get("added")) and r["added"] < WORK_TILES)
    elif action.get("type") in REDRAWS and isinstance(up, dict):
        up.pop("work_full", None)


FEATURE = {
    "name": "alarm",
    "config": CONFIG,
    "rules": [("safety", watch_rule), ("needs", work_rule)],
    "classes": {"alarm_watch": "defence", "alarm_work_in": "survival", "alarm_work": "survival"},
    "sections": {"alarm_foes": {}},
    "words": {"alarm_watch": "watch the alarm's enemies", "alarm_work_in": "food and drink work under the alarm"},
    "themes": {"alarm_watch": "the alarm", "alarm_work": "food and drink under the alarm"},
    "no_cooldown": ["alarm_watch", "alarm_work"],
    "limit_exempt": ["alarm_watch", "alarm_work"],
    "note_cycle": note_cycle,
    "record": record,
    "journal": journal,
}
