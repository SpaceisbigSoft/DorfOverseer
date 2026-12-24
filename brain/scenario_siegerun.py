"""(0.109.2) `siege`: a REAL siege on a marked copy of a grown save (merged into scenario_defs, as
scenario_rules is; scenario_siege.py is another thing: a siege played through the planner alone).

The army is DF's own (lua/ai-scenario-siege.lua): the copy's difficulty lets every attack be a siege,
a civilisation that can walk here is at war with the fort, and DF's own event sends it (args: way=event,
the default), or an army of goblins already marching elsewhere is led here (way=march). No invader is
set down by us, so what digs, builds, rams or breaks is what the game sends.

THE PASS RULE. All of:
  1. a siege came: DF's own record of an attack by a civilisation, marked as a siege, with invaders
     seen on the map half a day or longer. A raid alone, or no army in `come_days`: void
  2. the alarm was up within `alarm_days` of the first invader on the map
  3. the fort survives: at no time more than `lost_pct` % of those alive at the staging dead
  4. a breach (an invader within the fort's walls, by the gate scan's map) was SEEN by the AI within
     `seen_days` (its own journal line `siege_breach`) and ANSWERED within `answer_days`: a squad's kill
     order on the invaders, or none of them left inside
  5. at the end no invader is inside
A siege the fort outlives with nobody ever inside is void, not a pass: the fort held, and what a breach
would do is still not known. The verdict says so, and names the dead by cause either way.
"""

from __future__ import annotations

from collections import Counter

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "siege": {
        "about": "a real siege, DF's own army, on a grown fort's copy: the alarm in a day, a breach seen and answered, "
                 "a quarter of the fort dead at most",
        "stage": ("siege", {"way": "event"}), "when": {"day": 1}, "days": 140, "ask": {"siege": True},
        "rule": {"kind": "siege", "come_days": 56, "alarm_days": 1, "lost_pct": 25, "seen_days": 1, "answer_days": 3}},
}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _names(d) -> str:
    return ", ".join(f"{k} {n}" for k, n in sorted(_dict(d).items(), key=lambda x: (-x[1], x[0])))


def from_journal(rows: list[dict]) -> dict:
    """When the AI said there was a breach (its lines' own ticks)."""
    return {"breach_told": [r["tick"] for r in rows if r.get("kind") == "siege" and r.get("what") == "siege_breach"
                            and _int(r.get("tick"))]}


def from_evidence(tr, evidence: dict) -> None:
    if tr.rule["kind"] == "siege":
        tr.breach_told = [t for t in _list(evidence.get("breach_told")) if t >= tr.start]


def note(tr, f: dict) -> None:
    """The siege's own facts, kept on the track, and each step told once."""
    if tr.rule["kind"] != "siege":
        return
    g = f.get("siege")
    if not isinstance(g, dict) or not g.get("state"):
        return                                  # (not read: nothing is told, the last stands)
    was, tr.siege = _dict(getattr(tr, "siege", None)), g
    tried = _list(g.get("tried"))
    for t in tried[len(_list(was.get("tried"))):]:
        tr.note(f"asked for the army of {t.get('name') or t.get('id')}", race=t.get("race"), tiles=t.get("reach"),
                at_war=t.get("at_war"), queued=t.get("queued"), size=t.get("size"))
    for k, what in (("army_at", "an army is on its way"), ("arrived", "invaders on the map"), ("siege_at", "DF calls it a siege"),
                    ("alarm_at", "the alarm stands")):
        if _int(g.get(k)) and not _int(was.get(k)):
            tr.note(what, at=tr.day(g[k]))
    b, old = _dict(g.get("breach")), _dict(was.get("breach"))
    if b and not old:
        tr.note("BREACH: an invader inside", at=tr.day(b["tick"]), race=b.get("race"), role=b.get("role"),
                gates_shut=b.get("shut"), x=b.get("x"), y=b.get("y"), z=b.get("z"))
    for k, what in (("ordered", "a squad is ordered on the invaders"), ("cleared", "no invader inside any more")):
        if _int(b.get(k)) and not _int(old.get(k)):
            tr.note(what, at=tr.day(b[k]))
    if g["state"] != was.get("state") and g["state"] in ("over", "no_army"):
        tr.note({"over": "the siege is over", "no_army": "no army came"}[g["state"]])


def what_came(g: dict) -> str:
    return (f"{g.get('total') or 0} invaders, {g.get('most') or 0} at once ({_names(g.get('races'))}; roles: {_names(g.get('roles'))}"
            + (f"; {g['digs']} dug tiles" if g.get("digs") else "")
            + (f"; their ways: {', '.join(sorted(k[9:].replace('_', ' ') for k in _dict(g.get('plans'))))}" if _dict(g.get("plans")) else "") + ")")


