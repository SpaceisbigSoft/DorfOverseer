"""(0.119) A great beast, a troll or other door-breaker, or a flier held off by the shut gate: beaten, lured into a trap, or waited for.

The owner, 28 Dec 18:02: "dwarves shouldnt just hide forever, if the beast is something they can kill they should attack it or lure
it into a trap if either makes sense to do at the time". Before, nobody ever went at one the raised bridges held: the military rules
look at enemies "in reach" only, the sortie for those held off (planner_alarm_held._plain) leaves these out, and planner_lastout waits
for an empty store. In the fake fort a titan stood outside at 15x for 20 days, the alarm up all the while. One decision, once a cycle:

  go     every squad fit to fight together reaches the bar for going out from the gate (planner_matchup.go_bar: the owner's 1.25x;
         `fight_ratio`, 2x, where it breathes, webs, burns or has powers the AI can't read). Only those who shoot count and go at a
         flier or at one no melee may close in on. So for `beastgate_look_ticks`; then the alarm, everybody in (or `beastgate_in_ticks`
         waited), the kill orders: the muster gathers them and the gates open behind them (sortie_out). Once it can walk to the
         dwarves the fight is the military rules' own: losses, recall, more squads
  trap   too strong, and it springs traps (TRAPAVOID read, and no): the bait room, ready, has it alone; or, `beastgate_lure_on`
         (on trial: off as shipped), the gate with two loaded cage traps in its way in is opened for it (lua/ai-lure-gate.lua)
  hold   neither. What is lacking is asked for (a zone of cage traps behind a gate, archers) and said; looked at again each cycle

  marks  go is kept down to `beastgate_stay` of the bar. Given up, or come home: not again for `beastgate_turn_ticks`, and each time
         they were beaten back the bar is a quarter higher (three times at most). Out `beastgate_out_ticks` and it lives (one that
         hovers, or keeps away from them): home, and `beastgate_rest_ticks` of rest,
         twice and four times that after the next such walks; out twice as long with it near the dwarves
  whose  one decision, not two: while it is held off by the shut gate, or home from it, no other rule sends squads at it (the military
         rules count a door-breaker or a flier within 30 tiles as "in reach", gate or no gate, and sent two squads of six the day
         the beaten were to rest). A squad already out when this rule first looks: the fight is gone on with
  bait   while the bait room has it (planner_bait_leave: three days at most) nobody is sent, however strong
  not    an army beside it (planner_lastout.army: judged whole, by the siege's rules), one in the caverns, "never attack" (it may
         still be trapped; the Monastery's own "never" gives way, planner_shut_in), or a fort out of food or drink: planner_lastout

State: memory.holdfast["beast_gate"] = {ids, mode, since, seen, at, why, waits, r, bar, up, out, men, home, off, rest, n, vain, lures,
asked, look, trip}."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _int

CONFIG = {
    "beastgate_on": True,
    "beastgate_look_ticks": 300,
    "beastgate_in_ticks": 600,
    "beastgate_stay": 0.75,
    "beastgate_turn_ticks": TICKS_PER_DAY,
    "beastgate_out_ticks": 6 * TICKS_PER_DAY,
    "beastgate_rest_ticks": 3 * TICKS_PER_DAY,
    "beastgate_lure_on": False,         # the gate opened to a beast too strong to fight: off until a game has shown it
    "beastgate_lure_traps": 2,          # ...with so many loaded cage traps in its way at least
    "beastgate_lure_ticks": 2 * TICKS_PER_DAY,
}
KEY = "beast_gate"
HOME_TICKS = 200                        # no squad on it any more for so long: they are home (one report without the order is no end)
GATE_LURE = "the cage traps in the way in"
BEATEN, BEATEN_MAX, LURES_MAX = 1.25, 3, 3


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def record(memory) -> dict:
    return _d(_d(getattr(memory, "holdfast", None) if memory is not None else None).get(KEY))


def targets(memory) -> list:
    """The enemies the squads go out at now ([]: none)."""
    r = record(memory)
    return [i for i in _l(r.get("ids")) if _int(i)] if r.get("mode") == "go" else []


def mine(memory, kill) -> bool:
    return bool(set(targets(memory)) & set(kill or ()))


def _names(rows: list) -> str:
    from planner_lastout import hard
    return ", ".join(sorted({str(t.get("name") or "a beast") for t in rows if hard(t)}))[:80]


# --- the judgement -------------------------------------------------------------------------

def party(s: dict, memory, cfg: dict, rows: list) -> tuple[list, float, float, str]:
    """(who would go, their odds together, the bar, why that bar)."""
    import planner_lastout as LO
    from planner_holdfast import retreating_ids
    from planner_lastout import fit
    from planner_matchup import fight_bar, go_bar, melee_bar, ranged_only, shoots
    from planner_muster import held_view
    from planner_recall_hold import together_view
    from planner_war_hold import _ratio
    bar, why = go_bar(rows, cfg, retreating_ids(memory, cfg))
    bad = next((melee_bar(t) for t in rows if melee_bar(t)), "")
    # (a flier near the dwarves comes down on them: whoever stands there meets it, as the military rules have it; far off only bolts do)
    fliers = [t["id"] for t in rows if t.get("flier")]
    comes = bool(fliers) and (_reach(s, cfg, fliers) or bool(LO.out_on(s, fliers)))
    clear = float(cfg.get("fight_ratio", 2.0))
    if bad and bar < clear:
        bar, why = clear, f"{bad}: a clear win ({clear:g}x)"
    qs = fit(s, cfg, [t["id"] for t in rows])
    view = [held_view(together_view(s, q)) for q in qs]
    if bad or fight_bar(rows, cfg)["ranged_only"] and not comes:
        qs, view = [q for q in qs if shoots(q)], ranged_only([v for v in view if shoots(v)])
    n = min(record(memory).get("n") or 0, BEATEN_MAX)
    if n:
        bar, why = round(bar * BEATEN ** n, 2), f"{why}; beaten back {n} time(s): the bar higher"
    return qs, _ratio(s, memory, rows, view), bar, why


def _springs(s: dict, t: dict) -> bool:
    """A cage trap takes it, as far as it was read."""
    if t.get("flier") or t.get("trap_avoid"):
        return False
    row = next((k for k in _l(_d(s.get("killzones")).get("threats")) if _d(k).get("id") == t.get("id")), {})
    return row.get("trapavoid") is False or row.get("trapavoid") is None and bool(t.get("facts"))


def trapped_gate(s: dict, cfg: dict) -> int | None:
    """The surface entrance with the most cage traps built, none full and none without its cage (the game counts the loaded ones
    again before it opens: lua/ai-lure-gate.lua)."""
    lanes, best = _d(s.get("siege_lane")), {}
    if _d(lanes.get("cages")).get("empty") != 0:
        return None
    for e in _l(_d(s.get("killzones")).get("entrances")):
        t = _d(_d(e).get("traps"))
        if _d(e).get("kind") == "surface" and _int(_d(e).get("id")) and not t.get("full"):
            best[e["id"]] = int(_d(t.get("kinds")).get("cage") or 0) if e.get("state") == "standing" else 0
    for e in _l(lanes.get("lanes")):
        if _int(_d(e).get("id")):
            best[e["id"]] = best.get(e["id"], 0) + int(_d(e.get("traps")).get("built") or 0)
    i = max(best, key=lambda k: (best[k], -k), default=None)
    return i if i is not None and best[i] >= conf(cfg, "beastgate_lure_traps") else None


def _bait_ready(s: dict) -> bool:
    from planner_bait import section
    b = section(s) or {}
    return b.get("state") == "ready" and int(_d(b.get("traps")).get("loaded") or 0) > 0 and b.get("bait") is not False


def _trap(s: dict, memory, cfg: dict, rows: list, rec: dict) -> tuple[str, list]:
    """(the trap that is to have it, "" for none; what is lacking for one)."""
    from planner_matchup import fire_breather
    if any(fire_breather(t) for t in rows) or not all(_springs(s, t) for t in rows):
        return "", []
    if _bait_ready(s):
        return "the bait room", []
    if trapped_gate(s, cfg) is None:
        return "", ["two loaded cage traps in the way in behind a gate"]
    if not conf(cfg, "beastgate_lure_on") or len(rows) != 1 or (rec.get("lures") or 0) >= LURES_MAX or (
            rec.get("refused") or 0) > 2 * LURES_MAX:            # (asked for so often and never opened: the game sees what the report doesn't)
        return "", []
    return GATE_LURE, []


def wants_traps(memory) -> str:
    """planner_killzone: a zone is wanted at the surface gates ("" if not)."""
    r = record(memory)
    return "a beast the squads can't beat stands outside" if r.get("mode") == "hold" and r.get("traps") else ""


# --- once a cycle ---------------------------------------------------------------------------

def _men(squads: list) -> int:
    return sum(int(q.get("members") or 0) for q in squads)


def _called_off(s: dict, memory, ids) -> bool:
    from planner_military_threats import called_off_ids
    return bool(called_off_ids(s, memory) & set(ids))


def _track(s: dict, memory, cfg: dict, rec: dict, ids: list, now: int) -> str:
    """The squads on it: out since when, home again, too long out. Why the going is over ("" while it isn't)."""
    import planner_lastout as LO
    from planner_matchup import losses_turned
    from planner_muster import mustering
    from planner_holdfast import kill_start
    out = LO.out_on(s, ids)
    if out:
        if "out" not in rec:                        # begun, as the military rules book theirs: once in reach it goes on by their own marks
            from planner_great_hold import note_great_hold
            from planner_military_threats import _note_fight
            great = [t for i, t in LO._threats(s).items() if i in ids and t.get("great_danger")]
            if great:
                _note_fight(s, memory, great, not any(_shot_only(t) for t in great))
                note_great_hold(s, memory, great, True)
        rec.setdefault("out", now)
        rec["men"] = max(rec.get("men") or 0, _men(out))
        rec["who"] = sorted(q["id"] for q in out)
        rec.pop("home", None)
        turned = losses_turned(out, kill_start(memory), cfg)
        if turned:
            rec["n"] = (rec.get("n") or 0) + 1
            return turned
    elif "out" in rec and not mustering(memory):
        if now - rec.setdefault("home", now) < HOME_TICKS:
            return ""
        left = _men([q for q in _l(_d(s.get("military")).get("squads")) if _d(q).get("id") in _l(rec.get("who"))])
        if left < (rec.get("men") or 0) or _called_off(s, memory, ids):
            rec["n"] = (rec.get("n") or 0) + 1
            return "they came home beaten back"
        return "they came home and it lives"
    # (0.119 cross) one near them that never fights: the gates stood open and everybody in the shelter for as long as it lived
    if now - rec.get("out", rec["at"]) >= conf(cfg, "beastgate_out_ticks") * (1 if not _reach(s, cfg, ids) or LO.safe_back(s, cfg, ids) else 2):
        rec["rest"] = now + conf(cfg, "beastgate_rest_ticks") * 2 ** min(rec.get("vain") or 0, 2)
        rec["vain"] = (rec.get("vain") or 0) + 1
        return "days after it, and no fight came of it"
    return ""


def note(s: dict, memory, cfg: dict) -> None:
    """After planner_lastout.note, before planning."""
    if memory is None or not isinstance(getattr(memory, "holdfast", None), dict):
        return
    import planner_lastout as LO
    now, err = abs_tick(s), set(_d(s.get("_errors")))
    if not conf(cfg, "beastgate_on"):
        memory.holdfast.pop(KEY, None)
        return
    if not _int(now) or {"others_on_map", "entrances", "military"} & err or not all(
            isinstance(s.get(k), dict) for k in ("others_on_map", "entrances", "military")):
        return                                      # not read: as it was
    from planner_core import player_rules
    from planner_gates_lockdown import ai_gates_shut
    rec, rows = dict(record(memory)), LO._foes(s, memory, cfg)
    if rec and not 0 <= now - rec.get("since", now) or rec.get("mode") == "go" and not _int(rec.get("at")):
        rec = {}                                    # an older save
    ids = [t["id"] for t in sorted(rows, key=lambda t: not LO.hard(t))][:50]
    open_ = _d(s.get("lure_gate")).get("open") is True
    # (called home: the gate they went out by is still open, and is to be shut on it)
    busy = bool(rec) and (open_ or bool(LO.out_on(s, _l(rec.get("ids")))) or "out" in rec
                          or 0 <= now - rec.get("off", now + 1) < TICKS_PER_DAY)
    if not rows or LO.targets(memory) or LO.army(s, cfg) or not (busy or ai_gates_shut(s, memory)):
        # (out of sight for a moment, or another rule's: what was tried at it is kept for a day)
        if _int(rec.get("seen")) and now - rec["seen"] < TICKS_PER_DAY:
            # (`trip`: who is out at it and since when; the days out counted anew each time it was lost from sight, they never came home)
            trip = {k: rec[k] for k in ("out", "men", "who") if k in rec} if rec.get("mode") == "go" and "out" in rec else rec.get("trip")
            memory.holdfast[KEY] = {k: rec[k] for k in ("ids", "since", "seen", "off", "rest", "n", "vain", "lures", "asked") if k in rec}
            if trip:
                memory.holdfast[KEY]["trip"] = trip
        else:
            memory.holdfast.pop(KEY, None)
        return
    rec.setdefault("since", now)
    rec["seen"] = now
    if _l(rec.get("ids")) and not set(_l(rec["ids"])) & set(ids):
        rec = {"since": now, "seen": now}           # another beast: judged anew
    came = bool(_l(rec.get("ids"))) and any(LO.hard(t) and t["id"] not in rec["ids"] for t in rows)     # one more beside it
    rec["ids"] = ids
    if now - rec["since"] < conf(cfg, "beastgate_look_ticks"):
        rec["look"] = True
        memory.holdfast[KEY] = rec
        return
    rec.pop("look", None)
    trip = _d(rec.pop("trip", None))
    never = player_rules(s).get("attack_policy") == "never"
    qs, r, bar, why = party(s, memory, cfg, rows)
    go = rec.get("mode") == "go"
    over = ""
    if go:
        over = "the Rules tab says never attack" if never else _track(s, memory, cfg, rec, ids, now)
        # (in the fight itself, with it in reach, the military rules judge; a door-breaker near the shut gate is "in reach" before
        # anybody has left, and with one more beast there the odds are those for going out)
        fight = _walks(s, ids) or bool(LO.out_on(s, ids)) and _reach(s, cfg, ids)
        if not over and not fight and r < bar * (1 if came else conf(cfg, "beastgate_stay")):
            over = f"too strong now ({r:.2f}x)"
    rested = now - rec.get("off", now - TICKS_PER_DAY * 99) >= conf(cfg, "beastgate_turn_ticks") and now >= rec.get("rest", 0)
    lacks: list = []
    baited = _baited(memory, ids, now)
    begun = "mode" not in rec and "off" not in rec and bool(LO.out_on(s, ids))       # the military rules sent them as it came
    if baited:
        mode, waits = "trap", "the bait room"
        if go:
            rec["off"] = now
        over = ""
    elif go and not over or begun and not never:
        mode, waits = "go", ""
    elif not go and not never and qs and r >= bar and rested and s.get("civ_alert_ready") is True and not open_:
        mode, waits = "go", ""
    else:
        trap, lacks = _trap(s, memory, cfg, rows, rec)
        mode = "trap" if trap else "hold"
        if go:
            rec["off"] = now
        waits = trap or _waits(s, cfg, rows, qs, r, bar, never, rested or not go, lacks)
    if mode != rec.get("mode"):
        for k in ("up", "out", "men", "who", "home"):
            rec.pop(k, None)
        rec.update(trip if begun and mode == "go" else {}, mode=mode, at=now)
    if mode == "go" and s.get("civ_alert") is True:
        rec.setdefault("up", now)
    if open_:
        rec["opened"] = True
    elif rec.pop("opened", None):
        rec["lures"] = (rec.get("lures") or 0) + 1      # it was open and nothing was caught
        rec.pop("refused", None)
    rec.update(r=round(r, 2), bar=bar, why=over or why, waits=waits, name=_names(rows), traps=bool(lacks), squads=len(qs))
    if mode == "hold" and any(_shot_only(t) for t in rows) and r < bar:
        memory.ranged_need = {"tick": now, "why": f"{rec['name']} outside, which only archers may answer"}
    memory.holdfast[KEY] = rec


def _shot_only(t: dict) -> bool:
    from planner_matchup import melee_bar
    return bool(t.get("flier") or melee_bar(t))


def _baited(memory, ids, now: int) -> bool:
    """The bait room has them all now: planner_bait_leave holds the soldiers back."""
    book = _d(_d(_d(getattr(memory, "ext", None)).get("bait")).get("leave"))
    return bool(ids) and all(_d(book.get(str(i))).get("on") is True and _int(_d(book[str(i)]).get("seen"))
                             and 0 <= now - book[str(i)]["seen"] < TICKS_PER_DAY for i in ids)


def held_ids(memory) -> set:
    """Those before the shut gate at whom nobody goes: the alarm need not stand for them (planner_alarm_walled). Not one the gate
    is to be opened for: that wants everybody in, and the alarm went down and up again by turns."""
    r = record(memory)
    return {i for i in _l(r.get("ids")) if _int(i)} if r.get("mode") in ("hold", "trap") and r.get("waits") != GATE_LURE else set()


def _walks(s: dict, ids) -> bool:
    """One of them can walk to the dwarves now: a gate stands open."""
    import planner_lastout as LO
    th = LO._threats(s)
    return any(_d(th.get(i)).get("can_reach_dwarves") is True for i in ids)


def _off_them(proposals: list, ids: set) -> list:
    """The proposals without another rule's kill order on these; one with others on its list keeps those."""
    out = []
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        kill = _l(a.get("kill"))
        if a.get("type") == "squad_orders" and set(kill) & ids:
            rest = [i for i in kill if i not in ids]
            if not rest:
                continue
            p.action = dict(a, kill=rest)
        out.append(p)
    return out


def _not_yet(s: dict, cfg: dict, proposals: list, ids: set) -> list:
    """(0.119) Before the decision, and till the civilians are in: no other rule sends squads at one that raised bridges alone keep
    out (their order opens the gate). A hatch or a door it breaks, a flier near, squads out at it already: as those rules have it."""
    import planner_lastout as LO
    from planner_alarm_walled import _bridged
    th = LO._threats(s)
    if not _bridged(s) or _walks(s, ids) or LO.out_on(s, ids) or any(_d(th.get(i)).get("flier") for i in ids):
        return proposals
    return _off_them(proposals, ids)


def _reach(s: dict, cfg: dict, ids) -> bool:
    """One of them is the military rules' own: it can reach the dwarves."""
    from planner_core import reachable_threats
    return bool(set(reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg)) & set(ids))


