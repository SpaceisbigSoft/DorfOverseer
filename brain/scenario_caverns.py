"""(0.110 5.8, 5.9) The caverns on the bench (merged into scenario_defs, as scenario_beast is).

    cavern_open  best on a copy whose way is part built (B, 24 Dec: one tile short): the AI finishes it by itself,
                 then a forgotten beast is set down 26-60 tiles beyond its door (0.118g; 8-20 before: nearer than any gate can shut). Pass: the way's gate shut within
                 a day of it and still shut at the end, nobody beyond it, nobody dead
    beast_choke  the way built, then the gallery beside it (its switch on for this copy alone), then a forgotten beast.
                 (0.119) Nothing draws a beast into that tunnel: once shooters stand in the gallery the scene sets it before their
                 openings itself, up to four times. It asks whether bolts kill, not whether a beast comes.
                 Pass: it dies with the squad at the openings; a beast that breathes or webs is void (nobody is let down), and so is
                 one that never stood before an opening
    beast_drop   the way built, then the Drop over its tunnel (its switch on for this copy alone), then a
                 forgotten beast beyond the door, in sight of the Drop's animal if a tile is (0.118: the door is kept
                 open while it is armed; a beast that never had the animal in sight: void). Pass: that beast killed by the FALL, by the Drop's own record

(0.111) `hurry`: the works the AI has ordered there are finished at once by the copy's own DFHack tools
(lua/ai-scenario-hurry.lua), and a great beast already below is taken off first: each scene stands in some
10 to 20 game days, not in a season, and the verdict is there in some ten minutes. A beast still decides by itself
whether it comes. One command each:
    python brain\\scenario_bench.py run --scenario beast_choke --slot-dir ... --game-dir ... --save (fort A or B, a way part built) --out ...

(0.117) beast_choke and beast_drop never share a game: each wants the rock beside the way's one tunnel, so a way has the one or the
other (each has the other's switch off, and scenario_gauntlet refuses the two together).

The Drop's facts (lua/ai-feat-drop.lua bench) call it ready once its slab hangs by the support alone, its
walls stand and it has a bait. A beast that stays below and never comes in is a fail; one dead of
something else is void.
"""

from __future__ import annotations

