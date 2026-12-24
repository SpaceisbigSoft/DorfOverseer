"""(0.109.1, the owner's yes of 24 Dec) The unconscious patient near death of thirst.

B, 24 Dec: two dwarves lay unconscious in hospital beds with a GiveWater job each, wells,
buckets and free carriers, and died of thirst at 75000; three more passed 60000 and lived
only because they woke. (Inferred: DF's carriers give no water to the unconscious.) So from
`patient_water_thirst` (50000: dehydrated) the AI sets their thirst timer back to 0 directly
through DFHack, their hunger timer from `patient_water_hunger` (65000; dead of either at
75000), beside insane_water, and says each time that it is a cheat. The switch:
safety_patient_water_on.

Who may be touched is the bridge's to judge, on the live unit (lua/ai-patient-water.lua: a
living sane citizen, unconscious, in a bed, no soldier but a resting one). Its section
`patient_water` lists such dwarves from thirst 25000 on; the conscious never come here:
they are got up or wait for water (planner_thirst). Called by features/f_safety."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _num

RULE = "patient_water"


def _on(cfg: dict) -> bool:
    return bool(cfg.get("safety_on", True) and cfg.get("safety_patient_water_on", True))


def rows(s: dict) -> list:
    if RULE in _d(s.get("_errors")):
        return []
    return [r for r in _l(_d(s.get(RULE)).get("list")) if isinstance(r, dict) and _num(r.get("id")) is not None]


def bars(s: dict, cfg: dict) -> tuple[int, int]:
    """The settings', never below the bridge's own (it refuses anyone short of it)."""
    sec = _d(s.get(RULE))
    return (max(int(cfg.get("patient_water_thirst", 50000)), _num(sec.get("bar_thirst")) or 0),
            max(int(cfg.get("patient_water_hunger", 65000)), _num(sec.get("bar_hunger")) or 0))


def due(s: dict, cfg: dict) -> list:
    """Those at a bar, but one tried within `patient_water_retry_ticks`."""
    from planner_core import abs_tick
    th, hu = bars(s, cfg)
    now, retry = abs_tick(s), int(cfg.get("patient_water_retry_ticks", 600))
    out = []
    for r in rows(s):
        tried = _num(r.get("tried"))
        if (_num(r.get("thirst")) or 0) < th and (_num(r.get("hunger")) or 0) < hu:
            continue
        if tried is not None and _num(now) is not None and 0 <= now - tried < retry:
            continue
        out.append(r)
    return out


def words(s: dict, cfg: dict, uid) -> str:
    """For the thirst rule's note on this patient: what is done about them ("" if not one of
    these, or the last try failed: the thirst rule's own steps and its call to the player go on)."""
    r = next((x for x in rows(s) if x["id"] == uid), None)
    if r is None or r.get("error") or not _on(cfg):
        return ""
    return (f"unconscious in bed, so nobody can give them water: at {bars(s, cfg)[0]} the AI sets their thirst back to 0 "
            "directly through DFHack (a cheat; safety_patient_water_on)")


def rule(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    if not _on(cfg):
        return
    need = due(s, cfg)
    if not need:
        return
    from planner_core import Proposal
    th, hu = bars(s, cfg)
    who = "; ".join(f"{r.get('name') or 'a dwarf'} (thirst {r.get('thirst')}, hunger {r.get('hunger')})" for r in need[:4]) \
        + (f" and {len(need) - 4} more" if len(need) > 4 else "")
    text = (f"{len(need)} patient(s) unconscious in bed and close to dying: {who}; nobody can give water or food to the "
            f"unconscious, so the AI sets their thirst (from {th}) and hunger (from {hu}) back to 0 directly through "
            "DFHack, not by a job of the game: a cheat the player allowed and can turn off (safety_patient_water_on); "
            "never for a conscious dwarf")
    proposals.append(Proposal(RULE, {"type": RULE, "units": [r["id"] for r in need]}, text, 0))
    notes.append(text)
