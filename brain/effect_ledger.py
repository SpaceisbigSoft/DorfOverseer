"""(0.110) The effect ledger: did what was ordered also happen?

The bridge's "ok" says that an order was taken. brain/effects says, action by action, what must
be true in a later report and by when. Here each such action done is followed until it is:

    seen     true within its days (and still true `hold_days` later)
    late     true, but only within twice its days
    never    not true after twice its days
    undone   it was true, and two looks running within `hold_days` it no longer was, or three times to and fro
    unknown  no report could tell (nor whether it held)

and every package's measures are read once a game day. Written to <fort's folder>/effects.jsonl
(rotated like the journal), one line each:

    {"kind": "start", "packages": {file: {"n", "title", "on"}}, "broken": {...}}      each start of the overseer
    {"kind": "effect", "file", "package", "action", "what", "class", "rule", "target", "asked", "at", "took", "within", "verdict"}
    {"kind": "day", "m": {file: {measure: number}}}           only what changed; all of it every FULL_DAYS

The same action on the same target asked again while it is followed is one entry ("asked" counts).
Several checks may follow one action (effects.chosen); one that can't tell is silent once another told.
Looks only at full reports, once a game day; a section the brain kept from before the action is no witness. The report as it was before is kept packed, one a day,
and what is still followed outlives a restart (effects-open.json, at most SAVE_S old).
Off: effect_ledger_on.

(0.110, 3.9) One thing steers (effect_holds_on): "never" and "undone" of the actions in HOLD are told to the attempt
ledger (planner_attempts.record_no_effect), which rests that very action on that very target after three such asks,
28 days, then 56, at most HOLD_MAX_DAYS, sooner if the fort changes; a defence step only in peace and for a week. In
HOLD stands only what loses nobody by waiting: no care, food, trade, gate or alarm (nor assign_kit: planner_repeat_holds
judges that one). Asked three times and still not so, it rests before its days are over.
(r3) After such a rest one ask is a trial: the action rests again, twice as long, until it was seen done and stayed so.
A defence step's rest is a week, then two, four...; a danger ends it (planner_refusal_streak), and so does a change of
what it hangs on (planner_attempts.fingerprint). Squads are filled and made without a rest while there is no guard of 3.
(0.111) What the AI did itself since is no witness (_since): an order it took off the list is not "worked", thirst it set
back by DFHack is no drink, bodies that crumbled were not carried off. A setting has one last word (SUBJECT): the older
ask ends when a newer one says otherwise, and is judged by what it had shown till then.
Some actions are held in one use of theirs only: HOLD_WHAT (one effect), HOLD_IF (a mark in the action), HOLD_RULES (one rule's).
"""

from __future__ import annotations

import base64
import json
import re
import time
import zlib
from datetime import datetime

CONFIG = {"effect_ledger_on": True, "effect_holds_on": True, "loops_rest_on": True}
HOLD = frozenset((
    "fix_gear_gaps", "assign_bolts", "assign_quivers", "gear_flasks", "gear_now", "free_stray_gear", "squad_trim", "squad_fill", "make_squad", "squad_barracks", "gear_barracks_move", "gear_bow_barracks", "gear_bolts_sort",
    "fortify_post", "place_siege_shop", "cancel_work_order", "park_project", "orders_first", "prioritize_dig", "free_dig_jobs",
    "pieces_first", "water_work", "fell_near", "wood_focus", "order_instrument", "show_artifact", "place_in_zone",
    "hall_work", "dedicate_spare", "landmark_resume", "renewal_begin", "send_mission", "train_cook", "kitchen_cheap", "kitchen_drinks", "paint_traffic",
    "relieve_haulers", "feeder_pile", "social_places", "tool", "lake_cistern", "melt_spare", "inner_depot", "mission_opts"))