def _waits(s, cfg, rows, qs, r, bar, never, rested, lacks) -> str:
    out = []
    from planner_shut_in import presets_never
    if never and (r >= bar or not presets_never(s)):         # (the Monastery's own "never" gives way at the bar: strength is what lacks)
        out.append("the end of its day of rest" if presets_never(s) else "the Rules tab to allow an attack")
    elif r < bar:
        shot = any(_shot_only(t) for t in rows)
        out.append(("archers" if shot else "more or better armed squads") + f" ({r:.2f}x of the {bar:g}x needed)")
    elif s.get("civ_alert_ready") is not True:
        out.append("the alarm to be ready")
    else:
        out.append("the squads' rest")
    return " or ".join(out + lacks)


# --- what is done ---------------------------------------------------------------------------

def alarm_why(s: dict, memory, cfg: dict) -> str:
    """The alarm goes up before anybody goes out, or a gate is opened as a lure."""
    r = record(memory)
    if s.get("civ_alert") is not False or r.get("mode") != "go" and not _lure_at(s, memory, cfg):
        return ""
    return f"{r.get('name')} before the gate is " + ("gone out at" if r["mode"] == "go" else "to be lured over the traps") + \
        ": the civilians into the shelter first"


def _lure_at(s: dict, memory, cfg: dict) -> int | None:
    r = record(memory)
    if r.get("mode") != "trap" or not conf(cfg, "beastgate_lure_on") or _bait_ready(s):
        return None
    return trapped_gate(s, cfg)


