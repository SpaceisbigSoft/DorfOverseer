"""(0.109 u2) The mist work: river water falling beside a much used hall (lua/ai-waterworks-mist.lua has the
drawing and the safety; docs/study-water.md the engineering). Dwarves who walk through mist are glad of it.

Off by default (`mist_on`): no water work of the AI has run in a game yet. Off, nothing new is begun; one still
being dug is called off (its designations taken back), one whose gates are being built stands still behind its rock,
and one that runs has both its floodgates shut; on again, they are opened.

The bridge finds the place and the height; the brain says which forms it would like best (from the shape its
halls have: the design language, a ruler's charter over it), how large, and the seed that settles the rest.
"""

from __future__ import annotations

import hashlib

from digest import _d
from planner_core import PLANNER_CONFIG, Proposal

CONFIG = {
    "mist_on": False,                  # off until a game has shown it
    "mist_min_citizens": 40,
    "waterworks_mist_cooldown_ticks": 1200,
}
for _k, _v in CONFIG.items():
    PLANNER_CONFIG.setdefault(_k, _v)

__all__ = ["CONFIG", "OFF", "DRY", "FORMS", "wish", "wanted", "switched_off", "benefit_line"]

OFF = "switched off"
DRY = ("planned", "digging")           # rock still between it and its water
# the best form first, by the halls' shape; the bridge tries the others after these
FORMS = {"round": ("basin", "fall"), "octagonal": ("basin", "curtain"), "rounded": ("curtain", "basin"),
         "nave": ("run", "curtain"), "plain": ("run", "fall"), "pillared": ("fall", "curtain"), "cruciform": ("fall", "basin")}


def wish(s: dict, memory, traits: dict) -> dict:
    """{"forms", "size", "seed"}: this fort's own, the same every time it asks."""
    try:
        from design import current
        lang = _d(current(getattr(memory, "culture", None)))
    except Exception:  # noqa: BLE001
        lang = {}
    fort = _d(s.get("fort"))
    seed = int(hashlib.sha1(f"{fort.get('name')}|{fort.get('fort_run') or fort.get('site_id')}|mist".encode()).hexdigest()[:6], 16)
    hall = lang.get("hall")
    forms = FORMS.get(hall if isinstance(hall, str) else str(_d(hall).get("shape")))
    if not forms:                      # no design language: the seed's own order
        names = ("fall", "curtain", "basin", "run")
        forms = names[seed % 4:] + names[:seed % 4]
    grand = traits.get("grandeur", 0) or 0
    return {"forms": list(forms), "size": 3 if grand >= 60 else 1 if grand <= -20 else 2, "seed": seed}


def wanted(s: dict, cfg: dict, near_river: bool) -> str | None:
    """Why a mist work, or None."""
    if cfg.get("mist_on") is not True or not near_river:
        return None
    n = _d(s.get("dwarves")).get("total")
    if not isinstance(n, int) or n < int(cfg.get("mist_min_citizens", 40)):
        return None
    return "a river runs near and many dwarves pass the halls"


def switched_off(row: dict, cfg: dict, proposals: list, notes: list) -> bool:
    """The work's row while the switch is off: True, and nothing else is asked of it."""
    if cfg.get("mist_on") is True:
        return False
    if row.get("stage") in DRY:
        proposals.append(Proposal("waterworks_shut", {"type": "water_work", "kind": "mist", "retire": True, "why": OFF},
                                  "the mist work is switched off: its digging taken back", 1))
    elif "open" in (row.get("gate"), row.get("gate2")) and row.get("stage") not in ("building", "retired") and row.get("shut") != OFF:
        proposals.append(Proposal("waterworks_shut", {"type": "water_work", "kind": "mist", "shut": True, "why": OFF},
                                  "the mist work is switched off: both its floodgates are shut", 1))
    elif row.get("stage") not in ("done", "retired"):
        notes.append("the mist work stands still: switched off (mist_on)")
    return True


def benefit_line(row: dict) -> str:
    """What it is worth so far, in words: who passes it a day, with the water on and off."""
    b, bits = _d(row.get("benefit")), []
    for k, words in (("on", "running"), ("off", "shut")):
        d = _d(b.get(k))
        if isinstance(d.get("days"), int) and d["days"] > 0:
            bits.append(f"{d.get('passes', 0) / d['days']:.0f} passes a day while {words}"
                        + (f", {d.get('in_mist', 0) / d['days']:.0f} of them through mist" if k == "on" else ""))
    if isinstance(b.get("thoughts"), int):
        was = row.get("thoughts_before")
        bits.append(f"{b['thoughts']} citizens glad of a waterfall this month" + (f" ({was} before)" if isinstance(was, int) else ""))
    return "; ".join(bits)
