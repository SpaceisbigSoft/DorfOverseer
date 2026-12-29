"""(0.106 safety) The owner's rule "insane dwarves are never killed" on the
brain's side. (0.109) But a berserk one is killed, by the owner's word of 23 Dec
(safety_berserk_kill, on): the game does it itself within ticks (lua/ai-berserk.lua:
the alarm, the squads, a door shut meanwhile, two drafted); here he is told, taken
off the cells, and the squads are the brain's only where the game's look is not
running. The other insane kinds are spared as before; switched off, the berserk too. The safe-side checks of the cycle, the preset and the keeper are
core, in brain/bridge_safety.py: the brain must start without this file.

The last word on a kill order is the game's (lua/ai-military-duty.lua
kill_target_ok / insane_own: no switch turns that off but for the berserk). Here:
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

def kill_on() -> bool:
    return on("safety_on") and on("safety_berserk_kill")


def killable_ids(s: dict) -> set:
    """(0.109) The fort's own gone berserk, to be killed: by the hazards' rows (DF's mood
    flag), none the insane section calls anything else."""
    if not kill_on():
        return set()
    other = {r.get("id") for r in _l(_d(s.get("insane")).get("list")) if isinstance(r, dict)
             and str(r.get("kind") or r.get("mood") or "").lower() != "berserk"}
    return {r["id"] for r in berserk_rows(s)} - other


def hunted_rows(s: dict) -> dict:
    """What the game's own look does about each (section insane_spared.berserk): {id: row};
    {} where it is not running (the brain's military rules then send the squads)."""
    sec = _d(s.get("insane_spared"))
    b = _d(sec.get("berserk"))
    if "insane_spared" in _d(s.get("_errors")) or sec.get("watching") is not True or b.get("on") is not True:
        return {}
    return {r["id"]: r for r in _l(b.get("rows")) if isinstance(r, dict) and _int(r.get("id")) and r.get("state") != "error"}


def insane_ids(s: dict) -> set:
    """The fort's own insane no order may name: every one but the berserk to be killed."""
    return all_insane_ids(s) - killable_ids(s)


def all_insane_ids(s: dict) -> set:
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


HUNT_WORDS = {"seen": "read as berserk just now, read again within ticks before any order", "hunted": "the soldiers are at them",
              "shut": "shut in behind the doors of the room they stand in until a squad can go",
              "gathering": "the soldiers gather out of their reach, to go together",
              "loose": "no soldier can go yet"}


HUNT_ORDERS = {"squad_orders", "squad_station", "shelter_squads", "guard_gate", "archer_post", "hunt_recall", "hospital_guard",
               "hunt_send"}


def keep_hunters(s: dict, proposals: list, notes: list) -> None:
    """(0.109 clash) The squads the game's own look has at a berserk dwarf now stay at him: with an enemy in
    reach the brain called them to the shelter or the choke each cycle, the look sent them out again
    within 25 ticks, and nobody got to him. An order that names others too gets him added; a parched
    squad's leave to drink goes. It ends by itself: a dwarf dead, calm, shut in or out of every squad's
    reach is not "hunted" there any more, and the other rules have the squads back."""
    if not on("safety_hunters_on"):
        return
    ids, mine, waiting = killable_ids(s), {}, set()
    n = _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves")
    others = _int(n) and n > 0
    for i, r in hunted_rows(s).items():
        # (0.109.1) gathering while he is shut in: another enemy in reach has the squads first
        if i in ids and (r.get("state") == "hunted" or r.get("state") == "gathering" and not (r.get("shut") and others)):
            for q in _l(r.get("squads")):
                mine.setdefault(q, []).append(i)
                if r["state"] != "hunted":        # (0.109.1) gathering: another enemy may have them, he is not put on that order yet
                    waiting.add(i)
    sec = _d(s.get("insane_spared"))
    if ids and not (sec.get("watching") is True and _d(sec.get("berserk")).get("on") is True):
        # (that look not running: the military rules sent them, and sheltered them the cycle after)
        for q in _l(_d(s.get("military")).get("squads")):
            at = ids & set(_l(_d(q).get("kill_ids"))) - set(_l(_d(q).get("kill_dead")))
            if at and _d(q).get("ai_orders"):
                mine[q["id"]] = sorted(at)
    if not mine:
        return
    dry = {q.get("id") for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and int(q.get("parched") or 0) > 0}
    keep, off = [], 0
    for p in proposals:
        a = _d(p.action)
        one = a.get("squad_id")
        if a.get("type") not in HUNT_ORDERS:
            pass
        elif one in mine:
            if a["type"] == "squad_orders" and _l(a.get("kill")):
                p.action = dict(a, kill=list(dict.fromkeys([i for i in mine[one] if i not in waiting] + a["kill"]))[:50])
            elif not (a.get("clear") and one in dry):
                off += 1
                continue
        else:
            for k in ("squads", "squad_ids"):
                if isinstance(a.get(k), list) and set(mine) & set(a[k]):
                    off += 1
                    p.action = a = dict(a, **{k: [q for q in a[k] if q not in mine]})
                    if not a[k]:
                        break
            else:
                keep.append(p)
            continue
        keep.append(p)
    proposals[:] = keep
    if off:
        notes.append(f"{len(mine)} squad(s) at a berserk dwarf are left at him: the shelter, the posts and the gate have them after")


def hunt_step(s: dict, proposals: list, notes: list) -> None:
    """(0.109) The berserk to be killed: said, in no cell, and nobody fighting them taken out
    of the fight (fix/loyaltycascade takes the defenders out too)."""
    ids, game = killable_ids(s), hunted_rows(s)
    if not ids:
        return
    keep = []
    for p in proposals:
        a = _d(p.action)
        if a.get("type") == "break_fights":
            continue
        if a.get("type") == "killer_cell" and ids & set(_l(a.get("units"))):
            units = [i for i in a["units"] if i not in ids]
            if not units and not (set(_cells(s)) - ids):
                continue
            p.action = dict(a, units=units)
            if "urgent" in a:
                p.action["urgent"] = [i for i in _l(a["urgent"]) if i not in ids]
        keep.append(p)
    proposals[:] = keep
    names, alarm = {r["id"]: r.get("name") for r in berserk_rows(s)}, _alarm_words(s, proposals)
    for i in sorted(ids)[:5]:
        r = _d(game.get(i))
        does = HUNT_WORDS.get(r.get("state"), "the squads are sent by the military rules") if r else "the squads are sent by the military rules"
        if r.get("gave") and r.get("state") == "shut":
            does = "shut in for good behind locked doors: too few can go at them (the drafted are home again)"
        if r.get("squads") and r.get("state") != "hunted":
            does += f" ({r.get('going')} armed, squad {', '.join(str(q) for q in r['squads'])}; {r.get('why')})"
        elif r.get("squads"):
            does += f" ({r.get('going')} {'going, not all with a weapon' if r.get('bare') else 'armed'}, squad {', '.join(str(q) for q in r['squads'])})"
        why = f" ({r['why']})" if r.get("why") and not r.get("squads") else ""
        notes.append(f"{names.get(i) or 'a dwarf'} has gone berserk and is to be killed (the owner's word, 23 Dec; no other "
                     f"insane dwarf is): {does}{why}; {alarm}")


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
    if kill_on():
        keep_hunters(s, proposals, notes)
        return hunt_step(s, proposals, notes)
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


def adopt_alarm(s: dict, memory) -> bool:
    """(0.109) The alarm the game's look sounded for a berserk dwarf is the AI's: the planner
    lowers it once he is dead (as f_arrivals.adopt_alarm)."""
    al = _d(_d(_d(s.get("insane_spared")).get("berserk")).get("alarm"))
    if memory is None or s.get("civ_alert") is not True or getattr(memory, "ai_alert_raised", False) or not _int(al.get("tick")):
        return False
    from planner_alarm import note_alarm_change
    from planner_switch import wall_now
    memory.ai_alert_raised = True
    memory.quiet_cycles = 0
    name = str(al.get("name") or "a dwarf")
    note_alarm_change(memory, al["tick"], True, f"{name} has gone berserk (the game's own look)", wall=wall_now(s),
                      raiser={"id": al["id"], "name": name} if _int(al.get("id")) else None)
    return True


def journal(s, memory) -> list:
    """(0.109) What the game's look did about a berserk dwarf (its own log, by tick), each line once:
    the bench of 23 Dec 22:51 could not tell when the squad was sent."""
    rows = [x for x in _l(_d(_d(s.get("insane_spared")).get("berserk")).get("log")) if isinstance(x, dict) and _int(x.get("tick"))]
    book = _ext(memory)
    said = _l(book.get("hunt_said"))
    out = [x for x in rows if f"{x['tick']}|{x.get('what')}|{str(x.get('text'))[:60]}" not in said]
    if out:
        book["hunt_said"] = (said + [f"{x['tick']}|{x.get('what')}|{str(x.get('text'))[:60]}" for x in out])[-120:]      # (the game keeps 60)
    return [{"kind": "berserk", "at": x["tick"], "what": x.get("what"), "text": str(x.get("text") or "")[:200]} for x in out]


def note_cycle(s, memory, cfg) -> None:
    """The ones shut away taken off the hazards' list (kept as berserk_held)."""
    adopt_alarm(s, memory)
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
    kill = bool(cfg.get("safety_on", True) and cfg.get("safety_berserk_kill", True))
    want = bool(cfg.get("safety_on", True) and cfg.get("safety_hold_on", False) and not kill)
    row = _d(_d(s.get("insane_spared")).get("berserk"))
    told, one, together = row.get("on"), row.get("together"), bool(cfg.get("safety_berserk_together_on", True))
    apart = isinstance(one, bool) and one != together
    by, near = row.get("near"), bool(cfg.get("safety_berserk_near_on", True))
    close = isinstance(by, bool) and by != near
    up, wake = row.get("wake"), bool(cfg.get("safety_berserk_wake_on", True))        # (0.109.4)
    rouse = isinstance(up, bool) and up != wake
    one_by, coming = row.get("coming"), bool(cfg.get("safety_berserk_coming_on", True))
    tight = isinstance(one_by, bool) and one_by != coming
    if isinstance(told, bool) and (told != kill or apart or close or rouse or tight):
        from planner_core import Proposal
        proposals.append(Proposal("berserk_kill", {"type": "berserk_kill", "on": kill, **({"together": together} if apart else {}),
                                                   **({"near": near} if close else {}), **({"wake": wake} if rouse else {}),
                                                   **({"coming": coming} if tight else {})},
                                  "one of the fort's own gone berserk is " + ("killed by the soldiers" if kill else "spared")
                                  + ", as the setting has it", 1))
    # (here, not in f_mood_guard: a feature switched off has no rule to say so with)
    guard = bool(cfg.get("mood_guard_on", True))
    told = _d(_d(_d(s.get("insane_spared")).get("berserk")).get("guard")).get("on")
    if isinstance(told, bool) and told != guard:
        from planner_core import Proposal
        proposals.append(Proposal("mood_guard", {"type": "mood_guard", "on": guard},
                                  "a strange mood about to fail is " + ("guarded: two soldiers near, the others kept away"
                                                                        if guard else "left unguarded") + ", as the setting has it", 2))
    if isinstance(have, bool) and have != want:
        from planner_core import Proposal
        proposals.append(Proposal("berserk_hold", {"type": "berserk_hold", "on": want},
                                  "whoever goes berserk is shut away unhurt by the game's own look: "
                                  + ("on" if want else "off") + " as the setting has it", 2))


def patient_rule(s, ctx, proposals, notes) -> None:
    from planner_patient_water import rule
    rule(s, _d(getattr(ctx, "cfg", None)), proposals, notes)
    from planner_held_thirst import rule as held        # (0.119 n5)
    held(s, _d(getattr(ctx, "cfg", None)), proposals, notes)


FEATURE = {
    "name": "safety",
    "config": CONFIG,
    "rules": [("safety", _strip), ("safety", hold_rule), ("safety", patient_rule), ("filter", spare_rule)],
    "classes": {"berserk_hold": "defence", "berserk_kill": "defence", "patient_water": "survival", "held_thirst": "survival"},
    "words": {"berserk_hold": "whoever goes berserk shut away", "berserk_kill": "the soldiers and a dwarf gone berserk",
              "patient_water": "set an unconscious patient's thirst back through DFHack (nobody can give them water)",
              "held_thirst": "free a dwarf held fast by a meeting or a job who doesn't drink, at the last set their thirst back"},
    "themes": {"berserk_hold": "the berserk kept from the others", "berserk_kill": "the berserk kept from the others"},
    "emergency": ["patient_water", "held_thirst"],
    "no_cooldown": ["patient_water", "held_thirst"],
    "limit_exempt": ["berserk_kill", "patient_water", "held_thirst"],
    "note_cycle": note_cycle,
    "journal": journal,
    "off": hold_rule,         # safety_on False reaches the game's own look too
    "sections": {"insane_spared": {}, "patient_water": {}, "held_thirst": {}},
}