# (0.112, loops_rest_on) what a replay that answers "ok" and changes nothing found asked for half a year on end: the
# bridge's switches and blueprint tiles, uniforms and bolts, books, polish. In 24 looks of the first games all "seen"
HOLD_LOOPS = frozenset(("caverns_switches", "defence_switch", "finished_mode", "unmark_project_dig", "split_bolts", "set_uniform",
                        "library_first", "carry_first", "polish_room", "smooth_tidy"))
LOOP_RULES = frozenset(("works_end", "disposal_outside"))
# ...and of these only this one effect: a level begun three times that never was on the list
HOLD_WHAT = frozenset((("start_project", "the level is on the list"),))
# ...a cavern way's step before the rock is opened, by its own mark: "next" (planner_cavern_way). The rest of that
# action shuts, plugs or lets somebody back in, and never rests
HOLD_IF = {"cavern_way": "next"}
# ...and this rule alone, where others ask the same action for what must not wait (bodies to the dump, the burrow for birds)
HOLD_RULES = frozenset(("disposal_dump_near", "arrivals_leash"))
HOLD_MAX_DAYS = 84
NOT_SEEN = "ordered, but never seen done"
FILE, OPEN_FILE = "effects.jsonl", "effects-open.json"
DAY = 1200
RESTS_DAYS, RESTS_MAX = 336, 200      # a streak in vain is remembered so long; so many of them
OPEN_MAX = 300            # followed at once, a fort
SAVE_S = 120              # (0.111: 600) a run that ended within ten minutes of its start lost all that was still followed
# (0.111) one setting, one last word: the action, and the fields that say whose setting it is
SUBJECT = {"hall_crew": (), "dig_crew": (), "bench_crew": (), "civ_alert": (), "alarm_watch": (), "squad_routine": ("squad_id",),
           "kitchen_skill": (), "smooth_tidy": (), "set_population_cap": (), "mission_opts": (), "social_places": (),
           "stores_fields": (), "weather_burrow": (), "seal_keep": (), "well_shaft": ("project_id",),
           "trade_terms": ()}        # (0.113) told anew each day a caravan is about
DID_DAYS = 120            # what the AI itself did to the orders, the thirsty and the bodies, remembered so long
FULL_DAYS = 28
OLD_DAYS = 7              # so long at least a check waits for a section that is read anew
LOOK_S = 0.15             # a day's looks take no longer: the rest the day after
_FORTS: dict = {}


def switched(cfg, name: str = "effect_ledger_on") -> bool:
    v = (cfg or {}).get(name)
    return CONFIG[name] if v is None else bool(v)


def switch_state(name: str, cfg) -> bool | None:
    """Is this switch on? PLANNER_CONFIG, else its module's own default; None: nobody knows it."""
    v = (cfg or {}).get(name)
    if isinstance(v, bool):
        return v
    try:
        import importlib
        import switches_off
        v = importlib.import_module(switches_off.ELSEWHERE[name]).CONFIG.get(name)
        return v if isinstance(v, bool) else None
    except Exception:  # noqa: BLE001
        return None


class _Witness(dict):
    """A report without the sections from before the action; `asked`: did a check want one of these?"""

    def __init__(self, base: dict, old):
        super().__init__(base)
        self.old, self.asked = old, False

    def get(self, k, default=None):
        self.asked = self.asked or k in self.old
        return super().get(k, default)

    def __getitem__(self, k):
        self.asked = self.asked or k in self.old
        return super().__getitem__(k)

    def __contains__(self, k):
        self.asked = self.asked or k in self.old
        return super().__contains__(k)

    def _all(self):
        self.asked = True                  # (read whole, or copied: nobody knows what it looked for)

    def __iter__(self):
        self._all()
        return super().__iter__()

    def keys(self):
        self._all()
        return super().keys()

    def values(self):
        self._all()
        return super().values()

    def items(self):
        self._all()
        return super().items()

    def copy(self):
        self._all()
        return dict(super().items())