def _all_in(s: dict, cfg: dict, rec: dict, now: int) -> bool:
    return _d(s.get("entrances")).get("citizens_outside") == 0 or now - rec.get("up", now) >= conf(cfg, "beastgate_in_ticks")


def rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    """The kill orders, in place of what other rules want of these squads (they are "no threat" while the gate holds them)."""
    import planner_lastout as LO
    from planner_core import Proposal
    rec, ids = record(memory), targets(memory)
    if not rec.get("mode") or LO.targets(memory):
        return _not_yet(s, cfg, proposals, set(_l(rec.get("ids")))) if rec.get("look") and not LO.targets(memory) else proposals
    name, odds = rec.get("name"), f"{rec.get('r'):.1f}x, {rec.get('bar'):g}x needed"
    if rec["mode"] != "go":
        out = [q["id"] for q in LO.out_on(s, _l(rec.get("ids")))]
        proposals = _off_them(proposals, set(_l(rec.get("ids"))))
        notes.append(f"{name} stands before the gate ({odds}): " + (
            f"it is left to {rec.get('waits')}, the squads behind" if rec["mode"] == "trap" else
            f"nobody goes out; looked at again each day; waits for {rec.get('waits')}"))
        if not out and _int(rec.get("off")) and _d(s.get("entrances")).get("armed") is False and not any(
                _d(p.action).get("type") in ("arm_gates", "open_gates") for p in proposals):
            proposals = proposals + [Proposal("gates", {"type": "arm_gates"}, f"the squads are home and {name} lives: the gates are "
                                              "watched again, and shut on it", 0)]
        if out and _int(rec.get("off")):
            from planner_army import fall_back
            proposals, busy = LO._others_off(proposals, set(out), set(rec["ids"]))
            proposals = proposals + fall_back(s, cfg, [i for i in out if i not in busy], f"{name}: {rec.get('why')}", proposals)
        return proposals
    if _walks(s, ids):
        return proposals                    # the military rules have it: they send them by the same bar, and judge the fight
    now = abs_tick(s)
    if s.get("civ_alert") is not True or not _all_in(s, cfg, rec, now):
        notes.append(f"{name} stands before the shut gate and the squads can beat it ({odds}): they go out as soon as the "
                     "civilians are in the shelter")
        return _not_yet(s, cfg, [p for p in proposals if not (_d(p.action).get("type") == "civ_alert" and p.action.get("on") is False)],
                        set(ids))
    th = LO._threats(s)
    out = {q["id"] for q in LO.out_on(s, ids)}
    go = [q for q in LO._squads(s) if q["id"] in out] + [q for q in party(s, memory, cfg, [th[i] for i in ids if i in th])[0]
                                                         if q["id"] not in out]
    proposals, busy = LO._others_off(proposals, {q["id"] for q in go}, set(ids))
    from planner_matchup import shoots
    if any(th[i].get("flier") for i in ids if i in th):
        go.sort(key=lambda q: not shoots(q))
    book = _d(getattr(memory, "kill_sent", None))
    for q in go:
        if q["id"] in busy or q["id"] in out and not set(ids) - LO._kill(q) - set(_l(book.get(str(q["id"])))):
            continue
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": list(ids)},
                                  f"{name} stands before the shut gate and the squads can beat it ({odds}): "
                                  f"{q.get('name') or 'the squad'} goes out with the others, no hiding from it", 0))
    notes.append(f"{name}: {len(go)} squad(s) go out at it together ({odds}); the civilians stay in the shelter")
    return proposals