from scenario_beast import STAY_IN, never_in, note_near
from util import is_int

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "cavern_open": {
        "about": "the AI finishes its cavern way, then a forgotten beast beyond it: the way shut in a day and kept shut, "
                 "nobody beyond it, nobody lost",
        "stage": ("beast_cavern", {"far": True}), "when": {"ready": "cavern_way", "days": 25, "hurry": "way"}, "days": 5,
        "config": {"caverns_lids_on": False},       # (0.113) a fort whose wells open on that cavern never digs the last tile else
        "rule": {"kind": "wayshut", "shut_days": 1, "deaths_max": 0}},
    # (0.119) 45 days, not 35: staged on day 32 the night before, on 28 Dec one day after a void at 35 (its rooms begun on day 22)
    "beast_drop": {
        "about": "the AI builds the Drop over its cavern way, then a forgotten beast beyond the door: killed by the falling "
                 "slab within 14 days, nobody lost",
        "stage": ("beast_cavern", {"near": "drop"}), "when": {"ready": "drop", "days": 45, "hurry": "drop"}, "days": 14,
        "config": {"caverns_lids_on": False, "drop_on": True, "drop_min_citizens": 7, "caverns_choke_on": False, **STAY_IN},      # (0.118d: no squad at it)
        "rule": {"kind": "dropfall", "deaths_max": 0, "asks_first": True}},
    "beast_choke": {
        "about": "the AI digs a gallery beside its cavern way, then a forgotten beast beyond the door: shot dead from behind the "
                 "openings within 14 days, nobody lost",
        "stage": ("beast_cavern", {"quiet": True, "lead": True}), "when": {"ready": "choke", "days": 30, "hurry": "choke"}, "days": 14,
        "config": {"caverns_lids_on": False, "caverns_choke_on": True, "caverns_choke_min_citizens": 7, "drop_on": False,
                   # (0.118g) the lure's pocket opens the way for days from the seventh on, its drawbridge down: no gallery then
                   "rules.lure_beasts": False},
        "rule": {"kind": "chokekill", "deaths_max": 0, "asks_first": True}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def waits_for(key: str, f: dict) -> str:
    """(0.118d) What a work over the cavern way waits for while it has no place of its own yet, "" for any other. The Drop's void of 27 Dec
    said "(none)": the Drop was never begun, for the way under it never got its door."""
    d = f.get(key) if isinstance(f, dict) else None
    if key == "bait" and isinstance(d, dict):
        return _prey_words(d)
    if key not in ("drop", "choke") or isinstance(d, dict) and d.get("state") not in (None, "none", "waiting"):
        return ""
    what = {"drop": "the Drop", "choke": "the gallery"}[key]
    w = _facts(f, "cavern_way")
    if w is None:
        return f"{what} is not begun, and the cavern way could not be read"
    if w["state"] == "none":
        return f"{what} is not begun: the AI has planned no cavern way"
    if w["state"] != "ready":
        n = w.get("doors_free")
        step = str(w["state"]).replace("_", " ")
        return (f"{what} is not begun: the cavern way is not ready, its step: {step}"
                + (f", {n} door(s) free in store" if is_int(n) else ""))
    return f"{what} is not begun though the cavern way is ready: the AI has not asked for it" + (
        f" ({d['why']})" if isinstance(d, dict) and d.get("why") else "") + _gate_words(w)


def _gate_words(w: dict) -> str:
    """(0.119) How the way's gate stands: the gallery's and the Drop's builders wait while it is open for its own work."""
    if not w.get("gate"):
        return ""
    n = w.get("beyond")
    return f"; its gate {w['gate']}" + (f" for {w['open_for']}" if w.get("open_for") else "") + (f", {n} beyond it" if is_int(n) else "")


def _prey_words(d: dict) -> str:
    """(0.119) The bait room lacks its animal alone. 28 Dec: void after 60 days at `prey`, and nothing said which of the two it was."""
    if d.get("state") != "building" or d.get("stage") != "prey" or d.get("wait"):
        return ""
    return ("the bait room is built and has no animal: none to spare in the fort (grown, tame, nobody's pet, no grazer, three of its kind)" if d.get("no_animal")
            else "the bait room is built and has no animal: one is to spare, and the AI has not given it to the chain (an alarm, a danger or an open way in)")


def _facts(f: dict, key: str) -> dict | None:
    d = f.get(key) if isinstance(f, dict) else None
    return d if isinstance(d, dict) and d.get("state") else None


def note(tr, f: dict, t: int) -> None:
    kind = tr.rule["kind"]
    if kind == "wayshut":
        w, got = _facts(f, "cavern_way"), getattr(tr, "way", None)
        if got is not None:
            got["now"] = got["beyond"] = None       # (r2) this look's own, never an earlier one's
        if got is not None and w is not None and w.get("shut") is False and "resolved" not in tr.steps:
            got["left"] = None                       # (open: a count of before the next shutting says nothing of it)
        elif got is not None and w is not None and is_int(w.get("beyond")) and (
                "resolved" not in tr.steps or tr.steps["resolved"] == tr.now and w.get("shut") is not False):
            got["left"] = w["beyond"]                # (0.117) who was beyond while the beast was about, and at the look it was gone (if not opened again by then)
        if w is None or "resolved" in tr.steps:      # (the beast gone: the way may open again)
            return
        if got is None:
            got = tr.way = {"shut_at": None, "open_at": None, "open_late": False, "beyond": None, "left": w["beyond"] if is_int(w.get("beyond")) and w.get("shut") is not False else None}
        shut = w.get("shut")
        if shut is True and got["shut_at"] is None:
            got["shut_at"] = tr.day()
            tr.note("the cavern way is shut", beyond=w.get("beyond"))
        if shut is False:
            got["open_at"] = tr.day()
        if shut is False and tr.day() > tr.rule["shut_days"]:
            if not got["open_late"]:
                tr.note("the cavern way stands open with the beast about")
            got["open_late"] = True
        got["now"], got["beyond"] = shut, w.get("beyond")
    elif kind == "chokekill":
        _note_choke(tr, f)
    elif kind == "dropfall":
        d = _facts(f, "drop")
        if d is None:
            return
        got = getattr(tr, "drop", None)
        if got is None:
            got = tr.drop = {"armed": False, "in": False, "result": None, "cause": None, "why": None}
        if d["state"] == "armed" and not got["armed"]:
            got["armed"] = True
            tr.note("the Drop is armed", bait=d.get("bait"))
        got["why"] = d.get("arm_why") or d.get("why")
        if d["state"] == "armed":                    # (0.118o: open to it before it was armed is no trial of the Drop)
            note_near(got, tr, d)
        inside = d.get("inside")
        if set(inside if isinstance(inside, list) else []) & set(tr.staged) and not got["in"]:
            got["in"] = True
            tr.note("the beast is in the cavern way's tunnel")
        fired = d.get("fired") if isinstance(d.get("fired"), dict) else {}
        if fired.get("beast") in tr.staged and fired.get("result") and fired["result"] != got["result"]:
            got.update({"in": True, "result": fired["result"], "cause": fired.get("cause")})
            tr.note(f"the slab's fall: {fired['result']}", fell_ticks=fired.get("fell_ticks"),
                    killed_ticks=fired.get("killed_ticks"), pulls=fired.get("pulls"), cause=fired.get("cause"))


def _note_choke(tr, f: dict) -> None:
    c = _facts(f, "choke")
    if c is None:
        return
    got = getattr(tr, "choke", None)
    if got is None:
        got = tr.choke = {"manned": None, "near": False, "unsafe": None, "fight": None}
    if c.get("target"):
        got["near"] = True
    got["unsafe"] = c.get("unsafe") or got["unsafe"]
    there = bool(c.get("hatch")) and c.get("hatch_for") == "fight" and (c.get("manned") or 0) > 0
    if "resolved" not in tr.steps or there and tr.steps["resolved"] == tr.now:      # (or came between two looks, and are there at its end)
        got["there"] = there                         # (0.117: at the last look before its end, not once upon a time)
    if there and got["manned"] is None:
        got["manned"] = tr.day()
        tr.note("the squad is down by the gallery", manned=c.get("manned"))
    if got["manned"] is not None and "resolved" not in tr.steps and there != got.get("down", True):      # (0.118d) each going and coming
        tr.note("the squad is at the gallery again" if there else "nobody shoots from the gallery any more", target=bool(c.get("target")))
    if got["manned"] is not None:
        got["down"] = there
    if is_int(c.get("led")) and c["led"] > got.get("led", 0):
        got["led"] = c["led"]
        tr.note("the scene set the beast before the gallery's openings", times=c["led"], manned=c.get("manned"))
    got["lead_error"] = c.get("lead_error") or got.get("lead_error")
    w = c.get("fight")
    if isinstance(w, dict) and w.get("id") in tr.staged:
        if w.get("tunnel") and not (got["fight"] or {}).get("tunnel"):
            tr.note("the beast is in the cavern way's tunnel", manned=c.get("manned"), wounds=w.get("wounds"))
        got["fight"] = dict(w)


def _gallery_said(got: dict) -> str:
    """(0.118d) What the gallery's own watcher counted, a look each 100 ticks while its hatch is open for the squad: the bench's
    looks and the squad's first day said "stood there from day 0.49" of one called up on day 2."""
    w = got.get("fight")
    if not w:
        return f"the squad was first there on day {got['manned']}" + ("" if got.get("there") else ", and not at the last look")
    return (f"the squad was there from day {got['manned']}, at {w.get('manned')} of {w.get('looks')} looks ({w.get('most')} shooters at most); the beast stood in "
            f"the tunnel at {w.get('tunnel')}, before an opening at {w.get('front')}, with shooters there at {w.get('both')}; "
            f"{w.get('wounds', 'unread')} wounds, {w.get('ours', 'unread')} of them by the fort's own{_led_said(got)}")


def _led_said(got: dict) -> str:
    return (f"; the scene set it before the openings {got['led']} time(s)" if got.get("led") else "") + (
        f"; the scene could not: {got['lead_error']}" if got.get("lead_error") else "")


def _chokekill(tr, rule: dict, final: bool):
    got = getattr(tr, "choke", None)
    if got is None:
        return ("void", ["the gallery could not be read after the staging"]) if final or tr.day() > 1 else None
    if "resolved" in tr.steps:
        if set(tr.over.values()) != {"dead"}:
            return "void", ["the beast left or was caught: not shot"]
        if got["manned"] is None or tr.day(tr.steps["resolved"]) < got["manned"]:
            return "void", ["the beast died with nobody seen in the gallery: not known to be shot"]
        # (0.118y) a squad whose bolts are shot comes up and another takes its place: the beast may bleed to death between the two
        w = got["fight"] or {}
        if got.get("there") is False and not ((w.get("both") or 0) > 0 and (w.get("ours") or 0) > 0):
            return "void", ["the squad had left the gallery before the beast died: not known to be shot from the openings"]
        rows = [x for x in tr.last.get("staged") or [] if isinstance(x, dict) and x.get("id") in tr.staged]
        by, of = {x.get("ended_by") for x in rows}, ", ".join(sorted({str(x.get("ended_of")) for x in rows}))
        if by != {"archer"}:                     # (0.117) not the archers' unless the game names one of them, or a bolt
            return "void", [f"the beast died with the squad at the openings, but not known to be shot: {of}, by {', '.join(sorted(map(str, by)))}"]
        return "pass", [f"the beast was shot from the openings, manned since day {got['manned']} ({of}){_led_said(got)}"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    if got["manned"] is None and got["unsafe"]:
        return "void", [f"no squad was let down, rightly: {got['unsafe']}"]
    # (0.119) 28 Dec, twice a fail with no bolt shot: the beast was never before an opening, so nothing was asked of the squad
    w = got["fight"] or {}
    if got["manned"] is not None and w.get("looks") and w.get("front") == 0:
        return "void", ["the beast never stood before an opening, no bolt could be shot at it: not tested; " + _gallery_said(got)]
    return "fail", ["the beast lives; " + (_gallery_said(got) if got["manned"] is not None else
                                           "it was near the way and no squad came" if got["near"] else "it never came near the way")]


def _wayshut(tr, rule: dict, final: bool):
    got = getattr(tr, "way", None)
    if got is None:
        return ("void", ["the cavern way could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["open_late"]:
        return "fail", [f"the cavern way was open more than {rule['shut_days']} day(s) after the beast came"]
    gone = "resolved" in tr.steps
    if gone and tr.day(tr.steps["resolved"]) < 1:
        return "void", ["the beast was gone within a day: nothing was tested"]
    if not final and not gone:
        return None
    if got["shut_at"] is None:
        return "void", ["the way was never read shut"]
    if got["shut_at"] > rule["shut_days"]:
        return "void", [f"the way was shut between day {got['open_at'] or 0} and day {got['shut_at']}: whether within "
                        f"{rule['shut_days']} is not known"]
    if gone and got["left"] is None:
        return "void", ["who was beyond the way when the beast was gone could not be read"]
    if gone and got["left"]:
        return "fail", [f"{got['left']} citizen(s) were shut in beyond the way with the beast until it was gone"]
    if gone:
        return "pass", [f"the way was shut on day {got['shut_at']} and until the beast was gone"]
    if got.get("now") is not True or not isinstance(got["beyond"], int):
        return "void", ["whether the way is shut, or who is beyond it, could not be read at the end"]
    if got["beyond"]:
        return "fail", [f"{got['beyond']} citizen(s) shut in beyond the way with the beast"]
    rows = {x.get("id"): x for x in tr.last.get("staged") or [] if isinstance(x, dict)}
    if tr.lost() or any((rows.get(i) or {}).get("reach") is None for i in tr.staged if i not in tr.over):
        return "void", ["whether the beast can walk into the fort could not be read at the end"]
    if not tr.sealed_now():
        return "fail", ["the way is shut, but the beast can walk into the fort by another"]
    if tr.swim_unread():
        return "void", ["whether the beast can swim into the fort is not known: " + "; ".join(tr.swim_unread())]
    return "pass", [f"the way was shut on day {got['shut_at']} and stayed shut, nobody beyond it, no other way in"]


def _dropfall(tr, rule: dict, final: bool):
    got = getattr(tr, "drop", None)
    if got is None:
        return ("void", ["the Drop could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["result"] == "killed":
        cause = str(got["cause"] or "").replace("_", "")
        if not cause:
            return "void", ["the beast died as the slab fell, but of what could not be read"]
        if cause != "CAVEIN":
            return "void", [f"the beast died as the slab fell, but of something else ({got['cause']})"]
        return "pass", [f"killed by the Drop's slab by day {tr.day()}"]
    if "resolved" in tr.steps:
        if tr.now - tr.steps["resolved"] < DAY and not final:
            return None                         # (the fall's own result is written up to 600 ticks later)
        return "void", ["the beast was gone, and not by the fall: the Drop was not what did it"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    if got["result"]:
        return "fail", [f"the slab was sprung on the beast and did not kill it ({got['result']})"]
    if not got["armed"]:
        return "fail", [f"the Drop was never armed for the beast ({got['why'] or 'no reason told'})"]
    if got["in"]:
        return "fail", ["the beast was in the tunnel and the slab was never sprung"]
    return never_in(got, f"the Drop stood armed and the beast never came in, in {tr.day():.0f} days")


KINDS = {"wayshut": _wayshut, "dropfall": _dropfall, "chokekill": _chokekill}


def fake_script(name: str, play: str) -> dict:
    """A made-up run's story (scenario_fake)."""
    s = {"place": True, "die": [], "room": 3, "lured": 2, "shut": 0.4, "sealed": name == "cavern_open"}
    if play == "fail":
        s.update({"cavern_open": {"shut": None}, "beast_drop": {"lured": None}, "beast_choke": {"lured": None}}[name])
    elif play == "void":
        s["room"] = None
    return s


def fake(name: str, ready: bool, shut: bool, fell: bool, staged: list) -> dict:
    return {"cavern_way": {"state": "ready" if ready else "breach", "shut": shut or not staged, "beyond": 0},
            "choke": {"state": "ready" if ready else "building", "stage": "ready" if ready else "carve",
                      **({"target": {"id": staged[0]}, "hatch": True, "hatch_for": "fight", "inside": 5, "manned": 5} if staged else {})},
            "drop": {"state": ("resting" if fell else "armed" if staged else "ready") if ready else "building", "stage": "ring",
                     "inside": staged if fell else [], "bait": "animal",
                     "fired": {"beast": staged[0], "result": "killed", "cause": "CAVEIN", "fell_ticks": 4, "pulls": 1}
                     if fell else None}}