def _view(state: dict) -> dict:
    """The report without the sections that failed (normalize put empty ones there)."""
    bad = state.get("_errors")
    return {k: v for k, v in state.items() if k not in bad} if isinstance(bad, dict) and bad else state


def _ages(state: dict) -> dict:
    """{section: days since the game was read for it}: kept by the brain, or by the bridge's cache."""
    p = state.get("perf") if isinstance(state.get("perf"), dict) else {}
    out: dict = {}
    for k, v in (p.get("cache_age") if isinstance(p.get("cache_age"), dict) else {}).items():
        if isinstance(v, (int, float)):
            out[k] = v
    for k, v in (p.get("kept_age") if isinstance(p.get("kept_age"), dict) else {}).items():
        v = v.get("days") if isinstance(v, dict) else v
        if isinstance(v, (int, float)):
            out[k] = max(v, out.get(k, 0))
    return {k: v for k, v in out.items() if v > 0}


def _tick(state) -> float:
    d = state.get("date") or {}
    return d["year"] * 336 * DAY + d["tick"]


def _day_of(state) -> int | None:
    d = state.get("date") if isinstance(state, dict) else None
    y, t = (d or {}).get("year"), (d or {}).get("tick")
    return y * 336 + int(t) // DAY if isinstance(y, int) and y > 0 and isinstance(t, (int, float)) else None


def _pack(state: dict) -> str:
    return base64.b64encode(zlib.compress(json.dumps(_view(state), default=str).encode("utf-8"), 1)).decode("ascii")


def _unpack(text) -> dict:
    return json.loads(zlib.decompress(base64.b64decode(text)))


def _folder(key):
    import memstore
    return memstore.fort_dir(key)


def _write(key, row: dict) -> None:
    import memstore
    memstore.append_journal(_folder(key) / FILE, {"time": datetime.now().isoformat(timespec="seconds"), **row})


def _fort(key, cfg, day) -> dict:
    f = _FORTS.get(key)
    if f is not None:
        return f
    import effects
    packs = effects.load()
    f = _FORTS[key] = {"packs": packs, "open": [], "snaps": {}, "day": None, "last": {}, "full": None, "saved": time.monotonic(),
                       "by": effects.by_action(packs), "said": [], "rests": {}}
    checks = {(q["file"], e["action"], e["what"]): e for q in packs for e in q["effects"]}
    try:
        kept = json.loads((_folder(key) / OPEN_FILE).read_text(encoding="utf-8"))
        f["snaps"] = {int(k): v for k, v in kept["snaps"].items()}
        f["was"] = kept.get("day") if isinstance(kept.get("day"), int) else None      # (0.118) the last day it looked, before the start
        f["rests"] = {k: v for k, v in (kept.get("rests") or {}).items() if isinstance(v, list) and len(v) == 2}
        f["did"] = [v for v in kept.get("did") or [] if isinstance(v, list) and len(v) == 3]
        for p in kept["open"]:
            e = checks.get((p["file"], p["action"], p["what"]))
            if e and p["at"] in f["snaps"]:
                f["open"].append({**p, "e": e})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        f["snaps"], f["open"] = {}, []
    if effects.BROKEN:
        f["said"].append("Effects: left out, broken: " + "; ".join(f"{k} ({v})" for k, v in sorted(effects.BROKEN.items()))[:600])
    try:
        from expected_bridge import EXPECTED_BRIDGE_VERSION as version
    except Exception:  # noqa: BLE001
        version = None
    on = {}
    for q in packs:
        states = [switch_state(s, cfg) for s in q["switches"]]
        on[q["file"]] = {"n": q["package"], "title": q["title"], "on": False if False in states else True if True in states else None}
    _write(key, {"kind": "start", "day": day, "version": version, "packages": on, "broken": dict(effects.BROKEN)})
    return f


def _target(action: dict) -> str:
    try:
        from planner_attempts import attempt_text
        return attempt_text(action)
    except Exception:  # noqa: BLE001
        return json.dumps(action, sort_keys=True, default=str)


