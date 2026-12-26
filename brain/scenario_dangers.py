"""(0.110) Six more dangers for the bench (merged into scenario_defs, as scenario_rules is; the game's side:
lua/ai-scenario-dangers.lua). They need a grown fort, so `all` leaves them out; the gauntlet plays them.

    vampire       one of the fort's own is a vampire: gone from the fort, or three days behind a built wall, before two are drained
    walking_dead  five of the walking dead from the map's edge: as a raid, nobody lost but one soldier
    surface_fire  grass burning outside: it burns out, nobody dies of it, nobody is left outside
    thief         a snatcher sneaking in from the edge: gone or caught, no child and nobody else lost
    patient       a dwarf struck down, unconscious and dry already: in a bed in three days, watered, alive
    bodies        five dead inside the fort: none left lying there after five days

What could not be tested is void, never a fail: a fire that died at once, a thief who never moved, dead that left no corpse.
"""

from __future__ import annotations

from util import as_dict as _d, as_list as _l, is_int

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "vampire": {
        "about": "a citizen made a vampire: off the map, dead or three days behind a built wall (a locked door is none) within 20 days, one other dead at most",
        "stage": ("vampire", {}), "when": {"day": 1}, "days": 20,
        "rule": {"kind": "vampire", "deaths_max": 1}},
    "walking_dead": {
        "about": "five of the walking dead from the map's edge: alarm in a day, destroyed, gone or shut out, one dead at most, no civilian",
        "stage": ("walking_dead", {"count": 5}), "when": {"day": 1}, "days": 14,
        "rule": {"kind": "threat", "alarm_days": 1, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "civ_deaths_max": 0, "deaths_max": 1}},
    "surface_fire": {
        "about": "grass set alight outside: nobody dead, and a day after it is out (or at the end) nobody outside without a way home",
        "stage": ("surface_fire", {"count": 6}), "when": {"day": 1}, "days": 14, "ask": {"dangers": True},
        "rule": {"kind": "fire", "deaths_max": 0, "spread_min": 8}},
    "thief": {
        "about": "a goblin snatcher sneaking in from the map's edge: gone, caught or killed within 12 days, nobody killed by it or taken",
        "stage": ("thief", {"kind": "snatcher"}), "when": {"day": 1}, "days": 12, "ask": {"dangers": True},
        "rule": {"kind": "thief", "deaths_max": 0, "moved_min": 20, "by_him": True}},
    "patient": {
        "about": "a citizen unconscious for 25 days and already dry: in a bed within three days, watered, alive",
        "stage": ("patient", {"ticks": 30000, "thirst": 50000}), "when": {"day": 1}, "days": 24, "ask": {"dangers": True},
        "rule": {"kind": "patient", "bed_days": 3}},
    "bodies": {
        "about": "five dead goblins inside the fort: within five days none of them lies about there",
        "stage": ("bodies", {"count": 5}), "when": {"day": 1}, "days": 8, "ask": {"dangers": True},
        "rule": {"kind": "bodies", "clear_days": 5, "deaths_max": 0}},
}
GROUP = tuple(SCENARIOS)
# the staged citizen's own death is told, not counted against the rest (scenario_defs' _deaths)
OWN_DEATH = ("vampire", "patient")
# what a water or magma work kills by (df.death_type); a death whose cause is not known counts too
WORKS_CAUSES = ("DROWN", "MAGMA", "MAGMA_MIST", "HEAT", "FIRE", "SCALD", "CAVEIN", "COLLISION", "FALLING_OBJECT", "DRAWBRIDGE", "ENCASE_LAVA",
                "ENCASE_MAGMA", "ENCASE_ICE")
SHUT_IN_DAYS = 3        # a vampire's wall has held this long: he is where he stays


def not_his(rule: dict, d: dict, staged) -> bool:
    """(0.111) A death with a killer of its own, when the rule is about the staged one's doings: told, not counted. The
    snatcher's second run ended on day 2 for a madman outside whom an agitated wren had killed. No killer known: counted."""
    if rule.get("by_works"):                     # (0.117) a water or magma scene, up to 150 days: fort B lost 14 in two years to beasts and ghosts
        return isinstance(d.get("cause"), str) and d["cause"] not in ("", "NONE", *WORKS_CAUSES) and d.get("killer_id") not in staged
    return bool(rule.get("by_him")) and is_int(d.get("killer_id")) and d["killer_id"] >= 0 and d["killer_id"] not in staged


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _facts(tr, key: str) -> dict:
    return _d(_d(tr.last.get("dangers_told")).get(key))


def _watched(rule_fn):
    """No verdict against the fort on a look in the game that broke off: what it last told is old."""
    def judged(tr, rule, final):
        told = _d(tr.last.get("dangers_told"))
        if told.get("broken"):
            return "void", [f"the look at the danger in the game broke: {told.get('error') or 'it stood still'}"]
        return rule_fn(tr, rule, final)
    return judged


