"""(0.119) A great beast at the shut gate (merged into scenario_defs, as scenario_brook is; the game's side: lua/ai-scenario-dry.lua).
Every surface gate shut, everybody in, a titan of this world (or another that walks and breaks buildings) 15-25 tiles outside.

    gate_beast  the squads can beat it, food and drink in store (planner_beast_gate; the owner, 28 Dec: "dwarves shouldnt just hide
                forever, if the beast is something they can kill they should attack it"). Gone out and it is dead, or caught: a pass.
                Nobody sent in two days, or it lives three days after they were out: a fail
    dry_gate    one too strong for them (planner_lastout, the owner's decision of 27 Dec). A day with the stores as they are: nobody
                goes. Then food and drink deleted: nobody for half a day more (lastout_dry_ticks), then the alarm, the kill orders,
                the gates, the squads out, whatever the odds. "Too strong" is the bench's own setting: both bars at STRONG, for the
                fort of 28 Dec had 55 soldiers at 12.6x and 21x of the titans of its world, and no beast there is thirty times as strong

The fight is played out in both, FIGHT days at most. In dry_gate its end and their deaths are told, not judged: 0.05x is allowed there.
void: it got in by itself, or was gone, before anybody was sent. `--switches-off lastout_on` has to fail dry_gate: nobody goes.
`--switches-off beastgate_on` fails gate_beast only where raised bridges alone shut the fort: one a hatch holds has it "in reach", and
the military rules go by themselves (fort B, 28 Dec).
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import is_int

DAY = 1200
WAIT = 600                      # lastout_dry_ticks as shipped: before that nobody goes
STRONG = 99                     # x: no squads of any fort reach it
FIGHT = 3                       # days the fight is watched once they are out

SCENARIOS: dict[str, dict] = {
    "gate_beast": {
        "about": "a great beast the squads can beat at the shut gate, food and drink in store: out at it within two days, and it dies",
        "stage": ("dry_gate", {"keep": True}), "tries_days": 6, "when": {"day": 1}, "days": 7, "ask": {"scenes": True},
        "config": {"beastgate_on": True, "bait_on": False, "ambush_on": False},
        "rule": {"kind": "gate_beast", "send_days": 2, "out_days": 1.5}},
    "dry_gate": {
        "about": "a great beast too strong for the squads at the shut gate: nobody goes out while there is food and drink; both gone, nobody for half a day, then "
                 "the alarm up and the squads out at it together within three days",
        "stage": ("dry_gate", {}), "tries_days": 6, "when": {"day": 1}, "days": 10, "ask": {"scenes": True},
        "config": {"lastout_on": True, "bait_on": False, "ambush_on": False, "parley_go_ratio": STRONG, "fight_ratio": STRONG},
        "rule": {"kind": "dry_gate", "send_days": 3, "out_days": 1.5, "settle_ticks": 600, "share": 0.5}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _beat(tr, rule, final, s):
    t, sent, out, end = tr.now, s.get("sent_at"), s.get("out_at"), s.get("dead_at") or s.get("caged_at")
    got_in = s.get("in_at")
    lost = f"{len(tr.deaths)} of ours dead"
    if is_int(got_in) and (not is_int(sent) or got_in <= sent):
        return "void", [f"the beast got into the fort by itself {_on(tr, got_in)}, before anybody was sent: not tested"]
    if not is_int(sent):
        if is_int(end) or is_int(s.get("gone_at")) or "resolved" in tr.steps:
            return "void", ["the beast was gone before anybody was sent: not tested"]
        if t - s["placed_at"] > rule["send_days"] * DAY or final and t - s["placed_at"] > DAY:
            return "fail", [f"they hid: no squad sent at it in {(t - s['placed_at']) / DAY:.1f} days (the journal's beast_gate line says why), "
                            f"the alarm {'up' if s.get('alarm') else 'not up'}, the gates {s.get('gates') or 'not read'}, {lost}"]
        return ("void", ["not long enough to tell"]) if final else None
    words = f"sent {_on(tr, sent)}, the gates open {_on(tr, s.get('opened_at'))}, out {_on(tr, out)}: {s.get('squads') or 0} squad(s), " \
            f"{s.get('out') or 0} soldier(s) at a time, {lost}" + (f"; the nearest {s['near']} tile(s) from it" if is_int(s.get("near")) else "")
    if is_int(end) and not (is_int(out) and out <= end):
        return "void", [f"the beast was {'dead' if is_int(s.get('dead_at')) else 'caught'} {_on(tr, end)} before any soldier was seen outside: not tested: {words}"]
    if is_int(end):
        return "pass", [f"they went out and the beast is {'dead' if is_int(s.get('dead_at')) else 'caught'} {_on(tr, end)}: {words}"]
    if is_int(s.get("gone_at")):
        return "void", [f"the beast left the map {_on(tr, s['gone_at'])}: {words}"]
    if not is_int(out):
        if t - sent > rule["out_days"] * DAY or final:
            return "fail", [f"sent, but nobody of them came out: {words}"]
        return None
    if t - out > FIGHT * DAY or final:
        return "fail", [f"the beast lives {(t - out) / DAY:.1f} days after they were out: {words}"]
    return None


def _dry(tr, rule, final, s):
    t = tr.now
    dry, sent, out, opened = s.get("dry_at"), s.get("sent_at"), s.get("out_at"), s.get("opened_at")
    got_in, first = s.get("in_at"), s["fed_sent"] if is_int(s.get("fed_sent")) else sent
    if is_int(got_in) and (not is_int(first) or got_in <= first):       # (an order in the same look or later is for one inside)
        return "void", [f"the beast got into the fort by itself {_on(tr, got_in)}, before anybody was sent: not tested"]
    if is_int(s.get("fed_sent")):
        return "fail", [f"a squad was sent at it {_on(tr, s['fed_sent'])}, with food and drink still in store"]
    gone = "resolved" in tr.steps or is_int(s.get("dead_at"))
    if not is_int(sent):
        now = f"the alarm {'up' if s.get('alarm') else 'not up'}, the gates {s.get('gates') or 'not read'}"
        if gone:
            return "void", ["the beast was gone before anybody was sent: not tested"]
        if is_int(dry) and t - dry > rule["send_days"] * DAY or final and is_int(dry) and t - dry > DAY:
            return "fail", [f"no food and no drink for {(t - dry) / DAY:.1f} days, and no squad was sent at it ({now})"]
        return ("void", [f"the stores were not empty long enough to tell ({s.get('phase')}, {s.get('removed') or 0} items taken; {now})"]) if final else None
    # the AI's half day runs from no food or no drink in its own count; the bench takes the forbidden and the last few away after that
    dry = min(x for x in (dry, s.get("none_at")) if is_int(x)) if is_int(dry) or is_int(s.get("none_at")) else None
    if not is_int(dry) or sent - dry < WAIT:
        return "fail", ["a squad was sent " + (f"{sent - dry} ticks after the last food was gone" if is_int(dry) else "before the last food was gone") + f": {WAIT} are waited"]
    words = f"nobody went while there was food; all gone {_on(tr, dry)}, the first order {sent - dry} ticks after"
    if s.get("sent_alarm") is not True:
        return "fail", [f"the squads were sent with no alarm up: {words}"]
    if not is_int(out):
        if gone:
            return "void", [f"the beast was gone before a squad was out: {words}"]
        if t - sent > rule["out_days"] * DAY or final:
            return "fail", [f"sent, but nobody of them came out in {(t - sent) / DAY:.1f} days, the gates {'opened ' + _on(tr, opened) if is_int(opened) else 'never opened'}: {words}"]
        return None
    gone = gone or is_int(s.get("caged_at")) or is_int(s.get("gone_at"))
    if t - out < FIGHT * DAY and not (gone and t - out >= rule["settle_ticks"]) and not final:
        return None                                 # (the squads that gather longer; and the fight is played out)
    n, of = s.get("squads") or 0, s.get("ready") or 0
    stayed = [str(i) for i in s.get("stayed") or []] if isinstance(s.get("stayed"), list) else []
    words += f", the gates open {_on(tr, opened)}, out {_on(tr, out)}: {n} squad(s), {s.get('out')} soldier(s) at a time, {len(tr.deaths)} of ours dead" \
             + (f"; {len(stayed)} of {of} squads with three fit men or more never sent (squad {', '.join(stayed)}: training only, on your orders, or not fit by the AI's measure)" if stayed else "") \
             + (f"; the nearest {s['near']} tile(s) from it" if is_int(s.get("near")) else "") + ("; the beast is dead" if is_int(s.get("dead_at")) else "; the beast is caught" if is_int(s.get("caged_at")) else "; the beast lives")
    if of and (of - len(stayed)) < rule["share"] * of:
        return "fail", [f"most of the fit squads stayed in: {words}"]
    return "pass", [words]


KINDS = {"dry_gate": _judged(_dry), "gate_beast": _judged(_beat)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    if play == "void":
        return {"op": "dry_gate", "scene": {"phase": "fed", "placed_at": zero, "removed": 0, "in_at": zero + 600, "gates": "shut", "alarm": True}}
    if name == "gate_beast":
        s = {"phase": "kept", "placed_at": zero, "removed": 0, "alarm": True, "gates": "shut"}
        if play == "pass" and t >= zero + 600:
            s.update(gates="open", sent_at=zero + 500, sent_alarm=True, opened_at=zero + 550, out_at=zero + 600, out=30, squads=3, near=1)
            if t >= zero + DAY:
                s["dead_at"] = zero + DAY
        return {"op": "dry_gate", "scene": s}
    dry, went = zero + DAY, zero + DAY + 900
    s = {"phase": "dry" if t >= dry else "fed", "placed_at": zero, "removed": 500 if t >= dry else 0, "alarm": True, "gates": "shut"}
    if t >= dry:
        s["dry_at"] = dry
    if play == "pass" and t >= went:
        s.update(gates="open", sent_at=went, sent_alarm=True, opened_at=went + 100, out_at=went + 300, out=18, squads=3, ready=3, stayed=[], near=1)
    return {"op": "dry_gate", "scene": s}