def note_actions(results, state: dict, key, cfg=None) -> int:
    """After a cycle acted: each action done that has an EFFECTS entry is followed. How many are new."""
    day = _day_of(state)
    if not key or day is None or not switched(cfg):
        return 0
    f, new = _fort(key, cfg, day), 0
    # (0.113) what the brain put into the report while it planned (order_life, arms_ledger): the looks come before the
    # planning, so the packages 3.1 and 3.2 were never once measured in a game. Kept for the next look
    if isinstance(f.get("keys"), set):
        f["own"] = (_tick(state), {k: v for k, v in state.items() if k not in f["keys"] and not str(k).startswith("_")})
    _note_did(f, results, _tick(state))
    import effects
    have = None
    for p, r in results or []:
        a = getattr(p, "action", None)
        if not isinstance(a, dict) or not isinstance(r, dict) or r.get("ok") is not True or a.get("dry_run") \
                or r.get("nothing_to_do") or r.get("waiting"):
            continue
        rows = f["by"].get(a.get("type"))
        if not rows:
            continue
        if a["type"] in SUBJECT:
            _supersede(f, a, _target(a))
            have = None
        have = {(x["file"], x["what"], x["target"]): x for x in f["open"] if not x.get("past")} if have is None else have
        t = _target(a)[:400] + "".join(f"|{r[k]}" for k in ("key", "pile_id", "unit_id") if k in r and k not in a and isinstance(r[k], (str, int)))
        for q, e, spare in effects.chosen(rows, a, r, getattr(p, "rule", None)):
            old = have.get((q["file"], e["what"], t))
            if old:
                old["asked"] += 1
                if e.get("adds"):
                    old["a"] = {**old["a"], "count": _count(old["a"], {}) + _count(a, r)}
                continue
            if len(f["open"]) >= OPEN_MAX:
                f["over"] = f.get("over", 0) + 1
                continue
            if day not in f["snaps"]:
                f["snaps"][day] = _pack(state)
            x = {"file": q["file"], "package": q["package"], "action": e["action"], "what": e["what"], "target": t,
                 "a": {**a, "count": _count(a, r)} if e.get("adds") else a, "r": r,
                 "rule": getattr(p, "rule", None), "at": day, "tick": _tick(state), "asked": 1, "next": day + 1, "told": False, "took": None, "back": 0,
                 "no": None, "e": e, **({"spare": True} if spare else {})}
            f["open"].append(x)
            have[(q["file"], e["what"], t)] = x
            new += 1
    return new


# what stock_word, order_remake and stuck_order say of an order taken off because the goods were not there
WANTING = re.compile(r"the dwarves turned down|the dwarves can reach\)|for want of material")


def _note_did(f: dict, results, tick: float) -> None:
    """(0.111) What the AI does itself that would look like an effect: [tick, kind, value]."""
    did = f.setdefault("did", [])
    for p, r in results or []:
        a = getattr(p, "action", None)
        if not isinstance(a, dict) or not isinstance(r, dict) or r.get("ok") is not True or a.get("dry_run"):
            continue
        t = a.get("type")
        if t == "cancel_work_order" and a.get("order_id") is not None and r.get("cancelled") is not False:
            did.append([tick, "cancelled", a["order_id"]])
            if WANTING.search(str(getattr(p, "reason", ""))):      # (0.119) for want of an animal or a material: no word on the hands
                did.append([tick, "wanting", a["order_id"]])
        elif t in ("patient_water", "insane_water", "held_thirst"):
            did.extend([tick, "reset", q.get("id")] for q in r.get("units") or [] if isinstance(q, dict) and q.get("watered"))
        elif t == "bodies_clear":
            n = sum(r[k] for k in ("rotted", "unmarked") if isinstance(r.get(k), int))
            if n:
                did.append([tick, "crumbled", n])
    f["did"] = [q for q in did if 0 <= tick - q[0] <= DID_DAYS * DAY][-400:]


