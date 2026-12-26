"""What the fort is thinking, in plain words: logs/thinking.json, rewritten each cycle
by the overseer (brain/features/f_sixpage.py) and read by the six-fort page
(brain/watch_page.py). Nothing here changes a plan or asks the game anything: it reads
the cycle's report, the proposals as planned and the answers to what was done.

    note_plan(s, memory, proposals, now)   # the end of plan(): what it wants, most urgent first
    note_held(held)                        # what select() held back, "rule: why" (its own words)
    note_did(action, reply, now)           # each action answered
    write(s, memory)                       # the next cycle's start: the file

The file (SCHEMA 1): {v, written, fort, world, run, date, vitals, danger, moods, season,
goals: [{goal, do, why, state}], did: [{do, why, ok, error, date}], holds: [{goal, want, why}],
next: [goal]}. goals[].state is "did", "holding" or "next". A number that couldn't be read
is null, and danger.known is false when the report's threats couldn't be read: never "safe".

The plan and the answers are of the cycle before the one that writes the file (the
hooks' order); the vitals and the danger are of the cycle that writes it. All of it is
kept in the running program only, never in the save.
"""

from __future__ import annotations

import json
import re
import time
from collections import deque
from pathlib import Path

from util import as_dict as _d, as_list as _l

SCHEMA = 1
FILE = "thinking.json"
DAY = 1200
YEAR = 336 * DAY
KEEP_DID, KEEP_GOALS, KEEP_HOLDS, KEEP_NEXT = 8, 8, 5, 6
STRESS = ("miserable", "very_unhappy", "unhappy", "fine", "content", "happy", "ecstatic")
# chores nobody watches: never a goal, never "what it just did"
CHORES = {"alerts", "census", "entrances", "water", "scan_entrances", "survey_water", "dismiss_alerts", "traffic_paint",
          "break_fights", "unstick_uniforms", "shelter_pick", "stray_gear", "free_stray_gear", "order_slots",
          "approve_orders", "dead_units", "orphan_jobs", "clear_orphan_jobs", "seed_reserve", "herd_breeders",
          "paint_traffic", "cancel_work_order", "meal_drink", "meal_cheap", "kitchen_drinks", "kitchen_cheap", "hospital_cap", "hospital_stock"}

LIVE: dict = {}


def reset() -> None:
    LIVE.clear()
    LIVE.update(run=None, plan=[], held=None, acted={}, did=deque(maxlen=KEEP_DID))


reset()


