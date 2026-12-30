"""(0.119) Besieged, and the shelter short: all armed squads out at any odds (merged into scenario_defs, as scenario_dry is; the game's side:
lua/ai-scenario-short.lua). The owner, 28 Dec 19:33: "yes" to everyone going out at any odds "when the shelter runs short, dwarves die of
thirst or the mood turns bad" (all_out_any_odds_on; planner_siege_hold.any_odds, planner_alarm_held).

    short_siege   a hundred and twenty strong goblins (ninety at least) from the map's edge, the copy's soldiers without skill: far under 0.25x. The alarm up, all food inside is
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

An order counts from its first tick, and only one given after the AI's reading: a squad that was at the army already then is left out of the
count and told (void if that is all of them). Out is a man who was inside after the order and is outside now.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict as _d, is_int

DAY = 1200
YEAR = 403200
READY = 3
BACK = 900                      # (0.120) Same call-back interval as the scene.
ODDS = 0.25                     # all_out_min_ratio as shipped: from there on they went before 0.119 too
SHORT = ("no_food", "no_water", "drink_short")

SCENARIOS: dict[str, dict] = {
    "short_siege": {
        "about": "an army far too strong for the squads, the shelter without food, the fort's store not empty: every armed squad sent at it "
                 "within a day and a half, whatever the odds, and out",
        "stage": ("short_siege", {}), "tries_days": 28, "when": {"day": 1}, "days": 14, "ask": {"scenes": True},
        "config": {"all_out_any_odds_on": True, "bait_on": False, "ambush_on": False},
        "rule": {"kind": "short_siege", "come_days": 8, "send_days": 1.5, "out_days": 1.5, "settle_days": 1, "turns_max": 1}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _rows(v) -> list:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def from_journal(rows: list[dict]) -> dict:
    """Each drawing of the shelter by the AI, and what it was told is short in it: [[tick, "" or what]]; and the food it counted
    in each: [[tick, units]] (0.119 n5: "did not draw it again" was said of runs with three to five drawings that counted 86 to 120)."""
    out, food = [], []
    for r in rows:
        a, res, d = _d(r.get("action")), _d(r.get("result")), _d(r.get("date"))
        if r.get("kind") != "decision" or a.get("dry_run") or not (is_int(d.get("year")) and is_int(d.get("tick"))):
            continue
        sh = res if a.get("type") in ("setup_shelter", "refresh_shelter") else _d(res.get("shelter")) if a.get("type") == "civ_alert" and a.get("on") is True else {}
        why = [str(sh[k]) for k in SHORT if sh.get(k)]
        if is_int(sh.get("tiles")) and sh.get("ok") is not False:
            out.append([d["year"] * YEAR + d["tick"], "; ".join(why)])
            food.append([out[-1][0], sh.get("food_units")])
    return {"shelter_short": out, "shelter_food": food}


def from_evidence(tr, evidence: dict) -> None:
    if tr.rule["kind"] == "short_siege":
        tr.shelter_short = [x for x in evidence.get("shelter_short") or [] if x[0] >= tr.start]
        tr.shelter_food = evidence.get("shelter_food") or []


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


def _spells(q: dict, since: int | None = None) -> list:
    # (0.120) Join brief gaps and keep the first departure. A loss ends the group; `since`, the AI's reading, parts what was
    # over before it from what came after: that one answers it.
    joined = []
    for row in _rows(q.get("spells")):
        if not is_int(row.get("from")):
            continue
        spell = dict(row, to=row.get("to"))
        if joined:
            last = joined[-1]
            end = last["to"]
            across = is_int(since) and is_int(end) and end <= since < spell["from"]
            if not last.get("lost") and is_int(end) and spell["from"] - end < BACK and not across:
                spell["from"] = last["from"]
                if is_int(last.get("out")):
                    spell["out"] = last["out"]
                joined[-1] = spell
                continue
        joined.append(spell)
    return joined


def _reason(drawn: list, starts: list):
    """[tick, what] from which on the AI knew it short: the run of short drawings that still lasts, or the one an order was given in."""
    run = None
    for tick, why in drawn:
        if why:
            run = run or [tick, why]
        elif run and not any(run[0] < x <= tick for x in starts):
            run = None
    return run


def _drawn_since(tr, since) -> str:
    """What the AI's drawings after `since` said of the food, when none of them called the shelter short."""
    got = [x for x in getattr(tr, "shelter_food", None) or [] if x[0] >= since]
    if not got:
        return "but the AI did not draw it again"
    return f"but the AI drew it {len(got)} time(s) after that and never read it as short (the last {_on(tr, got[-1][0])}, {got[-1][1]} food counted)"


