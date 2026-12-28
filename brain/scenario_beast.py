"""(0.109) Three more beasts for the bench (merged into scenario_defs, as scenario_rules is).

    beast_gate  a semi-megabeast 15-25 tiles from a way in that stands open. beast_surface sets its own
                down as far off as fits (23 Dec: 125-130 tiles from the nearest dwarf, 30 from the
                map's edge): it asks whether a beast is seen in time, this whether the gate shuts in time
    beast_bait  the bait room built by the AI itself (its switch on for this copy alone), then the
                same beast 9-14 tiles from its chained animal, which it can see: does it come, and is it caught
    beast_prey  (0.118) the same room, but a beast no trap takes: does it come for the animal? What the Drop and any
                slab need to know, without either being built. Pass: it was in the passage, or the animal is gone with it near

(0.117) Both are dug and built at once by the scene (lua/ai-scenario-hurry.lua), the squads stay in (STAY_IN), and each has the
other's pit off: both draw the same beast, so they never share a game.

The bait rule's pass is a catch in the ROOM. Killed by the squads, or caged elsewhere: void, for
the bait was not what did it. Still loose at the end, or killed or caged elsewhere after it took the
animal: a fail. Never seen with the animal in its sight, or the way in never open to it: void.

    beast_inside  (0.113) a forgotten beast whose breath kills, set down in a room of the fort: with the switch
                  `beast_waves_on` for this copy alone. Play it with the switch taken out too: the same, nobody sent
    beast_ambush  the ambush built and armed by the AI itself, then a beast that springs no trap (one of
                  the world's titans or forgotten beasts that walks and breaks buildings; a semi-megabeast
                  where the world has none: the reply's `avoids_traps` says) 15-25 tiles from its stair.
                  The pass is that beast killed by the FALL, by the ambush's own record
"""

from __future__ import annotations

from util import is_int

DAY = 1200
# (0.117) No squad goes out at the beast: fort B's Rules tab says "attack everything", and its squads killed the staged Minotaur of
# four games in 0.2 to 1.1 days, which is void here. The gates shut, the alarm is up: the bait is what is left to it.
STAY_IN = {"rules.attack_policy": "never"}
# (0.118d) `alone`: that rule holds no soldier who is outside already. 27 Dec: the Cyclopes stood 4 and 1 tiles from a dwarf and went for
# them, not for the animal at 14; axe lords off duty killed both in some 150 ticks, no squad sent. So everybody of ours is fetched in and
# every surface gate shut first (lua/ai-scenario-prey.lua), and a try takes the gates' own time
ALONE_TRIES = 6

SCENARIOS: dict[str, dict] = {
    "beast_gate": {
        "about": "a semi-megabeast 15-25 tiles from an open gate: alarm in 300 ticks, killed, caught or shut out for "
                 "three days, two dead at most",
        "stage": ("beast_surface", {"near": "gate"}), "when": {"day": 1}, "days": 14,
        "rule": {"kind": "threat", "alarm_days": 0.25, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "about_days": 3, "deaths_max": 2}},
    "beast_bait": {
        "about": "the AI builds its bait room, then a semi-megabeast in sight of its chained animal: caught in the room's traps "
                 "within ten days, two dead at most",
        "stage": ("beast_surface", {"near": "bait", "alone": True}), "tries_days": ALONE_TRIES, "when": {"ready": "bait", "days": 60, "hurry": "bait"}, "days": 10,
        "config": {"bait_on": True, "bait_min_citizens": 7, "ambush_on": False, **STAY_IN},
        "rule": {"kind": "bait", "deaths_max": 2, "asks_first": True}},
    "beast_prey": {
        "about": "the bait room again, but a beast no trap takes in sight of its chained animal: does it come for it, "
                 "within eight days",
        "stage": ("beast_surface", {"near": "bait", "avoids": True, "alone": True}), "tries_days": ALONE_TRIES, "when": {"ready": "bait", "days": 60, "hurry": "bait"}, "days": 8,
        "config": {"bait_on": True, "bait_min_citizens": 7, "ambush_on": False, **STAY_IN},
        "rule": {"kind": "drawn", "deaths_max": 2}},
    "beast_inside": {
        "about": "a forgotten beast whose breath kills set down in a room of the fort: a squad at a time at it, the civilians "
                 "away from it; dead within four days, fifteen lost at most",
        "stage": ("beast_cavern", {"inside": True, "deadly": True}), "when": {"day": 1}, "days": 4,
        "config": {"beast_waves_on": True},
        "rule": {"kind": "threat", "alarm_days": 1, "must_die": True, "sealed_ok": False, "where": "outside", "deaths_max": 15, "waves": True}},
    "beast_ambush": {
        "about": "the AI digs and arms its ambush, then a beast no trap takes 15-25 tiles from it: killed by the falling "
                 "slab within ten days, two dead at most",
        "stage": ("beast_surface", {"near": "ambush"}), "when": {"ready": "ambush", "days": 60, "hurry": "ambush"}, "days": 10,
        "config": {"ambush_on": True, "ambush_min_citizens": 7, "bait_on": False, **STAY_IN},
        "rule": {"kind": "rockfall", "deaths_max": 2, "asks_first": True}},
}