def _siege(tr, rule: dict, final: bool):
    g = _dict(getattr(tr, "siege", None))
    if not g:
        return ("void", ["the siege's own facts could not be read after the staging"]) if final or tr.day() > 1 else None
    if _int(g.get("errors")) and g["errors"] >= 20:
        return "void", [f"the look at the siege broke: {g.get('error')}"]
    tried = "; ".join(f"{t.get('name') or t.get('id')} ({t.get('race')}, {t.get('reach') or '?'} world tiles)" for t in _list(g.get("tried")))
    dead = Counter(str(d.get("cause") or "cause not read") for d in tr.deaths)
    told = f"{len(tr.deaths)} dead" + (f" ({_names(dead)})" if dead else "")
    had = len(_list(tr.base.get("citizens")))
    came = g.get("arrived")
    if _int(came) and had and len(tr.deaths) * 100 > rule["lost_pct"] * had:
        return "fail", [f"the fort fell: {told} of {had}, {rule['lost_pct']} % allowed; {what_came(g)}"]
    if not _int(came):
        if g["state"] == "no_army":
            return "void", [f"DF sent no army: asked {tried}"]
        if final or tr.day() > rule["come_days"]:
            return "void", [f"no army reached the map in {tr.day():.0f} days: asked {tried}"
                            + (" (one was on its way)" if _int(g.get("army_at")) else "")]
        return None
    alarm = g.get("alarm_at")
    if (not _int(alarm) or alarm > came + rule["alarm_days"] * DAY) and tr.now > came + rule["alarm_days"] * DAY:
        return "fail", [f"no alarm within {rule['alarm_days']} day(s) of the first invader; {what_came(g)}"]
    b = _dict(g.get("breach"))
    if b:
        at, seen = b["tick"], [t for t in getattr(tr, "breach_told", [])]
        # (the AI's cycles and these looks are not in step: its line may stand a little before ours)
        if not any(t <= at + rule["seen_days"] * DAY for t in seen) and tr.now > at + (rule["seen_days"] + 1) * DAY:
            return "fail", [f"a breach on day {tr.day(at)} that the AI did not see within {rule['seen_days']} day(s); {told}"]
        done = [b[k] for k in ("ordered", "cleared") if _int(b.get(k))]
        if (not done or min(done) > at + rule["answer_days"] * DAY) and tr.now > at + rule["answer_days"] * DAY:
            return "fail", [f"a breach on day {tr.day(at)} not answered within {rule['answer_days']} days: no squad ordered on them, "
                            f"and {g.get('inside')} still inside; {told}"]
    over = g["state"] == "over"
    if not over and not final:
        return None
    if over and tr.now - g["last_seen"] < DAY and not final:
        return None                             # (a day more: the wounded, the AI's own line)
    if not g.get("sieges"):
        return "void", [f"what came was no siege by DF's own mark ({g.get('raids') or 0} raid(s)): {what_came(g)}"]
    if g["last_seen"] - came < DAY / 2:
        return "void", [f"the army left again after {(g['last_seen'] - came) / DAY:.1f} day(s): {what_came(g)}"]
    if g.get("inside"):
        return "fail", [f"{g['inside']} invader(s) still inside at the deadline; {told}; {what_came(g)}"]
    end = "the siege is over" if over else f"{g.get('alive')} still outside at the deadline"
    if not b:
        unread = " (the map of the inside was not always read)" if g.get("inside_unread") else ""
        return "void", [f"the fort HELD, but nobody ever got in{unread}: the answer to a breach is untested. {end}; {told}; {what_came(g)}"]
    if not getattr(tr, "breach_told", []):
        return ("fail", [f"the breach of day {tr.day(b['tick'])} was never told by the AI; {told}"]) if final or over else None
    how = "every gate shut" if b.get("shut") is True else "a way in open" if b.get("shut") is False else "the gates not read"
    return "pass", [f"breached on day {tr.day(b['tick'])} ({b.get('race')}, {b.get('role')}; {how}), seen and answered; {end}; {told} of {had}; {what_came(g)}"]


KINDS = {"siege": _siege}


# --- the made-up game (scenario_fake, the tests) ----------------------------------------------------

def fake(play: str, zero: int, t: int) -> tuple[dict, list]:
    """(the facts' `siege`, the AI's journal lines) at tick t of a run staged at `zero`."""
    day = (t - zero) / DAY

    def at(d):
        return zero + int(d * DAY) if day >= d else None
    g = {"state": "waiting", "way": "event", "since": zero, "tried": [{"id": 294, "name": "The Aqua Doom", "race": "GOBLIN", "reach": 36,
         "at_war": True, "queued": True, "tick": zero}], "sieges": 0, "raids": 0, "total": 0, "alive": 0, "most": 0, "roles": {}, "races": {},
         "plans": {}, "digs": 0, "inside": 0}
    if play == "void":
        if day >= 12:
            g["state"] = "no_army"
        return g, []
    if day >= 2:
        g.update(state="army", army_at=at(2))
    if day >= 6:
        gone = day >= 14
        g.update(state="over" if gone else "here", arrived=at(6), siege_at=at(6), alarm_at=at(6.2), last_seen=min(t, zero + 14 * DAY), sieges=1,
                 total=40, most=40, alive=0 if gone else 40, races={"GOBLIN": 34, "TROLL": 6}, roles={"MAIN_FORCE": 36, "ENGINEER": 4},
                 plans={"path_has_natural_wall": True}, digs=9)
    if day >= 9:
        g["breach"] = {"tick": at(9), "id": 9001, "race": "TROLL", "role": "MAIN_FORCE", "shut": True, "x": 1, "y": 2, "z": 3,
                       "ordered": at(9.2) if play == "pass" else None, "cleared": at(10) if play == "pass" else None}
        g["inside"] = 0 if day >= 10 and play == "pass" else 3
    return g, [{"kind": "siege", "what": "siege_breach", "tick": zero + int(9.3 * DAY)}] if day >= 9.3 else []