def _short(tr, rule, final, s):
    t, foes = tr.now, s.get("foes")
    every = _rows(s.get("squads"))
    starts = [x["from"] for q in every for x in _spells(q)]
    told = _reason(getattr(tr, "shelter_short", None) or [], starts)
    gone = is_int(s.get("gone_at")) or foes == 0
    now = f"the alarm {'up' if s.get('alarm') else 'not up'}, the gates {s.get('gates') or 'not read'}, food inside {s.get('inside')}, in the fort's store {s.get('store')}"
    since = told[0] if told else None
    # the answer of each squad: its first order after the reading. One at the army already when it came can give none
    before = [q for q in every if told and any(x["from"] <= since and not (is_int(x.get("to")) and x["to"] <= since) for x in _spells(q, since))]
    answer = {q.get("id"): next((x for x in _spells(q, since) if x["from"] > since), None) for q in every if told and q not in before}
    sent = min((x["from"] for x in answer.values() if x), default=None)
    if is_int(s.get("in_at")) and (sent is None or s["in_at"] <= sent):
        return "void", [f"they got into the fort by themselves {_on(tr, s['in_at'])}, before anybody was sent for the shelter's sake: not tested ({now})"]
    if is_int(s.get("emptied_at")) and (sent is None or s["emptied_at"] <= sent):
        return "void", [f"the fort's whole store was empty {_on(tr, s['emptied_at'])}, before anybody was sent: that is the older rule ({now})"]
    if told is None:
        if gone:
            return "void", [f"the army was gone before the AI read the shelter as short ({now})"]
        if final or t - s["placed_at"] > rule["come_days"] * DAY:
            return "void", ["the reason never came: " + (f"the shelter had no food from {_on(tr, s['short_at'])}, " + _drawn_since(tr, s["short_at"])
                            if is_int(s.get("short_at")) else "the food inside was never gone with the alarm up") + f" ({now})"]
        return None
    # (one with fewer than three fit men left can't be asked for; one that has gone stays in the count)
    squads = [q for q in every if q not in before and q.get("ready") and ((q.get("fit") or 0) >= READY or answer[q.get("id")])]
    went = [(q, answer[q.get("id")]) for q in squads if answer[q.get("id")]]
    home = [q for q in squads if not answer[q.get("id")]]
    out = [(q, x) for q, x in went if is_int(x.get("out"))]
    turns = sum(1 for q, first in went for x in _spells(q) if x["from"] >= first["from"] and x.get("lost"))
    r = odds(s)
    words = f"{s.get('count')} goblins, the squads {f'{r:.2f}x' if r is not None else 'of odds not read'}; the shelter short {_on(tr, since)} ({told[1][:80]}), " \
            f"{s.get('store')} food in the fort's store; {len(went)} of {len(squads)} squads sent" \
            + (f", the first {_on(tr, sent)}, the last {_on(tr, max(x['from'] for _q, x in went))}, {len(out)} out" if went else "") \
            + (f", the gates open {_on(tr, s.get('opened_at'))}" if went else "") + f"; orders lost {turns} time(s); {len(tr.deaths)} of ours dead, {foes} of them left" \
            + (f"; not counted: {len(before)} squad(s) at them already when it ran short" if before else "") + f" ({now})"

    # (0.120) Report the fetches and forbidden stacks.
    if s.get("fetched"):
        words += f"; {s['fetched']} of ours fetched in as the alarm came"
    if s.get("hidden"):
        words += f"; {s['hidden']} stack(s) inside that could not be taken away were forbidden"

    def names(qs):
        return ", ".join(str(q.get("id")) for q in qs)

    def tested(outcome, why):
        """No verdict either way at odds the rule was not made for."""
        if r is None:
            return "void", ["the odds could not be read: " + words]
        return ("void", [f"the odds were {r:.2f}x, {ODDS:g}x or better: they would have gone before too: {words}"]) if r >= ODDS else (outcome, [f"{why}: {words}"])
    send, leave = rule["send_days"] * DAY, rule["out_days"] * DAY
    if turns > rule["turns_max"]:
        return tested("fail", "sent and called back in turns")
    if not squads:
        why = "every squad was at them already, for another reason" if before else f"no squad with {READY} armed and fit"
        return ("void", [f"{why}: {words}"]) if final or gone or t - since > send else None
    late = [q for q, x in went if x["from"] - since > send]
    slow = [q for q, x in out if x["out"] - x["from"] > leave]
    if late:
        return tested("fail", f"sent too late, squad {names(late)}")
    if slow:
        return tested("fail", f"sent, but out too late, squad {names(slow)}")
    ended = s["gone_at"] if is_int(s.get("gone_at")) else t          # (nobody owes anything once the army is gone)
    if home:
        if ended - since > send:
            return tested("fail", "nobody was sent" if not went else f"only some were sent in time, not squad {names(home)}")
        if gone:
            return "void", [f"the army was gone before all had their time: {words}"]
        return ("void", [f"not long enough to tell: {words}"]) if final else None
    never = [(q, x) for q, x in went if not is_int(x.get("out"))]
    stuck = [q for q, x in never if ended - x["from"] > leave and (q.get("fit") or 0) >= READY]
    if stuck:
        return tested("fail", f"sent, but squad {names(stuck)} never came out")
    waits = [q for q, _x in never if (q.get("fit") or 0) >= READY]
    if waits or not out:
        if gone:
            return "void", [f"the army was gone before squad {names(waits or [q for q, _x in never])} had its time to come out: {words}"]
        if not waits:
            return "void", [f"those sent were unfit before any of them was out: {words}"]
        return ("void", [f"not long enough to tell: {words}"]) if final else None
    if not gone and not final and t - max(x["out"] for _q, x in out) < rule["settle_days"] * DAY:
        return None                                     # (are they called back?)
    return tested("pass", "every fit squad went out")


