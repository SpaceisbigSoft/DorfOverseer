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
"""

from __future__ import annotations

import base64
import json
import time
import zlib
from datetime import datetime

CONFIG = {"effect_ledger_on": True, "effect_holds_on": True}
HOLD = frozenset((
    "fix_gear_gaps", "assign_bolts", "assign_quivers", "gear_now", "free_stray_gear", "squad_trim", "squad_barracks", "gear_barracks_move",
    "fortify_post", "place_siege_shop", "fortify_entrance", "build_gatehouse", "cancel_work_order", "park_project", "orders_first", "prioritize_dig", "free_dig_jobs",
    "pieces_first", "inner_depot", "water_work", "fell_near", "wood_focus", "order_instrument", "show_artifact", "place_in_zone", "polish", "polish_room", "engrave_project",
    "hall_work", "dedicate_spare", "landmark_resume", "renewal_begin", "send_mission", "train_cook", "kitchen_cheap", "kitchen_drinks", "paint_traffic",
    "relieve_haulers", "feeder_pile", "social_places", "tool", "set_standing_orders"))
HOLD_MAX_DAYS = 84
NOT_SEEN = "ordered, but never seen done"
FILE, OPEN_FILE = "effects.jsonl", "effects-open.json"
DAY = 1200
OPEN_MAX = 300            # followed at once, a fort
SAVE_S = 600
FULL_DAYS = 28
KIN_DAYS = 56             # so long the ledger knows that a check of this action and target could tell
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
                       "by": effects.by_action(packs), "said": []}
    checks = {(q["file"], e["action"], e["what"]): e for q in packs for e in q["effects"]}
    try:
        kept = json.loads((_folder(key) / OPEN_FILE).read_text(encoding="utf-8"))
        f["snaps"] = {int(k): v for k, v in kept["snaps"].items()}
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
        have = {(x["file"], x["what"], x["target"]): x for x in f["open"]} if have is None else have
        t = _target(a)[:400]
        for q, e, spare in effects.chosen(rows, a, r, getattr(p, "rule", None)):
            old = have.get((q["file"], e["what"], t))
            if old:
                old["asked"] += 1
                continue
            if len(f["open"]) >= OPEN_MAX:
                f["over"] = f.get("over", 0) + 1
                continue
            if day not in f["snaps"]:
                f["snaps"][day] = _pack(state)
            x = {"file": q["file"], "package": q["package"], "action": e["action"], "what": e["what"], "target": t, "a": a, "r": r,
                 "rule": getattr(p, "rule", None), "at": day, "tick": _tick(state), "asked": 1, "next": day + 1, "told": False, "took": None, "back": 0,
                 "no": None, "e": e, **({"spare": True} if spare else {})}
            f["open"].append(x)
            have[(q["file"], e["what"], t)] = x
            new += 1
    return new


def _look(x: dict, before: dict, now: dict, day: int, old: bool = False) -> str | None:
    """One look at one followed action; its verdict once there is one. `old`: some sections of this report are
    from before the action and were left out."""
    e = x["e"]
    try:
        v = e["check"](before, now, x["a"], x["r"])
        v = None if v is None else bool(v)
    except Exception as err:  # noqa: BLE001
        v, x["err"] = None, f"{type(err).__name__}: {str(err)[:120]}"
    age, within = day - x["at"], e["within_days"]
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
                return "never" if (x.get("no") or 0) >= within else "unknown"      # the last word is from its days: nobody saw it after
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


def _in_time(x: dict) -> str:
    """Late only if a look after its days still said no (a report may have come late)."""
    within = x["e"]["within_days"]
    return "late" if x["took"] > within and (x.get("no") or 0) >= within else "seen"


def _tell(f: dict, x: dict, verdict: str, memory, state, cfg) -> None:
    """The attempt ledger hears what came of it. Never raises."""
    if memory is None or x["action"] not in HOLD or not switched(cfg, "effect_holds_on"):
        return
    try:
        from types import SimpleNamespace

        import planner_attempts as att
        from planner_core import abs_tick
        p = SimpleNamespace(action=x["a"], rule=x["rule"])
        if verdict in ("seen", "late"):
            if str((att.ledger_book(memory).get(att.attempt_key(p)) or {}).get("w") or (att.ledger_book(memory).get(att.attempt_key(p)) or {}).get("nw") or "").startswith(NOT_SEEN):
                att.record_effect(memory, att.attempt_key(p))              # only what was said here is taken back
        elif verdict in ("never", "undone"):
            limit = {**(cfg or {}), "ledger_backstop_max_days": HOLD_MAX_DAYS}
            if x.get("told_at"):                          # said already, before its days were over
                return
            for _ in range(min(att.LEDGER_STREAK, x["asked"])):
                rec = att.record_no_effect(memory, att.attempt_key(p), abs_tick(state), state, limit, why=NOT_SEEN, p=p)      # no word of the effect: "room" or "level" in it would end the hold with every new level
            f["held"] = f.get("held", 0) + bool(rec and rec.get("u"))
    except Exception:  # noqa: BLE001  (a word to another ledger stops nothing)
        pass


def cycle(state: dict, key, cfg=None, memory=None) -> list[str]:
    """At each full report, once a game day: the looks and the measures. The lines to say."""
    if not key or not switched(cfg) or state.get("tier") not in (None, "daily", "survey"):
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
        f.pop("spoke", None), f.pop("spared", None)
        for x in f["open"]:
            x["next"] = min(x["next"], day + 1)
    f["day"] = day
    now, t0, packed, left, ended = {**_view(state), "_effect_held": f.get("held", 0)}, time.monotonic(), {}, [], []
    ages, tick, views = _ages(state), _tick(state), {}
    told = f.setdefault("spoke", {})                      # (action, target) -> the day a check of it last told
    for x in f["open"]:
        verdict = None
        if x["next"] <= day and x["at"] < day and time.monotonic() - t0 < LOOK_S:
            try:
                if x["at"] not in packed:
                    packed[x["at"]] = _unpack(f["snaps"][x["at"]])
                since = x.get("tick") or x["at"] * DAY
                if since not in views:
                    stale = {k for k, v in ages.items() if k in now and tick - v * DAY < since}
                    views[since] = ({k: v for k, v in now.items() if k not in stale} if stale else now, bool(stale))
                verdict = _look(x, packed[x["at"]], views[since][0], day, views[since][1])
            except Exception as err:  # noqa: BLE001  (its report from before can't be read)
                verdict, x["err"] = "unknown", f"{type(err).__name__}: {str(err)[:120]}"
            if x["told"] and not x.get("spare"):
                told[(x["action"], x["target"])] = day
            if verdict is None and x["asked"] >= 3 and x["took"] is None and x.get("no") is not None and not x.get("told_at"):
                _tell(f, x, "never", memory, state, cfg)
                x["told_at"] = day
        (left if verdict is None else ended).append(x if verdict is None else (x, verdict))
    spare = set()
    for x, verdict in ended:
        k = (x["action"], x["target"])
        if x.get("spare") and (k in told or not x["told"]):
            continue                                      # the package's own check told, or none can
        if not x["told"] and (k in told or k in spare or k in f.setdefault("spared", {})):
            continue                                      # made for another variant of this action
        if x.get("spare"):
            spare.add(k)
            f.setdefault("spared", {})[k] = day
        _write(key, {"kind": "effect", "day": day, **{k: x[k] for k in ("file", "package", "action", "what", "rule", "target", "asked", "at", "took")},
                     "class": x["e"]["class"], "within": x["e"]["within_days"], "verdict": verdict,
                     **({"err": x["err"]} if x.get("err") else {})})
        _tell(f, x, verdict, memory, state, cfg)

    def idle(x):
        k = (x["action"], x["target"])
        return k in told if x.get("spare") else not x["told"] and day - x["at"] >= max(3, x["e"]["within_days"] / 2) \
            and (k in told or k in f.get("spared", {}))
    left = f["open"] = [x for x in left if not idle(x)]
    for book in (told, f.get("spared", {})):
        for k in [k for k, d in book.items() if day - d > KIN_DAYS]:
            del book[k]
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
            {"snaps": f["snaps"], "open": [{k: v for k, v in x.items() if k != "e"} for x in f["open"]]}, ensure_ascii=False, default=str))
    except Exception:  # noqa: BLE001
        pass