def _since(f: dict, tick: float, now: float) -> dict:
    """What of that came at or after this tick, for the checks (report key `_since`)."""
    out: dict = {"cancelled": set(), "wanting": set(), "reset": set(), "crumbled": 0}
    for at, kind, v in f.get("did") or []:
        if tick <= at <= now:                        # (a later day of an older save never was)
            if kind == "crumbled":
                out[kind] += v
            else:
                out[kind].add(v)
    return out


def _supersede(f: dict, a: dict, target: str) -> None:
    """(0.111) The same setting asked otherwise: what the older ask had shown is its verdict; one no look has told of is
    let go. (A finishing crew sent home for an alarm and taken on again four days later read as "undone".)"""
    keys = SUBJECT.get(a.get("type"))
    if keys is None:
        return
    keep = []
    for x in f["open"]:
        if (x["action"] == a["type"] and not x["target"].startswith(target[:400]) and not x.get("verdict")
                and all(x["a"].get(k) == a.get(k) for k in keys)):
            if x["took"] is not None and not x["back"]:
                x.update(verdict=_in_time(x), past=True)       # (it takes no new ask)
            elif x["told"] and (x.get("no") or 0) > x["e"]["within_days"]:
                x.update(verdict="never", past=True)
            else:
                continue
        keep.append(x)
    f["open"][:] = keep


def _count(a: dict, r: dict) -> int:
    """How many an ask was about: those the game's answer names, else the number asked for."""
    for k in ("removed", "added"):
        if isinstance(r.get(k), list):
            return len(r[k])
    if isinstance(r.get("marked"), int) and not isinstance(r["marked"], bool):
        return r["marked"]
    n = a.get("count")
    return n if isinstance(n, int) and not isinstance(n, bool) else 1


def _may_hold(x: dict, cfg=None) -> bool:
    a = x["a"]
    return not x.get("spare") and bool(
        x["action"] in HOLD or switched(cfg, "loops_rest_on") and (x["action"] in HOLD_LOOPS or x.get("rule") in LOOP_RULES)
        or (x["action"], x["what"]) in HOLD_WHAT or a.get(HOLD_IF.get(x["action"], ""))
        or x.get("rule") in HOLD_RULES and not a.get("birds"))


def _told(x: dict) -> int:
    """How many of its asks the attempt ledger has heard of."""
    return x.get("told_n", x["asked"]) if x.get("told_at") else 0


def _vain(f: dict, x: dict) -> int:
    """How often the attempt ledger was told that nothing came of this very action, since it last did. (That ledger's
    record goes first when its rest is over and the book is full: the rests began at 28 days again and again.)"""
    n, day = f.get("rests", {}).get(f"{x['action']}|{x['target']}") or (0, 0)
    return n if 0 <= (f.get("day") or day) - day <= RESTS_DAYS else 0


def _again(f: dict, x: dict, memory) -> bool:
    """(r3) It rested already for want of an effect: this ask is the trial after the rest."""
    if memory is None or not _may_hold(x):
        return False
    try:
        import planner_attempts as att
        rec = att.ledger_book(memory).get(att.attempt_key(x["a"])) or {}
        why = str(rec.get("w") or rec.get("nw") or "")
        return (_vain(f, x) >= att.LEDGER_STREAK
                or (why.startswith(NOT_SEEN) or why == att.NO_EFFECT_WORDS) and int(rec.get("s") or rec.get("ns") or 0) >= att.LEDGER_STREAK)
    except Exception:  # noqa: BLE001
        return False


