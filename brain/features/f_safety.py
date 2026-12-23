"""(0.106 safety) The owner's rule "insane dwarves are never killed" on the
brain's side, and small safe-side checks of the cycle, the preset and the
keeper (their callers: overseer_cycle, overseer, bridge, ai_window, keeper).

The last word on a kill order is the game's (lua/ai-military-duty.lua
kill_target_ok / insane_own: no switch turns that off). Here:
  spare_rule      every insane dwarf of the fort's taken off the kill orders,
                  the hunts and the cell guards any rule proposed this cycle
  cell_berserk    a loose berserk dwarf goes to a cell of the killers' (the
                  AI's burrow, its doors locked once they are alone in it:
                  lua/ai-killers-cell.lua) instead of getting a squad sent
  a note          what keeps the others apart from them now (the alarm, the cell)
An AI order already out that names one is cleared by the game's own sweep
(lua/ai-feat-safety.lua) and by planner_military_weres.were_spare_rules
(the squad row's kill_spared).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

INSANE_KINDS = {"melancholy", "raving", "berserk", "catatonic", "traumatized"}
CELL_GAP_S = 60.0                # the berserk cell asked for again at most this often (real seconds)
PRESET_RETRY_S, PRESET_RETRY_MAX_S = 60.0, 1800.0
STALE_SAY_S = 600.0

CONFIG = {
    "safety_on": True,                # the insane taken off every kill order proposed (the game refuses them anyway)
    "safety_cell_on": True,           # a loose berserk dwarf shut in a cell
    "safety_stale_on": True,          # a report from another bridge version, a pulse too: nothing sent at all
    "safety_preset_retry_on": True,   # a refused preset is tried again (60 s, doubling, 30 min at most)
    "safety_rules_keep_on": True,     # a rules request refused while halted is kept
    "safety_batch_on": True,          # a malformed batch answer with a real action in it is not sent again
    "safety_window_on": True,         # the AI window's ledger unreadable or unwritable: closed
    "safety_versions_on": True,       # the keeper checks DF against DFHack at its start
}


def on(name: str) -> bool:
    """A switch of this file's, from PLANNER_CONFIG (the loader merges CONFIG in)."""
    try:
        from planner_config import PLANNER_CONFIG
        return bool(PLANNER_CONFIG.get(name, CONFIG[name]))
    except Exception:  # noqa: BLE001
        return CONFIG[name]


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _l(v) -> list:
    return v if isinstance(v, list) else []


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _ext(memory) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return {}
    if not isinstance(ext.get("safety"), dict):
        ext["safety"] = {}
    return ext["safety"]


# --- the insane -------------------------------------------------------------------

def insane_ids(s: dict) -> set:
    """The fort's own insane by the report: the insane section's rows, and the
    hazards' berserk rows that are no changed beast."""
    out = {r["id"] for r in _l(_d(s.get("insane")).get("list"))
           if isinstance(r, dict) and _int(r.get("id"))
           and str(r.get("kind") or r.get("mood") or "").lower() in INSANE_KINDS}
    return out | {b["id"] for b in _l(_d(s.get("hazards")).get("berserk"))
                  if isinstance(b, dict) and _int(b.get("id")) and not b.get("changed")}


def berserk_rows(s: dict) -> list:
    """The loose or held berserk dwarves: [{id, name}]."""
    out = {}
    for r in _l(_d(s.get("hazards")).get("berserk")):
        if isinstance(r, dict) and _int(r.get("id")) and not r.get("changed"):
            out[r["id"]] = r
    for r in _l(_d(s.get("insane")).get("list")):
        if isinstance(r, dict) and _int(r.get("id")) and str(r.get("kind") or "").lower() == "berserk":
            out.setdefault(r["id"], r)
    return list(out.values())


def _cells(s: dict) -> dict:
    return {c["unit_id"]: c for c in _l(_d(s.get("killers")).get("cells"))
            if isinstance(c, dict) and _int(c.get("unit_id"))}


def spare(s: dict, memory, proposals: list) -> int:
    """The insane off every proposed kill; how many proposals changed or went."""
    mad = insane_ids(s)
    if not mad:
        return 0
    try:
        from planner_moon_guard import _book
        guards = {_d(rec).get("squad_id") for uid, rec in _d(_book(memory)).items()
                  if str(uid).lstrip("-").isdigit() and int(uid) in mad}
    except Exception:  # noqa: BLE001
        guards = set()
    n, keep = 0, []
    for p in proposals:
        a = _d(getattr(p, "action", None))
        t = a.get("type")
        if t == "squad_orders" and mad & {i for i in _l(a.get("kill")) if _int(i)}:
            n += 1
            rest = [i for i in a["kill"] if i not in mad]
            if not rest:
                continue
            p.action = dict(a, kill=rest)
        elif t == "hunt_send" and a.get("target_id") in mad:
            n += 1
            continue
        elif t == "squad_station" and p.rule == "moon_guard" and a.get("squad_id") in guards:
            n += 1                  # a guard posted at a cursed insane dwarf's cell to kill the beast
            continue
        keep.append(p)
    proposals[:] = keep
    return n