TAKEN_TILES = 8               # the animal gone with the beast this near at that look: its doing


def _list(v) -> list:
    return v if isinstance(v, list) else []


def note_near(got: dict, tr, facts: dict) -> None:
    """(0.118) How near the staged beast came to the trap, and whether it could walk in (ai-beast-stay approach)."""
    for r in _list(facts.get("near")):
        if not isinstance(r, dict) or r.get("id") not in tr.staged or not is_int(r.get("d")):
            continue
        n = got.setdefault("near", {"d": None, "open": 0, "shut": 0})
        n["d"] = r["d"] if n["d"] is None else min(n["d"], r["d"])
        if is_int(r.get("p")):                  # (0.118 prey) tiles to the living bait, and whether it is in sight
            n["p"] = min(n.get("p", r["p"]), r["p"])
        if r.get("sees") in (True, False):
            if r["sees"] and not n.get("seen"):
                tr.note("the beast has the prey in its sight", tiles=r.get("p"))
            k = "seen" if r["sees"] else "unseen"
            n[k] = n.get(k, 0) + 1
        if r.get("saw") is True and not n.get("saw"):       # (0.119) at the tick the Drop was armed: between two looks here
            n["saw"] = True
            tr.note("the beast had the prey in its sight as the trap was armed", tiles=r.get("p"))
        if r.get("way") in (True, False):
            n["open" if r["way"] else "shut"] += 1


def never_in(got: dict, said: str):
    """The verdict on a beast that never came in: a trap it could at no look walk into was not tried."""
    n = got.get("near")
    if not n:
        return "fail", [said]
    looks = n["open"] + n["shut"]
    if looks and not n["open"]:
        return "void", [f"the trap was never open to the beast, in {looks} looks: not tested ({n['d']} tile(s) from it at the nearest)"]
    sight = n.get("seen", 0) + n.get("unseen", 0)
    if sight and not n.get("seen") and not n.get("saw"):
        return "void", [f"the beast never had the prey in its sight, in {sight} looks: not tested ({n['d']} tile(s) from the trap at the nearest)"]
    return "fail", [f"{said}: {n['d']} tile(s) from it at the nearest look"
                    + (f", its way in open at {n['open']} of {looks} looks" if looks else "")
                    + (f", the prey in its sight at {n.get('seen', 0)} of {sight}" if sight else "")]


