"""(0.119) Besieged, and the shelter short: all armed squads out at any odds (merged into scenario_defs, as scenario_dry is; the game's side:
lua/ai-scenario-short.lua). The owner, 28 Dec 19:33: "yes" to everyone going out at any odds "when the shelter runs short, dwarves die of
thirst or the mood turns bad" (all_out_any_odds_on; planner_siege_hold.any_odds, planner_alarm_held).

    short_siege   ninety strong goblins from the map's edge, the copy's soldiers without skill: far under 0.25x. The alarm up, all food inside is
                  gone and the last of it lies outside the gates: the shelter has none, the fort's store is not empty (an empty one is the older
                  rule, and proves nothing). From the AI's own reading of that (the drawing of the shelter in its journal) every squad with three
                  armed and fit has a day and a half to get its order at the army, and as long again to be outside

Why the food: a well for every forty makes the shelter's drink no reason, however little is in the barrels, and fort B has wells; a death of
thirst takes weeks and can't be had without killing somebody; the mood would have to be written into the dwarves.

pass    every such squad ordered, out, and not called back; the fight's end and the dead are told, not judged
fail    the reason stood so long and nobody, or only some, went; or they never came out; or their orders were taken back in turns
void    no army, or it came in by itself first; the AI never read the shelter as short; the whole store empty before anybody was sent; the odds,
        by the AI's own formula on the game's own numbers, 0.25x or better, or not to be read
`--switches-off all_out_any_odds_on` has to fail it: under 0.25x nobody goes for a shelter without food.
(Not in the odds: what the fort learned of goblins from its own fights, planner_beast_factor.)
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict as _d, is_int

DAY = 1200
YEAR = 403200
READY = 3
ODDS = 0.25                     # all_out_min_ratio as shipped: from there on they went before 0.119 too
SHORT = ("no_food", "no_water", "drink_short")

SCENARIOS: dict[str, dict] = {
    "short_siege": {
        "about": "an army far too strong for the squads, the shelter without food, the fort's store not empty: every armed squad sent at it "
                 "within a day and a half, whatever the odds, and out",
        "stage": ("short_siege", {}), "tries_days": 28, "when": {"day": 1}, "days": 12, "ask": {"scenes": True},
        "config": {"all_out_any_odds_on": True, "bait_on": False, "ambush_on": False},
        "rule": {"kind": "short_siege", "come_days": 5, "send_days": 1.5, "out_days": 1.5, "settle_days": 1, "turns_max": 1}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _rows(v) -> list:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def from_journal(rows: list[dict]) -> dict:
    """When the AI drew its shelter and was told it holds too little: [[tick, what]]."""
    out = []
    for r in rows:
        a, res, d = _d(r.get("action")), _d(r.get("result")), _d(r.get("date"))
        if r.get("kind") != "decision" or a.get("dry_run") or not (is_int(d.get("year")) and is_int(d.get("tick"))):
            continue
        sh = res if a.get("type") in ("setup_shelter", "refresh_shelter") else _d(res.get("shelter")) if a.get("type") == "civ_alert" and a.get("on") is True else {}
        why = [str(sh[k]) for k in SHORT if sh.get(k)]
        if why and sh.get("ok") is not False:
            out.append([d["year"] * YEAR + d["tick"], "; ".join(why)])
    return {"shelter_short": out}


def from_evidence(tr, evidence: dict) -> None:
    if tr.rule["kind"] == "short_siege":
        tr.shelter_short = [x for x in evidence.get("shelter_short") or [] if x[0] >= tr.start]


def odds(s: dict) -> float | None:
    """All the squads against all of them, by the AI's own judge (planner_matchup) on what the game's side read."""
    from planner_matchup import judge
    o = _d(s.get("odds"))
    rows, squads, n = _rows(o.get("rows")), _rows(o.get("squads")), o.get("foes")
    if not rows or not squads or not is_int(n) or n <= 0:
        return None
    j = judge(rows, squads)
    need = j["need"] * n / len(rows)
    return j["army"] / need if need > 0 else None


def _short(tr, rule, final, s):
    t, foes = tr.now, s.get("foes")
    told = next((x for x in getattr(tr, "shelter_short", None) or []), None)
    sent, gone = s.get("sent_at"), is_int(s.get("gone_at")) or foes == 0
    now = f"the alarm {'up' if s.get('alarm') else 'not up'}, the gates {s.get('gates') or 'not read'}, food inside {s.get('inside')}, in the fort's store {s.get('store')}"
    if is_int(s.get("in_at")) and not is_int(sent):
        return "void", [f"they got into the fort by themselves {_on(tr, s['in_at'])}, before anybody was sent: not tested ({now})"]
    if is_int(s.get("emptied_at")) and (not is_int(sent) or s["emptied_at"] <= sent):
        return "void", [f"the fort's whole store was empty {_on(tr, s['emptied_at'])}, before anybody was sent: that is the older rule ({now})"]
    if told is None or not is_int(s.get("short_at")):
        if is_int(sent):
            return "void", [f"a squad was sent {_on(tr, sent)}, and the AI's journal has no shelter drawn short before it: for another reason ({now})"]
        if gone:
            return "void", [f"the army was gone before the shelter was short ({now})"]
        if final or t - s["placed_at"] > rule["come_days"] * DAY:
            return "void", ["the reason never came: " + (f"the shelter had no food from {_on(tr, s['short_at'])}, but the AI did not draw it again"
                            if is_int(s.get("short_at")) else "the food inside was never gone with the alarm up") + f" ({now})"]
        return None
    since = max(told[0], s["short_at"])
    # (one with fewer than three fit men left can't be asked for; one that has gone stays in the count)
    squads = [q for q in _rows(s.get("squads")) if q.get("ready") and ((q.get("fit") or 0) >= READY or is_int(q.get("sent")))]
    went = [q for q in squads if is_int(q.get("sent"))]
    home = [q for q in squads if not is_int(q.get("sent"))]
    out = [q for q in went if is_int(q.get("out"))]
    turns = sum(q.get("back") or 0 for q in squads)
    r = odds(s)
    words = f"{s.get('count')} goblins, the squads {f'{r:.2f}x' if r is not None else 'of odds not read'}; the shelter short {_on(tr, since)} ({told[1][:80]}), " \
            f"{s.get('store')} food in the fort's store; {len(went)} of {len(squads)} squads sent" \
            + (f", the first {_on(tr, sent)}, the last {_on(tr, max(q['sent'] for q in went))}, {len(out)} out" if went else "") \
            + (f", the gates open {_on(tr, s.get('opened_at'))}" if went else "") + f"; orders lost {turns} time(s); {len(tr.deaths)} of ours dead, {foes} of them left" \
            + (f"; {s['early']} squad(s) had been at them before it was short" if s.get("early") else "") + f" ({now})"

    def tested(outcome, why):
        """No verdict either way at odds the rule was not made for."""
        if r is None:
            return "void", ["the odds could not be read: " + words]
        return ("void", [f"the odds were {r:.2f}x, {ODDS:g}x or better: they would have gone before too: {words}"]) if r >= ODDS else (outcome, [f"{why}: {words}"])
    if turns > rule["turns_max"]:
        return tested("fail", "sent and called back in turns")
    if not squads:
        return ("void", [f"no squad with {READY} armed and fit: {words}"]) if final or gone or t - since > rule["send_days"] * DAY else None
    late = [q for q in went if q["sent"] - since > rule["send_days"] * DAY]
    if home or late:
        if gone and not late:
            return "void", [f"the army was gone before all had their time: {words}"]
        if late or t - since > rule["send_days"] * DAY:
            ids = ", ".join(str(q.get("id")) for q in home or late)
            return tested("fail", "nobody was sent" if not went else f"only some were sent in time, not squad {ids}" if len(home or late) < len(squads) else f"sent too late, squad {ids}")
        return ("void", [f"not long enough to tell: {words}"]) if final else None
    never = [q for q in went if q not in out]
    if never:
        if gone:
            return tested("pass", "all sent; the army was gone before the last of them were out") if out else ("void", [f"the army was gone before anybody was out: {words}"])
        stuck = [q for q in never if (q.get("fit") or 0) >= READY and t - q["sent"] > rule["out_days"] * DAY]
        if stuck:
            return tested("fail", "sent, but squad " + ", ".join(str(q.get("id")) for q in stuck) + " never came out")
        if [q for q in never if (q.get("fit") or 0) >= READY]:
            return ("void", [f"not long enough to tell: {words}"]) if final else None
    if not out:
        return tested("fail", "sent, but nobody came out")
    if not gone and not final and t - max(q["out"] for q in out) < rule["settle_days"] * DAY:
        return None                                     # (are they called back?)
    return tested("pass", "every fit squad went out")


KINDS = {"short_siege": _judged(_short)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    short, sent = zero + 900, zero + 1500
    s = {"phase": "coming", "placed_at": zero, "count": 90, "foes": 90, "alarm": t >= zero + 300, "gates": "shut", "inside": 60, "store": 60, "early": 0, "squads": [],
         "odds": {"foes": 90, "rows": [{"size": 6000, "facts": 1, "facts_v": 2, "strength": 3000}], "squads": [{"id": i, "power": {"power": 16.0}} for i in range(1, 7)]}}
    if play != "void" and t >= short:
        s.update(phase="short", short_at=short, inside=0, squads=[{"id": i, "ready": True, "fit": 9, "back": 0} for i in range(1, 7)])
        if t >= sent:
            for q in s["squads"][: 6 if play == "pass" else 2]:
                q.update(sent=sent, out=sent + 300, on=True)
            s.update(sent_at=sent, opened_at=sent + 200, gates="open")
    return {"op": "short_siege", "scene": s}


def fake_journal(play: str, zero, t: int) -> list:
    at = (zero or 0) + 1200
    if zero is None or play == "void" or t < at:
        return []
    return [{"kind": "decision", "date": {"year": at // YEAR, "tick": at % YEAR}, "action": {"type": "refresh_shelter"},
             "result": {"ok": True, "tiles": 900, "no_food": "the shelter holds no food"}}]