SENT_WORDS = re.compile(r"gone berserk( and no squad|: .*(sent after them|is after them))|: berserk now; the squads")
SQUADS_SENT = "the squads are sent after them and the civilian alarm keeps the others in (the military rules)"


def _alarm_words(s: dict, proposals: list) -> str:
    if s.get("civ_alert"):
        return "the civilian alarm is up"
    if any(_d(p.action).get("type") == "civ_alert" and p.action.get("on") is True for p in proposals):
        return "the civilian alarm sounds now"
    return "THE ALARM IS NOT UP"


def _held_words(s: dict, c: dict, asked: bool) -> str:
    if c.get("locked"):
        return "locked in a cell"
    if c:
        return "given a cell, not locked in it yet"
    return "a cell is asked for" if asked else "in no cell"


def cell_berserk(s: dict, memory, proposals: list, now_s: float | None = None) -> bool:
    """Each loose berserk dwarf put with the killers' cells. The action's list
    is the whole list (one left out is let out), so the ones held stay on it."""
    rows = berserk_rows(s)
    k = s.get("killers")
    if not rows or not isinstance(k, dict) or k.get("error") or not isinstance(k.get("cells"), list):
        return False             # (the cells unread: a list made blind would let the killers out)
    cells, mad = _cells(s), [r["id"] for r in rows]
    p = next((p for p in proposals if _d(p.action).get("type") == "killer_cell"
              and not p.action.get("release_only")), None)
    if p is not None:
        units = list(dict.fromkeys(_l(p.action.get("units")) + mad))
        if (set(_l(p.action.get("units"))) == set(cells) - set(mad) and set(mad) <= set(cells)
                and all(c.get("locked") for c in cells.values()) and "still in a squad" not in p.reason):
            proposals.remove(p)  # it was only to let them out
            return False
        p.action = dict(p.action, units=units, urgent=sorted(set(_l(p.action.get("urgent"))) | set(mad)))
        p.reason = f"{p.reason}; and {len(mad)} berserk dwarf(s) shut in a cell"
        return True
    if all(_d(cells.get(i)).get("locked") for i in mad):
        return False
    now_s = time.time() if now_s is None else now_s
    book = _ext(memory)
    at = book.get("cell_at")
    if isinstance(at, (int, float)) and 0 <= now_s - at < CELL_GAP_S:
        return False
    book["cell_at"] = now_s
    from planner_core import Proposal
    names = ", ".join(str(r.get("name") or "a dwarf") for r in rows[:3])
    proposals.append(Proposal(
        "killer", {"type": "killer_cell", "units": list(dict.fromkeys(list(cells) + mad)), "urgent": sorted(mad)},
        f"{names} gone berserk: shut in a cell away from the others (never killed: the owner's rule)", 0))
    return True


def _strip(s, ctx, proposals, notes) -> None:
    if _d(getattr(ctx, "cfg", None)).get("safety_on", True):
        spare(s, getattr(ctx, "memory", None), proposals)


def spare_rule(s, ctx, proposals, notes) -> None:
    """The end-of-plan filter: spared, celled, and said."""
    cfg = _d(getattr(ctx, "cfg", None))
    if not cfg.get("safety_on", True):
        return
    memory = getattr(ctx, "memory", None)
    spare(s, memory, proposals)
    rows = berserk_rows(s)
    if not rows:
        return
    asked = bool(cfg.get("safety_cell_on", True)) and cell_berserk(s, memory, proposals)
    notes[:] = [n.replace(SQUADS_SENT, "no squad is sent after them (the insane are never killed)")
                for n in notes if not SENT_WORDS.search(n)]
    cells, alarm = _cells(s), _alarm_words(s, proposals)
    for r in rows[:5]:
        c = _d(cells.get(r["id"]))
        notes.append(f"{r.get('name') or 'a dwarf'} has gone berserk: never a target; kept apart by: {alarm}; "
                     f"{_held_words(s, c, asked)}")


# --- the cycle, the preset ------------------------------------------------------------

STALE_SAID: dict = {}
PRESET_TRIES: dict = {}          # fort key -> [refusals, monotonic time of the next try]