def lure(s: dict, ctx, proposals: list, notes: list) -> None:
    """The trapped gate opened for it, or shut again once that is not wanted any more."""
    from planner_core import Proposal
    memory, cfg = ctx.memory, ctx.cfg
    at, rec, sec = _lure_at(s, memory, cfg), record(memory), _d(s.get("lure_gate"))
    if at is None:
        if sec.get("open") is True:
            proposals.append(Proposal("beast_lure", {"type": "lure_gate", "on": False},
                                      "the gate opened for a beast is shut again: " + str(rec.get("waits") or "it is gone"), 0))
        return
    asked = rec.get("asked")
    if (sec.get("open") is True or s.get("civ_alert") is not True or _d(s.get("entrances")).get("citizens_outside") != 0
            or _int(asked) and 0 <= ctx.now - asked < TICKS_PER_DAY // 2):
        return
    memory.holdfast[KEY] = dict(rec, asked=ctx.now, refused=(rec.get("refused") or 0) + 1)
    proposals.append(Proposal("beast_lure", {"type": "lure_gate", "on": True, "id": at, "beast": rec["ids"][0],
                                             "traps": conf(cfg, "beastgate_lure_traps"), "ticks": conf(cfg, "beastgate_lure_ticks")},
                              f"{rec.get('name')} is too strong to go out at ({rec.get('r'):.1f}x) and springs traps: the gate with the "
                              "loaded cage traps in its way in is opened for it, everybody in the shelter, the squads behind", 0))


WORDS = {"go": "the squads go out at it", "trap": "it is left to a trap", "hold": "nobody goes out now"}


def journal(s: dict, memory) -> list[dict]:
    """A line when the decision or what it waits for changes, once a day at most for the latter."""
    r, now = record(memory), abs_tick(s)
    ext = memory.ext.setdefault("beastgate", {})
    if not r.get("mode"):
        from planner_lastout import _threats
        if r and ("others_on_map" in _d(s.get("_errors")) or set(_l(r.get("ids"))) & set(_threats(s))):
            return []                               # (out of the rule's sight, not off the map: told when a day has passed)
        old = ext.pop("told", None)
        return [{"kind": "beast_gate", "decision": "over", "beast": old[2], "text": f"{old[2]}: dead, caught, gone, or another "
                 "rule's now"}] if isinstance(old, list) and len(old) == 4 else []
    lack = "" if r["mode"] == "go" else ("rest" if "rest" in str(r.get("waits")) else str(r.get("waits")).split(" (")[0])
    old = ext.get("told")
    if isinstance(old, list) and len(old) == 4 and old[0] == r["mode"] and old[2] == r.get("name") and (
            old[1] == lack or _int(now) and _int(old[3]) and 0 <= now - old[3] < TICKS_PER_DAY):
        return []
    ext["told"] = [r["mode"], lack, r.get("name"), now]
    text = f"{r.get('name')} before the shut gate: {WORDS[r['mode']]} ({r.get('squads')} squad(s), {r.get('r'):.2f}x, {r.get('bar'):g}x " \
           f"needed: {r.get('why')})" + (f"; waits for {r['waits']}" if r["mode"] == "hold" else f": {r['waits']}" if r["mode"] == "trap" else "")
    return [{"kind": "beast_gate", "decision": r["mode"], "beast": r.get("name"), "odds": r.get("r"), "bar": r.get("bar"),
             "waits": r.get("waits") or None, "text": text}]