KINDS = {"short_siege": _judged(_short)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    short, sent = zero + 900, zero + 1500
    s = {"phase": "coming", "placed_at": zero, "count": 120, "foes": 120, "alarm": t >= zero + 300, "gates": "shut", "inside": 60, "store": 60, "squads": [],
         "odds": {"foes": 120, "rows": [{"size": 6000, "facts": 1, "facts_v": 2, "strength": 3000}], "squads": [{"id": i, "power": {"power": 16.0}} for i in range(1, 7)]}}
    if play != "void" and t >= short:
        s.update(phase="short", short_at=short, inside=0, squads=[{"id": i, "ready": True, "fit": 9, "spells": []} for i in range(1, 7)])
        if t >= sent:
            for q in s["squads"][: 6 if play == "pass" else 2]:
                q["spells"] = [{"from": sent, "out": sent + 300}]
            s.update(opened_at=sent + 200, gates="open")
    return {"op": "short_siege", "scene": s}


def fake_journal(play: str, zero, t: int) -> list:
    at = (zero or 0) + 1200
    if zero is None or play == "void" or t < at:
        return []
    return [{"kind": "decision", "date": {"year": at // YEAR, "tick": at % YEAR}, "action": {"type": "refresh_shelter"},
             "result": {"ok": True, "tiles": 900, "no_food": "the shelter holds no food"}}]