def _look(x: dict, before: dict, now: dict, day: int, old: bool = False) -> str | None:
    """One look at one followed action; its verdict once there is one. `old`: some sections of this report are
    from before the action and were left out (a _Witness says whether the check wanted one of them)."""
    e = x["e"]
    if isinstance(now, _Witness):
        now.asked = False
    try:
        v = e["check"](before, now, x["a"], x["r"])
        v = None if v is None else bool(v)
    except Exception as err:  # noqa: BLE001
        v, x["err"] = None, f"{type(err).__name__}: {str(err)[:120]}"
    if v is not None and e.get("say"):
        try:
            x["why"] = str(e["say"](before, now, x["a"], x["r"]) or "")[:300]
        except Exception:  # noqa: BLE001  (words only)
            pass
    age, within = day - x["at"], e["within_days"]
    old = now.asked if isinstance(now, _Witness) else old
    if v is not None:
        x["told"] = True
    if x["took"] is None:
        if v:
            x["took"] = age
            if e["hold_days"] <= 0:
                return _in_time(x)
        else:
            if v is False:
                x["no"] = age
            if age >= within and not x["told"] and not (old and age < within + max(within, OLD_DAYS)):
                return "unknown"
            if age >= 2 * within and x["told"]:
                return "never" if (x.get("no") or 0) > within else "unknown"      # the last word is from its days: nobody saw it after
            x["next"] = day + max(1, int(within // 4) if age >= 3 else 1)
            if x["next"] > x["at"] + within > day:
                x["next"] = int(x["at"] + within)       # one look falls on the last day it has
            return None
    elif v is False:
        x["back"] += 1
        x["turns"], x["last_no"] = x.get("turns", 0) + (x["back"] == 1), age
        if x["back"] >= 2 or x["turns"] >= 3:
            return "undone"
    elif v:
        x["back"] = 0
        if age >= max(x["took"], x.get("last_no", 0)) + e["hold_days"]:
            return _in_time(x)
    if age >= max(x["took"], x.get("last_no", 0)) + e["hold_days"] + max(within, OLD_DAYS):
        return "unknown"                                # it was so once; whether it held nobody could read
    x["next"] = day + 1
    return None


def _settle(rows: list, day: int) -> list:
    """What leaves the ledger today. Of the checks that follow one action asked on one day: a package's own that told
    sends the base's (`spare`) away; the base's word waits while an own check may still tell; one that never told is
    silent if another could (`verdict` None: nothing to write)."""
    kin: dict = {}
    for x in rows:
        kin.setdefault((x["action"], x["target"], x["at"]), []).append(x)
    out = []
    for group in kin.values():
        own, spare = [x for x in group if not x.get("spare")], [x for x in group if x.get("spare")]
        if any(x["told"] for x in own):
            for x in group:
                x["kin"] = True                           # kept with the entry: the one that told may be gone before the others
        for x in own:
            other = x.get("kin") or any(q["told"] for q in spare)
            if not x["told"] and other and (x["verdict"] or day - x["at"] >= max(3, x["e"]["within_days"] / 2)):
                x["verdict"] = None                       # made for another variant of this action
                out.append(x)
            elif x["verdict"]:
                out.append(x)
        waits = any(not x["told"] and id(x) not in {id(q) for q in out} for x in own)
        for x in spare:
            if x.get("kin") or (x["verdict"] and not x["told"] and own):
                x["verdict"] = None
                out.append(x)
            elif x["verdict"] and not waits:
                out.append(x)
    return out


def _in_time(x: dict) -> str:
    """Late only if a look after its days still said no (a report may have come late)."""
    within = x["e"]["within_days"]
    return "late" if x["took"] > within and (x.get("no") or 0) >= within else "seen"


def _tell(f: dict, x: dict, verdict: str, memory, state, cfg) -> None:
    """The attempt ledger hears what came of it. Never raises."""
    if memory is None or not _may_hold(x, cfg) or not switched(cfg, "effect_holds_on"):
        return
    try:
        from types import SimpleNamespace

        import planner_attempts as att
        from planner_core import abs_tick
        p = SimpleNamespace(action=x["a"], rule=x["rule"])
        from hold_classes import SAFE_FLAGS
        if any(x["a"].get(k) for k in (*SAFE_FLAGS, "close", "tanks")):
            return                                        # a step that shuts or ends a work goes as often as it is asked
        k = att.attempt_key(p)
        rec = att.ledger_book(memory).get(k) or {}
        mine = str(rec.get("w") or rec.get("nw") or "").startswith(NOT_SEEN)
        rests, name = f.setdefault("rests", {}), f"{x['action']}|{x['target']}"
        if verdict in ("seen", "late") or (verdict == "unknown" and x.get("told_at")):
            rests.pop(name, None)
            if mine:
                att.record_effect(memory, k)              # only what was said here is taken back
        elif verdict in ("never", "undone") and x["asked"] > _told(x):       # (told already, before its days were over)
            limit = {**(cfg or {}), "ledger_backstop_max_days": HOLD_MAX_DAYS}
            same = mine or str(rec.get("w") or rec.get("nw") or "") == att.NO_EFFECT_WORDS     # (the caller's word for it)
            had = int(rec.get("s") or rec.get("ns") or 0) if same else 0
            vain = _vain(f, x)
            for _ in range(max(1, min(att.LEDGER_STREAK - had, x["asked"]), min(vain + 1, 8) - had)):
                rec = att.record_no_effect(memory, k, abs_tick(state), state, limit, why=NOT_SEEN, p=p)      # no word of the effect: "room" or "level" in it would end the hold with every new level
                had += 1
            rests[name] = [int((rec or {}).get("s") or had), f["day"]]
            for q in sorted(rests, key=lambda q: rests[q][1])[:-RESTS_MAX]:
                del rests[q]
            f["held"] = f.get("held", 0) + bool(rec and rec.get("u"))
    except Exception:  # noqa: BLE001  (a word to another ledger stops nothing)
        pass


def cycle(state: dict, key, cfg=None, memory=None) -> list[str]:
    """At each full report, once a game day: the looks and the measures. The lines to say."""
    if not key or not switched(cfg) or state.get("tier") not in (None, "daily", "survey", "day"):
        return []
    day = _day_of(state)
    if day is None:
        return []
    f = _fort(key, cfg, day)
    said, f["said"] = f["said"], []
    if f["day"] == day:
        return said
    if f["day"] is None or day < f["day"]:                # an older save, or a restart after one: what it did later never was
        f["open"] = [x for x in f["open"] if x["at"] <= day]
        f["last"], f["full"] = {}, None
        last = f["day"] if f["day"] is not None else f.get("was")
        for x in f["open"]:
            if last is not None and day < last:           # what later days showed is not so yet
                x.update(told=False, took=None, back=0, no=None, asked=1)
                for k in ("turns", "last_no", "told_at", "told_n", "kin", "verdict", "past"):
                    x.pop(k, None)
            x["next"] = min(x["next"], day + 1)
        f["did"] = [q for q in f.get("did") or [] if q[0] <= _tick(state)]
    f["day"] = day
    f["keys"] = set(state)
    own_at, own = f.get("own") or (0, {})
    own = own if 0 <= _tick(state) - own_at <= 7 * DAY else {}
    now, t0, packed = {**own, **_view(state), "_effect_held": f.get("held", 0)}, time.monotonic(), {}
    ages, tick, views = _ages(state), _tick(state), {}
    for x in f["open"]:
        verdict, was = x.get("verdict"), {}
        if verdict is None and (x["next"] <= day or x["asked"] > max(2, _told(x))) and x["at"] < day and time.monotonic() - t0 < LOOK_S:
            try:
                if x["at"] not in packed:
                    packed[x["at"]] = _unpack(f["snaps"][x["at"]])
                since = x.get("tick") or x["at"] * DAY
                if since not in views:
                    stale = {k for k, v in ages.items() if k in now and tick - v * DAY < since + 1}       # (0.118s: read at the ask's own tick is before it)
                    stale |= {k for k in own if k not in state and own_at <= since}
                    seen = {**{k: v for k, v in now.items() if k not in stale}, "_since": _since(f, since, tick)}
                    views[since] = (_Witness(seen, stale) if stale else seen, bool(stale))
                was = {k: x.get(k) for k in ("back", "turns", "last_no")}
                verdict = _look(x, packed[x["at"]], views[since][0], day, views[since][1])
            except Exception as err:  # noqa: BLE001  (its report from before can't be read)
                verdict, x["err"] = "unknown", f"{type(err).__name__}: {str(err)[:120]}"
            # asked again after a rest: rested at once, longer, until it is seen done and stays so
            if verdict is None and x["asked"] > _told(x) and (
                    _again(f, x, memory) or x["asked"] >= 3 and x["took"] is None and x.get("no") is not None):
                if state.get("tier") == "day":
                    x["next"] = day + 1                                  # (as below: the full report has the word, a look falls on it)
                else:
                    _tell(f, x, "never", memory, state, cfg)
                    x["told_at"], x["told_n"] = day, x["asked"]
        if x.get("verdict") is None and verdict in ("never", "undone") and state.get("tier") == "day":      # (2.7) a slow section may be days old:
            if verdict == "undone":
                x.update({k: v for k, v in was.items() if v is not None})    # (this look counts for nothing, nor do its counts)
            verdict, x["next"] = None, day + 1                               # the full report has the word
        x["verdict"] = verdict
    ended = _settle(f["open"], day)
    for x in ended:
        if x["verdict"] is not None:
            _write(key, {"kind": "effect", "day": day, **{k: x[k] for k in ("file", "package", "action", "what", "rule", "target", "asked", "at", "took")},
                         "class": x["e"]["class"], "within": x["e"]["within_days"], "verdict": x["verdict"],
                         **({"why": x["why"]} if x.get("why") else {}), **({"err": x["err"]} if x.get("err") else {})})
            _tell(f, x, x["verdict"], memory, state, cfg)
    gone = {id(x) for x in ended}
    left = f["open"] = sorted((x for x in f["open"] if id(x) not in gone), key=lambda x: x["next"])      # what LOOK_S cut off today comes first tomorrow
    used = {x["at"] for x in left}
    f["snaps"] = {k: v for k, v in f["snaps"].items() if k in used}
    _measure(f, key, now, day, state)
    if time.monotonic() - f["saved"] >= SAVE_S:
        save(key)
    return said


def _measure(f: dict, key, now: dict, day: int, state: dict) -> None:
    full = f["full"] is None or day - f["full"] >= FULL_DAYS
    out: dict = {}
    for q in f["packs"]:
        for m in q["measures"]:
            try:
                v = m["read"](now)
                v = round(float(v), 3) if isinstance(v, (int, float)) and v == v and abs(v) < 1e12 else None
            except Exception:  # noqa: BLE001  (it can't be read today)
                v = None
            k = (q["file"], m["name"])
            if (full and v is not None) or v != f["last"].get(k):
                out.setdefault(q["file"], {})[m["name"]] = v
            f["last"][k] = v
    if full:
        f["full"] = day
    if out or full:
        n = state.get("dwarves")
        _write(key, {"kind": "day", "day": day, "pop": n.get("total") if isinstance(n, dict) else None, "open": len(f["open"]),
                     **({"over": f["over"]} if f.get("over") else {}), "m": out})


def save(key) -> None:
    """What is still followed, for the next start. Never raises."""
    f = _FORTS.get(key)
    if f is None:
        return
    f["saved"] = time.monotonic()
    try:
        from dfhack import write_atomic
        write_atomic(_folder(key) / OPEN_FILE, json.dumps(
            {"day": f["day"] if f["day"] is not None else f.get("was"), "rests": f["rests"], "did": f.get("did") or [], "snaps": f["snaps"], "open": [{k: v for k, v in x.items() if k != "e"} for x in f["open"]]}, ensure_ascii=False, default=str))
    except Exception:  # noqa: BLE001
        pass