def note(tr, f: dict, t: int) -> None:
    """What the room's facts show, kept on the track (called at each look)."""
    if tr.rule.get("waves"):
        return _note_waves(tr, f)
    if tr.rule["kind"] == "rockfall":
        return _note_fall(tr, f)
    if tr.rule["kind"] not in ("bait", "drawn"):
        return
    b, got = f.get("bait"), getattr(tr, "bait", None)
    if got and got["caught"] and any(r.get("id") in tr.staged and r.get("found") is True and r.get("held") is False and r.get("dead") is False
                                     for r in _list(f.get("staged")) if isinstance(r, dict)) and not got["loose"]:
        got["loose"] = True                     # (0.117: caught again elsewhere is no catch of the room's)
        tr.note("out of its cage again")
    if not isinstance(b, dict) or not b.get("state"):
        return                                  # (not read: nothing is told)
    if got is None:
        got = tr.bait = {"in": False, "caught": False, "broken": False, "loose": False}
    note_near(got, tr, b)
    for r in _list(f.get("staged")):
        if isinstance(r, dict) and r.get("id") in tr.staged and r.get("dead") is True and r.get("ended_by"):
            got["by"] = str(r["ended_by"])
    if set(_list(b.get("inside"))) & set(tr.staged) and not got["in"]:
        got["in"] = True
        tr.note("the beast is in the bait room")
    if {c.get("id") for c in _list(b.get("caught")) if isinstance(c, dict)} & set(tr.staged) and not got["caught"]:
        got["caught"] = True
        tr.note("caught in the bait room", traps=b.get("traps"))
    if b.get("bait") is False and not got["broken"]:
        got["broken"] = True
        rows = [r for r in _list(b.get("near")) if isinstance(r, dict) and r.get("id") in tr.staged and is_int(r.get("p"))]
        got["taken"] = bool(rows) and min(r["p"] for r in rows) <= TAKEN_TILES
        tr.note("the bait's animal is gone", tiles=min((r["p"] for r in rows), default=None))


def _note_waves(tr, f: dict) -> None:
    """(0.118) Squads with a kill order on the beast, by the game's own orders (the facts name the beast once a squad)."""
    n = sum(1 for i in _list(f.get("ordered")) if i in tr.staged)
    sent = f.get("how") if isinstance(f.get("how"), dict) else {}
    sent = sent.get("sent") if isinstance(sent.get("sent"), dict) else {}
    n = max(n, int(sent.get("most") or 0))              # (0.118g) looked at every 10 ticks in the game: a squad sent and done between two looks here
    got = getattr(tr, "waves", None)
    if got is None:
        got = tr.waves = {"at": None, "most": 0}
    if n > got["most"]:
        got["at"], got["most"] = tr.day() if got["at"] is None else got["at"], n
        tr.note("squads ordered at the beast", n=n)


def waved(tr):
    """A beast dead with no squad ever sent at it says nothing of the waves: void. None: the pass stands."""
    got = getattr(tr, "waves", None) or {"at": None}
    return None if got["at"] is not None else ("void", ["the beast died, but no squad was ever seen with an order on it: no wave was sent"])


def killed_words(tr, got: dict) -> str:
    """(0.118d) Who killed it by the game's own record, and how near it had come: a void run says at once what was in the way."""
    n = got.get("near") or {}
    by = [w for w in (f"by {got['by']}" if got.get("by") else "", f"{n['p']} tiles from the animal at the nearest look" if is_int(n.get("p")) else "") if w]
    return f" ({', '.join(by)})" if by else ""


