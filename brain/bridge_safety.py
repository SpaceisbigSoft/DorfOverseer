"""(0.106 safety) Small safe-side checks the core modules need (overseer_cycle,
overseer, bridge, ai_window, keeper), and their switches. Core, not a feature:
a broken or missing file of brain/features must never stop a cycle.
The switches' values: brain/features/f_safety.py merges CONFIG into PLANNER_CONFIG.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from util import as_dict as _d

PRESET_RETRY_S, PRESET_RETRY_MAX_S = 60.0, 1800.0
STALE_SAY_S = 600.0

CONFIG = {
    "safety_on": True,                # the insane taken off every kill order proposed (the game refuses them anyway)
    "safety_cell_on": True,           # a loose berserk dwarf shut in a cell
    "safety_berserk_kill": True,      # (0.109, the owner's word of 23 Dec) one of the fort's own gone berserk is killed (lua/ai-berserk.lua); only berserk
    "safety_berserk_together_on": True,   # (0.109.1) the soldiers gather out of his reach and go at him together, strong enough; off: each squad at once
    "safety_berserk_near_on": True,   # (0.109.2) he is at somebody or three are near: they go at once; civilians on their way past him turned back (lua/ai-berserk-near.lua)
    "safety_berserk_wake_on": True,   # (0.109.4, the owner's word of 24 Dec) too few soldiers awake for him: those asleep woken, the nearest first (lua/ai-berserk-wake.lua)
    "safety_berserk_coming_on": True,   # (0.109.4) only soldiers really on their way count; strung out, with nobody near him, they gather again short of him (lua/ai-berserk-coming.lua)
    "safety_hunters_on": True,        # (0.109) the squads the game has at a berserk dwarf left at him by the brain's shelter and post orders
    "safety_hold_on": False,          # (OFF: not used while berserk are killed; walls one in for life) ...by the game's own look, within ticks (lua/ai-feat-safety.lua mad_look)
    "safety_catatonic_on": False,     # (OFF: his choice to make, asked 23 Dec) insane_water for the catatonic too (planner_insane)
    "safety_patient_water_on": True,  # (0.109.1, the owner's yes of 24 Dec) an unconscious patient near death of thirst: the timer set back through DFHack (planner_patient_water)
    "safety_held_thirst_on": True,    # (0.119 n5) one up and about held by a meeting or a job till thirst kills them: let go from 35000, the timer set back at 50000 (planner_held_thirst)
    "safety_held_thirst_free": 35000,        # ...the meeting ended, the job dropped from this thirst (never below the bridge's own)
    "safety_held_thirst_free_ticks": 2400,   # ...tried again after this
    "safety_held_thirst_bar": 50000,         # ...the timer set back from here (dead at 75000)
    "safety_held_thirst_hunger": 65000,      # ...hunger's from here
    "safety_held_thirst_retry_ticks": 600,
    "safety_held_thirst_probe_days": 5,      # ...the thirst rule's look at what holds them again this often after its first three
    "safety_ice_far_on": True,        # winter's traffic round the water up to 120 tiles off (planner_ice)
    "safety_stale_on": True,          # a report from another bridge version, a pulse too: nothing sent at all
    "safety_preset_retry_on": True,   # a refused preset is tried again (60 s, doubling, 30 min at most)
    "safety_rules_keep_on": True,     # a rules request refused while halted is kept
    "safety_batch_on": True,          # a malformed batch answer with a real action in it is not sent again
    "safety_window_on": True,         # the AI window's ledger unreadable or unwritable: closed
    "safety_save_data_on": True,      # (0.109) a save whose DFHack data (the AI's memory) is torn is passed over (save_check.py)
    "safety_honest_bridge_on": True,         # (0.110 4.8) every write numbered and marked with the bridge version (bridge.Bridge._stamp); both sides count alike
    "safety_versions_on": True,       # the keeper checks DF against DFHack at its start
}


def on(name: str) -> bool:
    """A switch of this file's, from PLANNER_CONFIG (the loader merges CONFIG in)."""
    try:
        from planner_config import PLANNER_CONFIG
        from switches_off import asked       # (0.109.1) the keeper's process applies no switches_off
        if asked(name):
            return False
        return bool(PLANNER_CONFIG.get(name, CONFIG[name]))
    except Exception:  # noqa: BLE001
        return CONFIG[name]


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
    return {v for v in map(_version, win or names) if v and v != "00.00"}      # (0.111: 00.00 is DFHack's own empty table)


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
