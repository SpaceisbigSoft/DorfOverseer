"""(0.110) The effect ledger: did what was ordered also happen?

The bridge's "ok" says that an order was taken. brain/effects says, action by action, what must
be true in a later report and by when. Here each such action done is followed until it is:

    seen     true within its days (and still true `hold_days` later)
    late     true, but only within twice its days
    never    not true after twice its days
    undone   it was true, and two looks running within `hold_days` it no longer was
    unknown  no report could tell

and every package's measures are read once a game day. Written to <fort's folder>/effects.jsonl
(rotated like the journal), one line each:

    {"kind": "start", "packages": {file: {"n", "title", "on"}}, "broken": {...}}      each start of the overseer
    {"kind": "effect", "file", "package", "action", "what", "class", "rule", "target", "asked", "at", "took", "within", "verdict"}
    {"kind": "day", "m": {file: {measure: number}}}           only what changed; all of it every FULL_DAYS

The same action on the same target asked again while it is followed is one entry ("asked" counts).
Looks only at full reports, once a game day. The report as it was before is kept packed, one a day,
and what is still followed outlives a restart (effects-open.json, at most SAVE_S old).
Nothing here steers the fort. Off: effect_ledger_on.
"""

from __future__ import annotations

import base64
import json
import time
import zlib
from datetime import datetime

CONFIG = {"effect_ledger_on": True}
FILE, OPEN_FILE = "effects.jsonl", "effects-open.json"
DAY = 1200
OPEN_MAX = 300            # followed at once, a fort
SAVE_S = 600
FULL_DAYS = 28
LOOK_S = 0.15             # a day's looks take no longer: the rest the day after
_FORTS: dict = {}


def switched(cfg) -> bool:
    v = (cfg or {}).get("effect_ledger_on")
    return CONFIG["effect_ledger_on"] if v is None else bool(v)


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
    f, new, have = _fort(key, cfg, day), 0, {}
    for p, r in results or []:
        a = getattr(p, "action", None)
        if not isinstance(a, dict) or not isinstance(r, dict) or r.get("ok") is not True or a.get("dry_run") \
                or r.get("nothing_to_do") or r.get("waiting"):
            continue
        for q, e in f["by"].get(a.get("type"), ()):
            try:
                if e["when"] is not None and not e["when"](a, r):
                    continue
            except Exception:  # noqa: BLE001  (a bad filter filters nothing)
                pass
            have = have or {(x["file"], x["what"], x["target"]): x for x in f["open"]}
            t = _target(a)[:400]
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
                 "rule": getattr(p, "rule", None), "at": day, "asked": 1, "next": day + 1, "told": False, "took": None, "back": 0, "e": e}
            f["open"].append(x)
            have[(q["file"], e["what"], t)] = x
            new += 1
    return new


def _look(x: dict, before: dict, now: dict, day: int) -> str | None:
    """One look at one followed action; its verdict once there is one."""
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
                return "seen" if age <= within else "late"
        elif age >= within and not x["told"]:
            return "unknown"
        elif age >= 2 * within:
            return "never"
        else:
            x["next"] = day + max(1, int(within // 4) if age >= 3 else 1)
            if x["next"] > x["at"] + within > day:
                x["next"] = int(x["at"] + within)       # one look falls on the last day it has
            return None
    elif v is False:
        x["back"] += 1
        if x["back"] >= 2:
            return "undone"
    elif v:
        x["back"] = 0
    if age >= x["took"] + e["hold_days"] and not x["back"]:
        return "seen" if x["took"] <= within else "late"
    x["next"] = day + 1
    return None


def cycle(state: dict, key, cfg=None) -> list[str]:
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
        for x in f["open"]:
            x["next"] = min(x["next"], day + 1)
    f["day"] = day
    now, t0, packed, left = _view(state), time.monotonic(), {}, []
    for x in f["open"]:
        verdict = None
        if x["next"] <= day and x["at"] < day and time.monotonic() - t0 < LOOK_S:
            try:
                if x["at"] not in packed:
                    packed[x["at"]] = _unpack(f["snaps"][x["at"]])
                verdict = _look(x, packed[x["at"]], now, day)
            except Exception as err:  # noqa: BLE001  (its report from before can't be read)
                verdict, x["err"] = "unknown", f"{type(err).__name__}: {str(err)[:120]}"
        if verdict in ("never", "undone") and state.get("tier") == "day":      # (2.7) a slow section may be days old:
            verdict, x["next"] = None, day + 1                               # the full report has the word
        if verdict is None:
            left.append(x)
            continue
        _write(key, {"kind": "effect", "day": day, **{k: x[k] for k in ("file", "package", "action", "what", "rule", "target", "asked", "at", "took")},
                     "class": x["e"]["class"], "within": x["e"]["within_days"], "verdict": verdict,
                     **({"err": x["err"]} if x.get("err") else {})})
    f["open"] = left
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