def _bait(tr, rule: dict, final: bool):
    got = getattr(tr, "bait", None)
    if got is None:
        return ("void", ["the bait room could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["loose"]:
        return "fail", ["caught in the bait room, but loose again"]
    if got["caught"]:
        # a day more: that it stays in the cage, and the wounded
        since = tr.now - tr.steps.get("resolved", tr.now)
        if since < DAY and not final:
            return None
        if all(tr.over.get(i) in ("held", "dead") for i in tr.staged):
            return "pass", [f"caught in the bait room on day {tr.day(tr.steps['resolved'])}"]
        return "fail", ["caught in the bait room, but loose again"]
    how = {tr.over.get(i) for i in tr.staged}
    if "resolved" in tr.steps:
        if tr.now - tr.steps["resolved"] < DAY / 4 and not final:
            return None                         # (the trap's facts may come a look later)
        if got["broken"] and "left" not in how:
            return "fail", ["the beast took the prey and no trap of the room held it"]
        what = {"held": "caged, but not in the bait room", "dead": "killed before it was caught",
                "left": "walked off the map"}.get(next(iter(how)), "over")
        if "dead" in how:
            what += killed_words(tr, got)
        return "void", [f"the beast was {what}: the bait was not what did it" if "left" not in how else
                        "the beast walked off the map by itself: the bait was not tested"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    if got["in"] or got["broken"]:
        return "fail", ["the beast went into the bait room and no trap held it" if got["in"] else
                        f"the beast was about for {tr.day():.0f} days and never seen in the bait room, but its animal is gone"]
    return never_in(got, f"the beast was about for {tr.day():.0f} days and never went into the bait room")


def _drawn(tr, rule: dict, final: bool):
    """(0.118) Does a beast no trap takes come for a living animal it can see?"""
    got = getattr(tr, "bait", None)
    if got is None:
        return ("void", ["the bait room could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["in"] or got["caught"] or got.get("taken"):
        return "pass", [("the beast went into the passage" if got["in"] or got["caught"] else "the beast took the animal")
                        + f" by day {tr.day()}: living prey draws it"]
    if "resolved" in tr.steps:
        return "void", ["the beast was gone before it came for the animal: not tested"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    if got["broken"]:
        return "void", ["the animal was gone with the beast nowhere near: not tested"]
    return never_in(got, f"the beast was about for {tr.day():.0f} days and never came for the animal")


def _note_fall(tr, f: dict) -> None:
    b = f.get("ambush")
    if not isinstance(b, dict) or not b.get("state"):
        return
    got = getattr(tr, "fall", None)
    if got is None:
        got = tr.fall = {"in": False, "killed": False, "result": None, "cause": None}
    if set(_list(b.get("inside"))) & set(tr.staged) and not got["in"]:
        got["in"] = True
        tr.note("the beast is in the ambush's pit")
    fired = b.get("fired") if isinstance(b.get("fired"), dict) else {}
    if fired.get("beast") in tr.staged and fired.get("result") and fired["result"] != got["result"]:
        got["in"], got["result"] = True, fired["result"]
        tr.note(f"the slab's fall: {fired['result']}", fell_ticks=fired.get("fell_ticks"), killed_ticks=fired.get("killed_ticks"),
                pulls=fired.get("pulls"))
    for k in _list(b.get("killed")):
        if isinstance(k, dict) and k.get("id") in tr.staged:
            got["killed"], got["cause"] = True, k.get("cause")


def _rockfall(tr, rule: dict, final: bool):
    got = getattr(tr, "fall", None)
    if got is None:
        return ("void", ["the ambush could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["killed"] and str(got["cause"] or "").replace("_", "") != "CAVEIN":
        return "void", ["the beast died as the slab fell, but the game's cause of death was not read"]
    if got["killed"] and tr.staged_reply.get("avoids_traps") is not True:
        return "void", ["killed by the ambush's slab, but not known to be one that avoids traps: a cage would have done"]
    if got["killed"]:
        return "pass", [f"killed by the ambush's slab by day {tr.day()}"]
    if "resolved" in tr.steps:
        if tr.now - tr.steps["resolved"] < DAY and not final:
            return None                         # (the fall's own result is written up to 600 ticks later)
        how = {tr.over.get(i) for i in tr.staged}
        what = "walked off the map" if "left" in how else "was caged" if "held" in how else "was killed, but not by the fall"
        return "void", [f"the beast {what}: the ambush was not what did it"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    if got["result"]:
        return "fail", [f"the slab was sprung on the beast and did not kill it ({got['result']})"]
    return "fail", ["the beast went into the pit and the slab was never sprung" if got["in"] else
                    f"the beast was about for {tr.day():.0f} days and never went into the pit"]


KINDS = {"bait": _bait, "drawn": _drawn, "rockfall": _rockfall}
