"""(0.106 safety) The owner's rule "insane dwarves are never killed" on the
brain's side. The safe-side checks of the cycle, the preset and the keeper are
core, in brain/bridge_safety.py: the brain must start without this file.

The last word on a kill order is the game's (lua/ai-military-duty.lua
kill_target_ok / insane_own: no switch turns that off). Here:
  spare_rule      every insane dwarf of the fort's taken off the kill orders,
                  the hunts and the cell guards any rule proposed this cycle
  cell_berserk    a loose berserk dwarf goes to a cell of the killers' (the
                  AI's burrow, its doors locked once they are alone in it:
                  lua/ai-killers-cell.lua) instead of getting a squad sent
  note_cycle      (0.107.1) one the game's own look shut away within ticks (section
                  insane_spared.mad: a were vault, else a locked room) is no hazard
                  any more: no alarm, no cell asked for, no training put off
  a note          what keeps the others apart from them now (the alarm, the cell)
An AI order already out that names one is cleared by the game's own sweep
(lua/ai-feat-safety.lua) and by planner_military_weres.were_spare_rules
(the squad row's kill_spared).
"""

from __future__ import annotations

import re
import time

from bridge_safety import (CONFIG, PRESET_TRIES, STALE_SAID, df_version, dfhack_versions, drop_stale,  # noqa: F401
                           keeper_versions, on, preset_refused, preset_waits, stale_stop, versions_line)

INSANE_KINDS = {"melancholy", "raving", "berserk", "catatonic", "traumatized"}
CELL_GAP_S = 60.0                # the berserk cell asked for again at most this often (real seconds)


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
    h = _d(s.get("hazards"))
    return out | {b["id"] for b in _l(h.get("berserk")) + _l(h.get("berserk_held"))
                  if isinstance(b, dict) and _int(b.get("id")) and not b.get("changed")}


def berserk_rows(s: dict) -> list:
    """The loose or held berserk dwarves: [{id, name}]."""
    out = {}
    h = _d(s.get("hazards"))
    for r in _l(h.get("berserk")) + _l(h.get("berserk_held")):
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


def _held_words(s: dict, c: dict, asked: bool, where: str | None = None) -> str:
    if where:
        return "walled in, fed and watered" if where == "vault" else "locked in a room, fed and watered"
    if c.get("locked"):
        return "locked in a cell"
    if c:
        return "given a cell, not locked in it yet"
    return "a cell is asked for" if asked else "in no cell"


def cell_berserk(s: dict, memory, proposals: list, now_s: float | None = None) -> bool:
    """Each loose berserk dwarf put with the killers' cells. The action's list
    is the whole list (one left out is let out), so the ones held stay on it."""
    from planner_military_weres import held_mad_ids
    away = held_mad_ids(s) - set(_cells(s))          # (one in a room is on the cells' own list, and stays on it)
    rows = [r for r in berserk_rows(s) if r["id"] not in away]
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
    where = {r.get("id"): r.get("held") for r in _l(_d(s.get("insane_spared")).get("mad")) if isinstance(r, dict)}
    for r in rows[:5]:
        c = _d(cells.get(r["id"]))
        if where.get(r["id"]):
            notes.append(f"{r.get('name') or 'a dwarf'} has gone berserk: never a target; "
                         f"{_held_words(s, c, asked, where[r['id']])}, for good (DF has no cure)")
            continue
        notes.append(f"{r.get('name') or 'a dwarf'} has gone berserk: never a target; kept apart by: {alarm}; "
                     f"{_held_words(s, c, asked)}")


def note_cycle(s, memory, cfg) -> None:
    """The ones shut away taken off the hazards' list (kept as berserk_held)."""
    from planner_military_weres import held_mad_ids
    h, away = _d(s.get("hazards")), held_mad_ids(s)
    rows = h.get("berserk")
    if not away or not isinstance(rows, list):
        return
    h["berserk_held"] = [b for b in rows if _d(b).get("id") in away]
    h["berserk"] = [b for b in rows if _d(b).get("id") not in away]


def hold_rule(s, ctx, proposals, notes) -> None:
    """The game's own look follows the setting."""
    have, cfg = _d(s.get("insane_spared")).get("mad_on"), _d(getattr(ctx, "cfg", None))
    want = bool(cfg.get("safety_on", True) and cfg.get("safety_hold_on", False))
    if isinstance(have, bool) and have != want:
        from planner_core import Proposal
        proposals.append(Proposal("berserk_hold", {"type": "berserk_hold", "on": want},
                                  "whoever goes berserk is shut away unhurt by the game's own look: "
                                  + ("on" if want else "off") + " as the setting has it", 2))


FEATURE = {
    "name": "safety",
    "config": CONFIG,
    "rules": [("safety", _strip), ("safety", hold_rule), ("filter", spare_rule)],
    "classes": {"berserk_hold": "defence"},
    "words": {"berserk_hold": "whoever goes berserk shut away"},
    "themes": {"berserk_hold": "the berserk kept from the others"},
    "note_cycle": note_cycle,
    "sections": {"insane_spared": {}},
}