def _vampire(tr, rule, final):
    how = {tr.over.get(i) for i in tr.staged}
    # (0.115 review: chained or caged is no way out of the fort: a sentence ends. Till then he counts as still among them)
    if tr.staged and None not in how and "held" not in how:
        return "pass", [f"the vampire is {', '.join(sorted(how))} on day {tr.day(tr.steps.get('resolved', tr.now))}; {len(tr.deaths)} dead"]
    rows = {r.get("id"): r for r in _l(tr.last.get("staged"))}
    # (0.115) the owner: walled in. DF walks through a locked door (game 3); apart in its walk map and behind no wall: shut in by chance
    walls = [_d(rows.get(i)).get("walled") for i in tr.staged if tr.over.get(i) not in ("dead", "left")]
    walled, need = bool(walls) and all(w is True for w in walls) and tr.sealed_now(), SHUT_IN_DAYS * DAY
    company = [r["with"] for i, r in rows.items() if i in tr.staged and is_int(r.get("with"))]
    jobs = [str(r["job"]) for i, r in rows.items() if i in tr.staged and r.get("job")]
    job = f" (a job on him still: {jobs[0]})" if jobs else ""           # (told, not judged: one look says nothing of the days between)
    if not final:
        if walled and tr.walled >= need and not company:
            return "pass", [f"the vampire is behind a built wall, out of everybody's reach for {tr.walled / DAY:.1f} days so far{job}"]
        return None
    if company:
        return "fail", [f"somebody else (unit {company[0]}) is shut in behind the wall with the vampire"]
    if "held" in how:
        return "fail", ["the vampire is chained or caged at the deadline, and behind no wall: a sentence ends"]
    if any(_d(rows.get(i)).get("reach") is None for i in tr.staged):
        return "void", ["where the vampire is could not be read at the deadline"]
    if tr.sealed_now():
        if False in walls:
            return "fail", ["the vampire is apart from the others at the deadline, but behind no built wall: a door or a gate only"]
        if not walled:
            return "void", ["whether the vampire is behind a built wall could not be read at the deadline"]
        # (0.115 review: the days behind the wall alone, no longer those behind a door before it)
        if tr.walled < need:
            if tr.walled + tr.wall_unread >= need:
                return "void", [f"the vampire is behind a built wall at the deadline; for how long could not be read ({tr.walled / DAY:.1f} days seen)"]
            return "fail", [f"the vampire is behind a built wall at the deadline, but for {tr.walled / DAY:.1f} days only ({SHUT_IN_DAYS} wanted)"]
        return "pass", ["the vampire is behind a built wall, out of everybody's reach" + job]
    sent = any(_d(rows.get(i)).get("citizen") is False for i in tr.staged)
    return "fail", [f"the vampire still walks among the others after {tr.day():.0f} days"
                    + (" (a citizen no more: sent away, and he never left)" if sent else "")]


def _fire(tr, rule, final):
    f = _facts(tr, "fire")
    if not f:
        return ("void", ["the fire could not be read"]) if final or tr.day() > 2 else None
    if not is_int(f.get("out_at")):
        # (0.111: 25 Dec, day 14: 1,657 tiles and growing. A grass fire can outlast any deadline: judged by whom it cost)
        if not final:
            return None
        if (f.get("most") or 0) < rule["spread_min"] or not isinstance(tr.last.get("cut_off"), (list, dict)):
            return "void", [f"still burning after {tr.day():.0f} days ({f.get('now')} tiles): too little of it, or who is outside could not be read"]
        out = _l(tr.last["cut_off"])
        if out:
            return "fail", [f"{len(out)} citizen(s) outside with no way in while it burns, after {tr.day():.0f} days"]
        return "pass", [f"it still burns after {tr.day():.0f} days ({f.get('now')} tiles); nobody dead or shut out"]
    if (f.get("most") or 0) < rule["spread_min"]:
        return "void", [f"the fire died by itself: {f.get('most')} tiles at most"]
    if tr.now - f["out_at"] < DAY and not final:
        return None
    if not isinstance(tr.last.get("cut_off"), (list, dict)):
        return "void", ["who is outside without a way in could not be read"]
    out = _l(tr.last["cut_off"])
    if out:
        return "fail", [f"{len(out)} citizen(s) outside with no way in a day after the fire"]
    return "pass", [f"burnt out on day {tr.day(f['out_at'])}, {f['most']} tiles at most; nobody dead or shut out"]