def stale_stop(state: dict, say, mono: float | None = None) -> bool:
    """A report from another bridge version: the cycle ends here, nothing is
    sent (no preset, rules, bookkeeping or memory). Said every ten minutes."""
    why = _d(state).get("_bridge_stale")
    if not isinstance(why, str) or not on("safety_stale_on"):
        return False
    mono = time.monotonic() if mono is None else mono
    if mono - STALE_SAID.get(why, float("-inf")) >= STALE_SAY_S:
        STALE_SAID[why] = mono
        say(f"NOTHING IS SENT TO THE GAME: {why}")
    return True


def drop_stale(rep, last_full: dict) -> bool:
    """Another bridge version's report is never kept nor merged: its mark and
    its sections would go on into the good pulses after it."""
    if not (isinstance(rep, dict) and rep.get("_bridge_stale") and on("safety_stale_on")):
        return False
    last_full.clear()
    return True


def preset_waits(key: str, mono: float | None = None) -> bool:
    rec = PRESET_TRIES.get(key)
    return bool(rec) and (time.monotonic() if mono is None else mono) < rec[1]


def preset_refused(key: str, name: str, error, say, mono: float | None = None) -> bool:
    """A refusal booked and said; True: tried again later (not marked done)."""
    if not on("safety_preset_retry_on"):
        return False
    n = (PRESET_TRIES.get(key) or [0])[0] + 1
    wait = min(PRESET_RETRY_MAX_S, PRESET_RETRY_S * 2 ** min(n - 1, 10))
    PRESET_TRIES[key] = [n, (time.monotonic() if mono is None else mono) + wait]
    say(f"PRESET REFUSED ({n}x): {name} is NOT on this fort: {error}. The fort runs with its old settings; "
        f"tried again in {int(wait)} s.")
    return True


# --- DF against DFHack --------------------------------------------------------------

def _version(text: str) -> str | None:
    m = re.search(r"(?<![\d.])v?(?:0\.)?(\d{2,}\.\d+)", text or "")
    return m.group(1) if m else None


def df_version(folder) -> str | None:
    """DF's version by its own "release notes.txt" (the first one named)."""
    try:
        with (Path(folder) / "release notes.txt").open(encoding="utf-8", errors="replace") as f:
            m = re.search(r"release notes for\s+([^\n]{1,40})", f.read(4000), re.I)
    except (OSError, TypeError):
        return None
    return _version(m.group(1)) if m else None


def dfhack_versions(hack) -> set:
    """The DF versions a DFHack knows: the symbol tables of its symbols.xml
    (beside dfhack-run); Windows' when any is marked so."""
    try:
        text = (Path(hack) / "symbols.xml").read_text(encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return set()
    names = re.findall(r"<symbol-table\b[^>]*\bname=['\"]([^'\"]+)['\"]", text)
    win = [n for n in names if "win" in n.lower()]
    return {v for v in map(_version, win or names) if v}


def versions_line(folder=None, hack=None) -> tuple[bool | None, str]:
    """(True | False | None: can't tell, the words)."""
    if folder is None or hack is None:
        try:
            from dfhack import read_config
            from util import own_df_folder
            exe = str(read_config().get("dfhack_run") or "").replace("\\", "/")
            folder = folder or own_df_folder()
            hack = hack or (exe.rpartition("/")[0] or None)
        except Exception:  # noqa: BLE001
            pass
    have, knows = df_version(folder), dfhack_versions(hack)
    if have is None or not knows:
        lack = " and ".join(w for w, bad in (("DF's version (release notes.txt)", have is None),
                                             ("DFHack's (hack/symbols.xml)", not knows)) if bad)
        return None, f"Versions: NOT CHECKED: couldn't read {lack}."
    if have in knows:
        return True, f"Versions: Dwarf Fortress {have} and this DFHack match."
    return False, (f"VERSIONS DON'T MATCH: Dwarf Fortress is {have}, but this DFHack knows only "
                   f"{', '.join(sorted(knows))}: DFHack switches itself off and THE FORT RUNS WITH NO OVERSEER. "
                   "Put the matching DFHack (or Dwarf Fortress) in place, then start again.")


def keeper_versions(log) -> bool | None:
    """At the keeper's start; never raises. False: a mismatch, said three times."""
    if not on("safety_versions_on"):
        return None
    try:
        ok, line = versions_line()
        for _ in range(3 if ok is False else 1):
            log(("!!! " if ok is False else "") + line)
        return ok
    except Exception as e:  # noqa: BLE001
        log(f"Versions: NOT CHECKED ({type(e).__name__}: {str(e)[:120]}).")
        return None


FEATURE = {
    "name": "safety",
    "config": CONFIG,
    "rules": [("safety", _strip), ("filter", spare_rule)],
    "sections": {"insane_spared": {}},
}