def _n(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _bad(s: dict, name: str) -> bool:
    """The report's section is missing or failed (normalize lists failures in _errors)."""
    v = s.get(name)
    return v is None or name in _names(s.get("_errors")) or (isinstance(v, dict) and "error" in v)


def _names(v):
    return v if isinstance(v, (list, tuple, set, frozenset, dict)) else ()


# --- words ----------------------------------------------------------------------------

def _plural(m) -> str:
    n, mid, word = m.group(1), m.group(2), m.group(3)
    if n != "1":
        word = word[:-1] + "ies" if re.search(r"[^aeiou]y$", word) else word + "s"
    return f"{n}{mid} {word}"


def several(text: str) -> str:
    """(0.112) "8 weapon trap(s)" as "8 weapon traps", "59 legendary dwarf(s)" as "59 legendary dwarves"."""
    if "(s)" not in text:
        return text
    t = re.sub(r"\b(\d+)((?: [a-z-]+){0,2}) ([A-Za-z]+)\(s\)", _plural, text)
    return re.sub(r"\bdwarfs\b", "dwarves", t.replace("(s)", "s"))


PLAINER = (
    (r"leaned by (\w+) [+-]\d+", lambda m: f"the fort leans to {m.group(1).lower()}"),
    (r"\border \d+ x milk creature\b", "milk the animals"),
    (r"\border (\d+) x coke (\w+)", r"make coke from \1 \2"),
    (r"\b(?:(?:, | and )?squad \d+)+(?: and \d+ more)?", 
     lambda m: "the squads" if m.group(0).count("squad") > 1 else "a squad"),
    (r"\s+(?:at|in|of) (?:site|zone|project|building) #?\d+\b", ""),
    (r"\blevel #?\d+(?= before the rest)", "a level"),
    (r"\s*#\d+\b", ""),
    (r"\b0 (?:civilians|soldiers)[^,:;]*, ", ""),
    (r"\bfor \d+ cycles and (\d+)\+ days", r"for \1 days"),
    (r"\b1 more dwarves\b", "1 more dwarf"),
    (r"\bdwarfs\b", "dwarves"),
    (r"\bPLANT\b", "planting"),
    (r"\b[A-Z]{4,}(?: [A-Z]{4,})*\b", lambda m: m.group(0).lower()),
)


def plain(text, most: int = 150) -> str:
    """The planner's sentence for a reader across the room: no brackets, no tile numbers,
    "3 day(s)" as "3 days", cut at a word."""
    t = " ".join(str(text or "").replace("\u25d9", " ").split())
    t = re.sub(r"\b(\d+)((?: [a-z-]+){0,2}) ([A-Za-z]+)\(s\)", _plural, t)
    t = re.sub(r"\(s\)", "s", t)
    for _ in range(3):
        t = re.sub(r"\s*\([^()]*\)", "", t)
    t = re.sub(r"\s*\([^()]*$", "", t)                             # a bracket a cut left open
    t = re.sub(r"\s+at x-?\d+ y-?\d+(?: z-?\d+)?|\s+x-?\d+ y-?\d+(?: z-?\d+)?", "", t)
    t = re.sub(r"(?<=[A-Za-z])_(?=[A-Za-z])", " ", t)
    for pattern, words in PLAINER:                                 # (0.108.1) numbers and names only the AI uses
        t = re.sub(pattern, words, t)
    t = re.sub(r"\b(?:[A-Z][a-z]+){2,}\b", lambda m: re.sub(r"(?<!^)(?=[A-Z])", " ", m.group(0)).lower(), t)   # EatGoodMeal
    t = re.sub(r"\s+([,;:.])", r"\1", t).strip(" ;,:")
    if len(t) > most:
        cut = t[:most]
        at = max(cut.rfind("; "), cut.rfind(": "), cut.rfind(". "))
        t = cut[:at] if at > most * 0.5 else cut.rsplit(" ", 1)[0].rstrip(" ,;:") + "\u2026"
    return t


def goal_of(rule: str, action: dict) -> str:
    """The goal a rule works toward, in the agenda's words; without one, the step itself."""
    try:
        from planner_core import AGENDA_THEMES
        return AGENDA_THEMES.get(rule) or do_words(action)
    except Exception:  # noqa: BLE001
        return do_words(action)


def do_words(action: dict) -> str:
    try:
        from overseer_words import short
        return plain(short(action), 110)
    except Exception:  # noqa: BLE001
        return str(_d(action).get("type") or "something").replace("_", " ")


MAD = {"melancholy", "raving", "berserk", "insane"}
QUEUE = "queue"        # held only because the cycle has room for a few steps: next in line
QUIET = "quiet"        # held because it was done a moment ago


def hold_words(why: str, refused: str | None = None) -> tuple[str, str]:
    """(kind, plain words) of one of select()'s hold reasons; kind "queue", "quiet" or "hold"."""
    w = str(why or "")
    if re.search(r"action limit|already acted this cycle|a cycle; this one waits its turn", w):
        return QUEUE, "next in line: only a few steps are taken at a time"
    if "waiting for its cooldown" in w:
        return QUIET, "it did this a short while ago and lets it work first"
    m = re.search(r"the game refused it (\d+) time\(s\) in a row; tries again in (\d+) day", w)
    if m:
        n, d = int(m.group(1)), int(m.group(2))
        if refused and re.search(r"nothing to do|is built|already|no longer needed", refused):
            return QUIET, "there is nothing left to do for it now"
        said = f"the game said no{f' {n} times' if n > 1 else ''}"
        if refused:
            said += f" ({plain(refused, 90)})"
        return "hold", f"{said}; next try in {d} day{'s' if d != 1 else ''}"
    m = re.search(r"it would use up (?:the )?(.+? kept for strange moods)", w)
    if m:
        return "hold", f"the {plain(m.group(1))} must stay in store"
    m = re.search(r"got stuck and was cancelled (\d+) day\(s\) ago; tried again after (\d+) day", w)
    if m:
        left = max(1, int(m.group(2)) - int(m.group(1)))
        return "hold", f"the last order for it got stuck; next try in {left} day{'s' if left != 1 else ''}"
    m = re.search(r"order was cancelled as stuck (\d+) day\(s\) ago.*?(?:or )?in (\d+) day", w)
    if m:
        return "hold", (f"the last order for it got stuck {m.group(1)} days ago; again when the missing thing "
                        f"comes, or in {m.group(2)} days")
    m = re.search(r"^held: [^:]{1,60}: (.+?)(?: x(\d+))?; asks again in (\d+) day", w)
    if m:                                     # (0.112) the planner's own form: "held: trim gathering: # of the # ...: x6; asks again in 178 day(s)"
        what = plain(re.sub(r"#(?: of the #)?\s*", "", m[1]), 100)
        n = int(m[2] or 1)
        return "hold", (f"{'tried ' + str(n) + ' times' if n > 1 else 'tried'}, and it did not help ({what}); "
                        f"next try in {m[3]} day{'s' if m[3] != '1' else ''}, sooner if the fort changes")
    return "hold", plain(w, 150)


# --- the hooks' notes -------------------------------------------------------------------

def note_plan(s: dict, memory, proposals: list, now: int) -> None:
    """The plan as it stands at its end: rule, action, reason, most urgent first."""
    run = _d(s.get("fort")).get("fort_run") or _d(s.get("fort")).get("world")
    if run != LIVE.get("run"):
        reset()
        LIVE["run"] = run
    LIVE["held"], LIVE["acted"], LIVE["now"] = None, {}, now
    LIVE["plan"] = [(p.rule, p.action, p.reason, p.priority, _waits(p, memory, now))
                    for p in sorted(proposals, key=lambda p: p.priority)]


def _waits(p, memory, now: int) -> tuple[str | None, str | None]:
    """(hold reason known from memory, what the game last said): without select()'s own
    list, only what the memory itself proves is said."""
    try:
        from planner_core import refusal_key, cooldown_key, NO_COOLDOWN, PLANNER_CONFIG, COOLDOWN_KEYS
        r = _d(_d(getattr(memory, "refusals", None)).get(refusal_key(p)))
        said = r.get("why") if isinstance(r.get("why"), str) else None
        if isinstance(r.get("until"), int) and r["until"] > now and int(r.get("n") or 0) > 0:
            return (f"the game refused it {r['n']} time(s) in a row; tries again in "
                    f"{max(1, (r['until'] - now) // DAY)} day(s)"), said
        last = _d(getattr(memory, "last_fired", None)).get(cooldown_key(p))
        cd = PLANNER_CONFIG.get(COOLDOWN_KEYS.get(p.rule, f"{p.rule}_cooldown_ticks"),
                                PLANNER_CONFIG["rule_cooldown_ticks"])
        if p.rule not in NO_COOLDOWN and isinstance(last, int) and 0 <= now - last < cd:
            return "waiting for its cooldown", said
        return None, said
    except Exception:  # noqa: BLE001  (words only)
        return None, None


def note_held(held) -> None:
    """select()'s own list for this cycle: "rule: why"."""
    out: dict[str, list] = {}
    for h in held or []:
        rule, sep, why = str(h).partition(": ")
        if sep:
            out.setdefault(rule, []).append(why)
    LIVE["held"] = out


def note_did(action: dict, reply: dict, now: int) -> None:
    """One action answered: what, why (the plan's reason for it), how it went."""
    if not isinstance(action, dict):
        return
    plan = LIVE.get("plan") or []
    i = next((i for i, p in enumerate(plan) if p[1] is action), None)
    if i is None:
        i = next((i for i, p in enumerate(plan) if p[1].get("type") == action.get("type")
                  and i not in LIVE["acted"]), None)
    reply = _d(reply)
    ok = reply.get("ok")
    if i is not None:
        LIVE["acted"][i] = ok
    rule = plan[i][0] if i is not None else ""
    if rule in CHORES or action.get("type") in CHORES:
        return
    d = {"do": do_words(action), "why": plain(plan[i][2], 170) if i is not None else "", "ok": ok, "tick": now}
    if ok is not True:
        d["error"] = plain(reply.get("error"), 110)
    did = LIVE["did"]
    same = next((x for x in did if x["do"] == d["do"]), None)
    if same is not None:
        did.remove(same)
        d["times"] = same.get("times", 1) + 1
    did.append(d)


# --- the file --------------------------------------------------------------------------------

def vitals(s: dict) -> dict:
    """The numbers the page shows; null for what couldn't be read."""
    out = {"people": None, "adults": None, "children": None, "stress": None, "drink_each": None,
           "meals_each": None, "soldiers": None, "armed": None, "on_duty": None, "hurt": None, "wealth": _n(s.get("wealth"))}
    if not _bad(s, "dwarves"):
        dw = _d(s["dwarves"])
        from fort_people import fort_people
        out.update(people=_n(fort_people(s)), adults=_n(dw.get("adults")), children=_n(dw.get("children")),
                   hurt=_n(dw.get("needs_medical_care")))
        st = _d(dw.get("stress"))
        if st:
            out["stress"] = [int(_n(st.get(k)) or 0) for k in STRESS]
    pop = out["people"]
    if pop and not _bad(s, "stocks"):
        st = _d(s["stocks"])
        for k, key in (("drink_each", "drink"), ("meals_each", "prepared_meals")):
            if _n(st.get(key)) is not None:
                out[k] = round(st[key] / pop, 2)
    if not _bad(s, "military"):
        g = _d(_d(s["military"]).get("gear"))
        for k in ("soldiers", "armed", "on_duty"):
            out[k] = _n(g.get(k))
        if out["soldiers"] is None:
            out["soldiers"] = _n(_d(s["military"]).get("soldiers"))
    return out


def danger(s: dict) -> dict:
    """{known, level 0-3, why: [plain words]}: 3 = something can reach the dwarves or they
    fight each other, 2 = an enemy, a siege or the alarm, 1 = something is about but held off."""
    why: list[tuple[int, str]] = []
    known = not _bad(s, "others_on_map")
    o = _d(s.get("others_on_map")) if known else {}
    listed = [] if o.get("threats") == {} else o.get("threats")          # an empty Lua table can come as {}
    threats = [t for t in _l(listed) if isinstance(t, dict)]
    count = _n(o.get("threats_that_can_reach_dwarves"))
    known = (known and isinstance(listed, list) and len(threats) == len(listed)
             and (count is not None or all(isinstance(t.get("can_reach_dwarves"), bool) for t in threats)))
    reach = [t for t in threats if t.get("can_reach_dwarves") is True]
    n = max(len(reach), int(count or 0))

    def who(ts):
        names: list[str] = []
        for t in ts:
            name = plain(t.get("name") or t.get("kind") or "something", 60)
            if name not in names:
                names.append(name)
        return ", ".join(names[:2]) + (f" and {len(names) - 2} more" if len(names) > 2 else "")
    if n:
        why.append((3, f"{who(reach) or f'{n} enemies'} can reach the dwarves"))
    others = [t for t in threats if t not in reach]
    inv = [t for t in others if t.get("invader")]
    great = [t for t in others if t.get("great_danger") and not t.get("invader")]
    if inv or (_d(s.get("disposal")).get("siege") and not n):
        why.append((2, f"under siege: {who(inv)}" if inv else "under siege"))
    if great:
        why.append((2, f"{who(great)} is on the map"))
    if s.get("civ_alert") is True:
        why.append((2, "the alarm is up: everyone inside"))
    if not known:
        why.append((0, "the report's threats couldn't be read"))
    t = _d(s.get("tantrums"))
    from planner_military_weres import berserk_unseen, loose_berserk      # (0.115) not one shut in their cell
    berserk = loose_berserk(s)
    if any(not b.get("changed") for b in berserk) or berserk_unseen(s):
        why.append((3, "a dwarf has gone berserk"))
    elif berserk:
        why.append((3, "one of the fort's own is a werebeast now"))
    if _n(t.get("loose")):
        why.append((2, f"{t['loose']} dwarf{'' if t['loose'] == 1 else 's'} throwing tantrums"))
    if _n(_d(s.get("hazards")).get("fires")):
        why.append((2, "something is burning"))
    rest = [x for x in others if x not in inv and x not in great]
    unsure = [t for t in rest if t.get("can_reach_dwarves") is not False]
    if unsure and not n:
        why.append((2, f"{who(unsure)} about: whether it can reach the dwarves isn't known"))
    elif rest and not n:
        why.append((1, f"{who(rest)} about, kept off for now"))
    why.sort(key=lambda x: -x[0])
    return {"known": known, "level": max([x[0] for x in why], default=0), "why": [x[1] for x in why][:4]}


def moods(s: dict) -> list[dict]:
    out = []
    for m in _l(_d(s.get("moods")).get("list")):
        if isinstance(m, dict) and m.get("name"):
            have, need = _n(m.get("items_have")), _n(m.get("items_needed"))
            out.append({"name": m["name"], "mood": str(m.get("mood") or "").lower(),
                        "mad": str(m.get("mood") or "").lower() in MAD, "shop": m.get("workshop"),
                        "have": have, "need": need, "unit_id": m.get("unit_id")})
    return out[:3]


def season(memory) -> dict | None:
    """The season's heart's desire (brain/season.py): {goal, why}."""
    c = _d(_d(getattr(memory, "culture", None)).get("season_choice"))
    choice = str(c.get("choice") or "")
    if ":" not in choice:
        return None
    kind, _, what = choice.partition(":")
    what = what.replace("_", " ")
    goal = f"raise {'an' if what[:1] in 'aeiou' else 'a'} {what}" if kind == "raise" else f"put {what} first"
    if what.endswith("s") and kind == "raise":
        goal = f"raise new {what}"
    return {"goal": goal, "why": plain(re.sub(r"leaned by (\w+) \+\d+", lambda m: f"the fort leans to {m.group(1).lower()}", str(c.get("why") or "")), 170)}


def _views() -> tuple[list, list, list]:
    """(goals, holds, next) of the last plan."""
    held = LIVE.get("held")
    left = {k: list(v) for k, v in (held or {}).items()}
    goals, holds, nxt, seen, held_seen = [], [], [], {}, set()
    for i, (rule, action, reason, _prio, (known, said)) in enumerate(LIVE.get("plan") or []):
        goal, state, why = goal_of(rule, action), "next", None
        if i in LIVE["acted"]:
            state = "did" if LIVE["acted"][i] is True else "holding"
            why = None if state == "did" else ("hold", "the game didn't take the order just now")
        elif held is not None:
            words = left.get(rule) or []
            why = hold_words(words.pop(0), said) if words else None
        elif known:
            why = hold_words(known, said)
        if rule in CHORES or action.get("type") in CHORES:
            continue
        if why and why[0] == "hold":
            state = "holding"
            if goal not in held_seen:
                held_seen.add(goal)
                holds.append({"goal": goal, "do": do_words(action), "want": plain(reason, 130), "why": why[1]})
        elif why and why[0] == QUIET:
            state = "did"
        elif state == "next" and goal not in nxt:
            nxt.append(goal)
        if goal in seen:
            if state == "did":
                seen[goal]["state"] = "did"
            continue
        g = {"goal": goal, "do": do_words(action), "why": plain(reason, 170), "state": state}
        seen[goal] = g
        goals.append(g)
    return goals[:KEEP_GOALS], holds[:KEEP_HOLDS], [x for x in nxt if x not in [g["goal"] for g in goals[:KEEP_GOALS]]][:KEEP_NEXT]


def build(s: dict, memory, now_s: float | None = None) -> dict:
    f, d = _d(s.get("fort")), _d(s.get("date"))
    if (f.get("fort_run") or f.get("world")) != LIVE.get("run"):
        reset()                          # another run's plan and answers are not this one's
    goals, holds, nxt = _views()
    return {"v": SCHEMA, "written": time.time() if now_s is None else now_s, "fort": f.get("name"),
            "world": f.get("world"), "run": f.get("fort_run"),
            "date": {k: d.get(k) for k in ("day", "month", "season", "year", "tick")},
            "vitals": vitals(s), "danger": danger(s), "moods": moods(s), "season": season(memory),
            "goals": goals, "did": list(LIVE["did"])[::-1], "holds": holds, "next": nxt}


def write(s: dict, memory, path: Path | None = None) -> Path:
    from dfhack import logs_dir, write_atomic
    path = path or logs_dir() / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(build(s, memory), ensure_ascii=False))
    return path
