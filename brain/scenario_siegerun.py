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
     order on the invaders, or none of them left inside. (0.119) Each breach has its own clock (`breach_log`): in
     again half a day after the last was cleared is another. Ticks in which the inside was not read count neither way:
     where they leave the answer open the siege is void
  5. at the end no invader is inside
A siege the fort outlives with nobody ever inside is void, not a pass: the fort held, and what a breach
would do is still not known. The verdict says so, and names the dead by cause either way.

THE VARIANT hold=inside (args; lua/ai-scenario-siege.lua "the hold"). The first real siege (24 Dec 2026) was
beaten outside by the squads, so 4 went untested. Here no squad is let at the besiegers, and the surface
gates do not shut, until an invader is inside; then the squads are the AI's again at once, the gates once
five are in or a day has gone. The same rule, and each reason begins with the variant's name. Two more
voids: the fort fallen with nobody ever inside, which is the hold's own doing and says nothing of 4; and
(0.109.4) an army that asks for a parley, which waits at the map's edge and comes to no gate.

(0.109.4) SEEN means: at a look. The AI reads the fort a few times a day. An invader who came in and was
killed between two of its reports (`breach.looked` never set, by the game's side) was not overlooked: with
no report while one was inside, 4 is untested, and the verdict void. A breach that outlasts `seen_days` with
no report at all is a fail as before.
And SEEN by the game's own watch (`breach.watched`, lua/ai-breach-watch, a look every 100 ticks) is seen: the
rule that what must be answered within an hour lives in the game's side. The verdict says which of the two saw it.
"""

from __future__ import annotations

from collections import Counter

from util import is_int

DAY = 1200
UNREAD_TICKS = 600          # (0.119) so long without knowing the inside at the end, the army here: "nobody inside" is not known
PARLEY_DAYS = 2             # (0.109.4) hold=inside: an army waiting to talk so long is not waited out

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


def _names(d) -> str:
    return ", ".join(f"{k} {n}" for k, n in sorted(_dict(d).items(), key=lambda x: (-x[1], x[0])))


def from_journal(rows: list[dict]) -> dict:
    """When the AI said there was a breach (its lines' own ticks)."""
    return {"breach_told": [r["tick"] for r in rows if r.get("kind") == "siege" and r.get("what") == "siege_breach"
                            and is_int(r.get("tick"))]}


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
                    ("alarm_at", "the alarm stands"), ("parley", "the army asks for a parley: it waits at the map's edge")):
        if is_int(g.get(k)) and not is_int(was.get(k)):
            tr.note(what, at=tr.day(g[k]))
    h, before = _dict(g.get("hold")), _dict(was.get("hold"))
    for k, what in (("squads", "the hold: the squads are the AI's again"), ("gates", "the hold: the gates are the AI's again")):
        if is_int(h.get(k + "_ended")) and not is_int(before.get(k + "_ended")):
            tr.note(what, at=tr.day(h[k + "_ended"]), why=h.get(k + "_why"), refused=h.get("refused"))
    b, old = _dict(g.get("breach")), _dict(was.get("breach"))
    if b and not old:
        tr.note("BREACH: an invader inside", at=tr.day(b["tick"]), race=b.get("race"), role=b.get("role"),
                gates_shut=b.get("shut"), x=b.get("x"), y=b.get("y"), z=b.get("z"))
    for k, what in (("watched", "the AI's watch in the game wrote it down"), ("ordered", "a squad is ordered on the invaders"), ("cleared", "no invader inside any more")):
        if is_int(b.get(k)) and not is_int(old.get(k)):
            tr.note(what, at=tr.day(b[k]))
    had = max((b.get("n") or 0 for b in breaches(was)), default=0) or 1
    for c in breaches(g):
        if (c.get("n") or 0) > had:
            tr.note(f"BREACH no. {c['n']}: in again, on a clock of its own", at=tr.day(c["tick"]), x=c.get("x"), y=c.get("y"), z=c.get("z"))
    if g["state"] != was.get("state") and g["state"] in ("over", "no_army"):
        tr.note({"over": "the siege is over", "no_army": "no army came"}[g["state"]])


def how_long(g: dict) -> str:
    """(0.114) How fast they cut, and what their ways first met: the numbers no page gives."""
    cuts = [c for c in _list(g.get("cuts")) if isinstance(c, dict) and is_int(c.get("at"))]
    fast = sum(c.get("open_at") == c["at"] for c in cuts)       # (through before the first look: no time, and rock or wall unknown)
    done = {w: [c["open_at"] - c["at"] for c in cuts if is_int(c.get("open_at")) and c["open_at"] > c["at"] and bool(c.get("built")) == b]
            for w, b in (("rock", False), ("built wall", True))}
    said = [f"a tile of {w} in {sorted(v)[len(v) // 2]} ticks ({len(v)} seen)" for w, v in done.items() if v]
    if fast:
        said.append(f"{fast} more tile(s) open at the first look")
    meets = sorted(_dict(g.get("meets")).items(), key=lambda x: x[1])
    if meets:
        said.append("their ways first met " + ", ".join(k for k, _ in meets[:4]))
    if g.get("caged"):
        said.append(f"{g['caged']} caught in cages")
    return "".join("; " + x for x in said)


def what_came(g: dict) -> str:
    return (f"{g.get('total') or 0} invaders, {g.get('most') or 0} at once ({_names(g.get('races'))}; roles: {_names(g.get('roles'))}"
            + (f"; {g['digs']} dug tiles" if g.get("digs") else "") + how_long(g)
            + (f"; their ways: {', '.join(sorted(k[9:].replace('_', ' ') for k in _dict(g.get('plans'))))}" if _dict(g.get("plans")) else "") + ")")


def _look_due(b: dict, rule: dict):
    """(0.109.4) From when the AI had to see the breach: its first report while one was inside; the breach
    itself when it outlasted `seen_days` without one, or the game's side doesn't say (an older copy). None:
    nobody was inside at any report."""
    if is_int(b.get("looked")):
        return b["looked"]
    if not is_int(b.get("longest")) or b["longest"] >= rule["seen_days"] * DAY:
        return b["tick"]
    return None


def _seen(tr, b: dict) -> list:
    """The ticks the AI saw the breach at: its journal's, and its watch's in the game (0.109.4)."""
    return [t for t in getattr(tr, "breach_told", [])] + ([b["watched"]] if is_int(b.get("watched")) else [])


def breaches(g: dict) -> list:
    """(0.119) Every breach with its own clock; an older copy's facts have the first alone."""
    log = [b for b in _list(g.get("breach_log")) if isinstance(b, dict) and is_int(b.get("tick"))]
    return log or [b for b in (_dict(g.get("breach")),) if b]


def _answer(b: dict, rule: dict, now: int) -> tuple:
    """(None | "late" | "dark", when, by what): late counts only the ticks in which the inside was read; dark: the
    others leave open whether it was answered in time."""
    done = min(((b[k], k) for k in ("ordered", "cleared") if is_int(b.get(k))), default=(None, None))
    took, most = (now if done[0] is None else done[0]) - b["tick"], rule["answer_days"] * DAY
    return "late" if took - (b.get("unread") or 0) > most else "dark" if took > most else None, *done


def not_answered(tr, g: dict, rule: dict) -> str | None:
    """The first breach not answered in time, in words that say what was seen."""
    for b in breaches(g):
        how, at, by = _answer(b, rule, tr.now)
        if how != "late":
            continue
        after = f"{(at - b['tick']) / DAY:.1f} days" if at is not None else ""
        what = (f"the first squad was ordered on them after {after}" if by == "ordered" else
                f"no squad ordered on them, and the last was gone from inside after {after}" if by == "cleared" else
                f"no squad ordered on them, and {g.get('inside')} still inside" + (" when it was last read" if g.get("unread") else ""))
        dark = f" ({b['unread']} ticks in which the inside was not read are not counted)" if b.get("unread") else ""
        return f"a breach on day {tr.day(b['tick'])} not answered within {rule['answer_days']} days: {what}{dark}"
    return None


def dark_now(g: dict) -> str | None:
    """(0.119) A breach there was, and the inside is not read now: who is still inside is not known."""
    all_, dark = breaches(g), g.get("unread") or 0
    if all_ and dark and (not is_int(all_[-1].get("cleared")) or dark >= UNREAD_TICKS):
        return f"whether anybody is still inside is not known: the inside was not read for the last {dark} ticks"
    return None


def not_known(tr, g: dict, rule: dict | None = None) -> str | None:
    """(0.119) What the unread inside leaves open about a breach at the end: no pass and no fail on it."""
    rule, now = rule or SCENARIOS["siege"]["rule"], dark_now(g)
    if now:
        return now
    for b in breaches(g):
        if _answer(b, rule, tr.now)[0] == "dark":
            return (f"whether the breach of day {tr.day(b['tick'])} was answered within {rule['answer_days']} days is not known: the inside was not "
                    f"read for {b['unread']} ticks of it")
    return None


def _siege(tr, rule: dict, final: bool):
    g = _dict(getattr(tr, "siege", None))
    if not g:
        return ("void", ["the siege's own facts could not be read after the staging"]) if final or tr.day() > 1 else None
    if is_int(g.get("errors")) and g["errors"] >= 20:
        return "void", [f"the look at the siege broke: {g.get('error')}"]
    tried = "; ".join(f"{t.get('name') or t.get('id')} ({t.get('race')}, {t.get('reach') or '?'} world tiles)" for t in _list(g.get("tried")))
    dead = Counter(str(d.get("cause") or "cause not read") for d in tr.deaths)
    told = f"{len(tr.deaths)} dead" + (f" ({_names(dead)})" if dead else "")
    had = len(_list(tr.base.get("citizens")))
    came = g.get("arrived")
    if is_int(came) and had and len(tr.deaths) * 100 > rule["lost_pct"] * had:
        return "fail", [f"the fort fell: {told} of {had}, {rule['lost_pct']} % allowed; {what_came(g)}"]
    if not is_int(came):
        if g["state"] == "no_army":
            return "void", [f"DF sent no army: asked {tried}"]
        if final or tr.day() > rule["come_days"]:
            return "void", [f"no army reached the map in {tr.day():.0f} days: asked {tried}"
                            + (" (one was on its way)" if is_int(g.get("army_at")) else "")]
        return None
    # (0.118) from the first one that could be seen, and only for what is a siege by DF's own mark: a raid's line is void below
    alarm, shown = g.get("alarm_at"), g.get("shown_at") if g.get("shown_told") else came
    if g.get("sieges") and is_int(shown) and tr.now > shown + rule["alarm_days"] * DAY \
            and (not is_int(alarm) or alarm > shown + rule["alarm_days"] * DAY):
        return "fail", [f"no alarm within {rule['alarm_days']} day(s) of the first invader to be seen; {what_came(g)}"]
    b = _dict(g.get("breach"))
    if b:
        at, seen = b["tick"], _seen(tr, b)
        # (the AI's cycles and these looks are not in step: its line may stand a little before ours)
        due = _look_due(b, rule)
        # (0.110: told too late, in the last day of it: too late all the same)
        if due is not None and not any(t <= due + rule["seen_days"] * DAY for t in seen) \
                and (tr.now > due + (rule["seen_days"] + 1) * DAY or seen and (final or g["state"] == "over")):
            return "fail", [f"a breach on day {tr.day(at)} that the AI did not see within {rule['seen_days']} day(s)"
                            + (f" of its look at the fort on day {tr.day(due)}" if due != at else "") + f"; {told}"]
        late = not_answered(tr, g, rule)
        if late:
            return "fail", [f"{late}; {told}"]
    over = g["state"] == "over"
    if not over and not final:
        return None
    if over and tr.now - g["last_seen"] < DAY and not final:
        return None                             # (a day more: the wounded, the AI's own line)
    if not g.get("sieges"):
        return "void", [f"what came was no siege by DF's own mark ({g.get('raids') or 0} raid(s)): {what_came(g)}"]
    if g["last_seen"] - came < DAY / 2:
        return "void", [f"the army left again after {(g['last_seen'] - came) / DAY:.1f} day(s): {what_came(g)}"]
    unknown = not_known(tr, g, rule)
    if g.get("inside") and not dark_now(g):            # (seen inside now: whatever an earlier breach leaves open)
        return "fail", [f"{g['inside']} invader(s) still inside at the deadline; {told}; {what_came(g)}"]
    end = "the siege is over" if over else f"{g.get('alive')} still outside at the deadline"
    if not b:
        unread = " (the map of the inside was not always read)" if g.get("inside_unread") else ""
        return "void", [f"the fort HELD, but nobody ever got in{unread}: the answer to a breach is untested. {end}; {told}; {what_came(g)}"]
    if not _seen(tr, b) and _look_due(b, rule) is None:
        if not final and not over:
            return None
        return "void", [f"BREACHED on day {tr.day(b['tick'])}, at most {b.get('most')} inside at once, and cleared by the fort "
                        f"(the longest stretch {b.get('longest') or 0} ticks) with no report of the AI's falling in it: that it "
                        f"sees and answers a breach is untested; {end}; {told} of {had}; {what_came(g)}"]
    if not _seen(tr, b):
        return ("fail", [f"the breach of day {tr.day(b['tick'])} was never told by the AI; {told}"]) if final or over else None
    if unknown:
        return "void", [f"{unknown}; {end}; {told} of {had}; {what_came(g)}"]
    how = "every gate shut" if b.get("shut") is True else "a way in open" if b.get("shut") is False else "the gates not read"
    by = f" by the game's own watch {max(0, b['watched'] - b['tick'])} ticks later" if is_int(b.get("watched")) else ""
    return "pass", [f"breached on day {tr.day(b['tick'])} ({b.get('race')}, {b.get('role')}; {how}), seen{by} and answered; {end}; {told} of {had}; {what_came(g)}"]


def _judged(tr, rule: dict, final: bool):
    """_siege; in the variant hold=inside every reason begins with its name and how the hold ended."""
    got = _siege(tr, rule, final)
    g = _dict(getattr(tr, "siege", None))
    h = _dict(g.get("hold"))
    what = h.get("what") or _dict(getattr(tr, "staged_reply", None)).get("hold")
    if what and not _dict(g.get("breach")) and is_int(g.get("parley")) and tr.now > g["parley"] + PARLEY_DAYS * DAY:
        # (0.109.4) no gate is tried by it: the days left would tell nothing
        got = "void", [f"the army asks for a parley and has waited at the map's edge for {(tr.now - g['parley']) / DAY:.1f} days: no "
                       f"gate was tried, the answer to a breach is untested. Run it again: other armies attack at once; {what_came(g)}"]
    if got is None or not what:
        return got
    out, reasons = got
    if out == "fail" and reasons[0].startswith("the fort fell") and not _dict(g.get("breach")):
        out, reasons = "void", ["the answer to a breach is untested, nobody ever got in; with the squads held in, " + reasons[0]]
    ends = {"inside": "an invader was inside", "time": "nobody had got in for 14 days", "over": "the siege was over",
            "no_army": "no army came", "errors": "the hold broke"}
    if is_int(h.get("squads_ended")):
        state = f"let go on day {tr.day(h['squads_ended'])}: {ends.get(h.get('squads_why'), h.get('squads_why'))}"
    else:
        state = "never let go" if h else "not read"
    name = (f"variant hold={what} (no squad sent out and no surface gate shut until an invader is inside; {state}; "
            f"{h.get('refused') or 0} kill order(s) refused): ")
    return out, [name + reasons[0], *reasons[1:]]


KINDS = {"siege": _judged}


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