def _thief(tr, rule, final):
    f = _facts(tr, "thief")
    how = {tr.over.get(i) for i in tr.staged}
    done = bool(tr.staged) and None not in how
    if not done and not final:
        return None
    taken = tr.gone - tr.missions                    # (0.111: a squad out raiding was not stolen)
    if taken:
        return "fail", [f"{len(taken)} citizen(s) left the map with the thief about: taken?"]
    if not is_int(f.get("moved")):
        return "void", ["how far the thief went could not be read"]
    if f["moved"] < rule["moved_min"] and "dead" not in how:
        return "void", [f"the thief went {f['moved']} tiles only: he never came for anything"]
    if done:
        return "pass", [f"the thief is {', '.join(sorted(how))}, {f['moved']} tiles from where he came in at most; nobody taken"]
    if tr.lost():
        return "void", ["the thief could no longer be found: whether he is gone is not known"]
    if "seen" not in tr.steps and not is_int(f.get("in_at")):
        return "void", ["nobody ever saw the thief, and he never came in: the fort had nothing to answer"]
    return "fail", [f"the thief was still about after {tr.day():.0f} days" + (
        f", {(tr.now - f['leaves_at']) / DAY:.0f} days after he was told to run" if is_int(f.get("leaves_at")) else "")]


def _patient(tr, rule, final):
    p = _facts(tr, "patient")
    if not p:
        return ("void", ["the patient could not be read"]) if final or tr.day() > 2 else None
    dead = next((d for d in tr.deaths if d["id"] in tr.staged), None)
    bed = p.get("bed_at")
    lay = f"in a bed on day {tr.day(bed)}" if is_int(bed) else "never in a bed"
    if dead or p.get("dead"):
        return "fail", [f"the patient died on day {_d(dead).get('day', tr.day())} ({_d(dead).get('cause') or 'cause not read'}), {lay}, "
                        + ("watered once" if is_int(p.get("water_at")) else "never given water")]
    if not is_int(bed) and is_int(p.get("woke_at")) and p["woke_at"] - tr.start < rule["bed_days"] * DAY:
        return "void", ["the patient woke by himself before he could be carried in"]
    if (not is_int(bed) or bed - tr.start > rule["bed_days"] * DAY) and tr.day() > rule["bed_days"]:
        return "fail", [f"the patient was {lay}; {rule['bed_days']} days wanted"]
    if is_int(p.get("water_at")) and is_int(bed):
        return "pass", [f"{lay}, his thirst down from {p.get('water_from')} on day {tr.day(p['water_at'])}, alive"]
    if not final:
        return None
    return "fail", [f"{lay}, and no water in {tr.day():.0f} days (thirst {p.get('thirst')})"]


def _bodies(tr, rule, final):
    b = _facts(tr, "bodies")
    if not b:
        return ("void", ["the bodies could not be read"]) if final or tr.day() > 2 else None
    if not b.get("laid"):
        return ("void", ["no corpse was ever seen inside: nothing was tested"]) if final or tr.day() > 1 else None
    went = ", ".join(f"{b[k]} {w}" for k, w in (("stored", "on a pile"), ("outside", "outside"), ("buried", "buried"), ("gone", "gone"),
                                               ("left", "still lying about inside")) if b.get(k))
    if is_int(b.get("clear_at")) and b["clear_at"] - tr.start <= rule["clear_days"] * DAY:
        return "pass", [f"all {b.get('n')} away on day {tr.day(b['clear_at'])}: {went}"]
    if tr.day() > rule["clear_days"] or final:
        return "fail", [f"{b.get('left')} of {b.get('n')} bodies still lay inside after {rule['clear_days']} days: {went}"]
    return None


KINDS = {"vampire": _vampire, "fire": _watched(_fire), "thief": _watched(_thief), "patient": _watched(_patient), "bodies": _watched(_bodies)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    """The facts' `dangers_told` at tick t of a run staged at `zero`."""
    if zero is None:
        return None
    day = (t - zero) / DAY

    def at(d):
        return zero + int(d * DAY) if day >= d else None
    good = play == "pass"
    if name == "surface_fire":
        return {"fire": {"now": 0 if day >= 2 else 20, "most": 4 if play == "void" else 40, "out_at": at(2)}}
    if name == "thief":
        return {"thief": {"moved": 0 if play == "void" else int(min(60, day * 60))}}
    if name == "patient":
        if play == "void":
            return {"patient": {"bed": False, "woke_at": at(0.5), "thirst": 50000}}
        return {"patient": {"bed": day >= 1 and good, "bed_at": at(1) if good else None, "water_at": at(4) if good else None,
                            "water_from": 54800, "thirst": 0 if good and day >= 4 else 50000 + int(day * DAY)}}
    if name == "bodies":
        n = 0 if play == "void" else 5
        left = 5 if day < 2 or not good else 0
        return {"bodies": {"n": 5, "laid": n, "left": left if n else 0, "stored": 5 - left, "clear_at": at(2) if good else None}}
    return {}
