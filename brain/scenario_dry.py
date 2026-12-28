"""(0.119) A great beast at the shut gate of a fort with nothing left to eat or drink (merged into scenario_defs, as scenario_brook is;
the game's side: lua/ai-scenario-dry.lua; the rule it plays: planner_lastout, the owner's decision of 27 Dec).

    dry_gate    every surface gate shut, everybody in, a titan of this world (or another that walks and breaks buildings) 15-25 tiles
                outside. A day with the stores as they are: nobody goes. Then food and drink deleted: nobody for half a day more
                (lastout_dry_ticks), then the alarm, the kill orders, the gates, the squads out, whatever the odds

Their deaths are told, not counted: 0.05x is allowed here. Whether the beast dies is no question of this scene's.
void: it got in by itself, or was gone, before anybody was sent. `--switches-off lastout_on` has to fail: nobody goes.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import is_int

DAY = 1200
WAIT = 600                      # lastout_dry_ticks as shipped: before that nobody goes

SCENARIOS: dict[str, dict] = {
    "dry_gate": {
        "about": "a great beast at the shut gate: nobody goes out while there is food and drink; both gone, nobody for half a day, then "
                 "the alarm up and the squads out at it together within three days",
        "stage": ("dry_gate", {}), "tries_days": 6, "when": {"day": 1}, "days": 7, "ask": {"scenes": True},
        "config": {"lastout_on": True, "bait_on": False, "ambush_on": False},
        "rule": {"kind": "dry_gate", "send_days": 3, "out_days": 1.5, "settle_ticks": 600, "share": 0.5}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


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
    if t - out < rule["settle_ticks"] and not gone and not final:
        return None                                 # (the squads that gather longer)
    n, of = s.get("squads") or 0, s.get("ready") or 0
    stayed = [str(i) for i in s.get("stayed") or []] if isinstance(s.get("stayed"), list) else []
    words += f", the gates open {_on(tr, opened)}, out {_on(tr, out)}: {n} squad(s), {s.get('out')} soldier(s) at a time, {len(tr.deaths)} of ours dead" \
             + (f"; {len(stayed)} of {of} squads with three fit men or more never sent (squad {', '.join(stayed)}: training only, on your orders, or not fit by the AI's measure)" if stayed else "") \
             + (f"; the nearest {s['near']} tile(s) from it" if is_int(s.get("near")) else "") + ("; the beast is dead" if is_int(s.get("dead_at")) else "")
    if of and (of - len(stayed)) < rule["share"] * of:
        return "fail", [f"most of the fit squads stayed in: {words}"]
    return "pass", [words]


KINDS = {"dry_gate": _judged(_dry)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    if play == "void":
        return {"op": "dry_gate", "scene": {"phase": "fed", "placed_at": zero, "removed": 0, "in_at": zero + 600, "gates": "shut", "alarm": True}}
    dry, went = zero + DAY, zero + DAY + 900
    s = {"phase": "dry" if t >= dry else "fed", "placed_at": zero, "removed": 500 if t >= dry else 0, "alarm": True, "gates": "shut"}
    if t >= dry:
        s["dry_at"] = dry
    if play == "pass" and t >= went:
        s.update(gates="open", sent_at=went, sent_alarm=True, opened_at=went + 100, out_at=went + 300, out=18, squads=3, ready=3, stayed=[], near=1)
    return {"op": "dry_gate", "scene": s}
