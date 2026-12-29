"""(0.119 chooser) What happened to a fort leaves something standing: one work a season, each with its reason
(docs/defence-design.md, sections 1, 2 and 7.4).

Until now a fort's defence was the same for every fort of one setting, whatever it had lived through. Three pure files decide:
war_ways (the way of war, by the sliders, and what it leans to), war_events (what of the sieges, thieves and quiet years asks for an
answer) and war_answers (which work answers it, drawn only among close calls). Here is what ties them to the fort:

  told    planner_siege_watch hands over each siege's record as it ends
  note    each cycle: a thief or a flier inside, five quiet years; an older save loaded
  rule    in quiet times: the work under way goes on; else the next one, once a season
  record  the game's answer: begun, or refused (that part at that gate rests)
  journal a line for each beginning, and one for the way of war

It uses only what the fort can build already: archers' room, bolt thrower, cage traps, barracks, stores, hospital, memorial, garden.
Walls round fields and yards, towers and roofs are the design's later steps: they get their row in war_answers when they can be built.

Kept in memory.ext["warway"]: {"book": war_ways' book, "rows": war_events' list, "given": {part: times}, "last": tick of the last
beginning, "work": the gate work under way {part, spot, k, t, at, since}, "asked": what was asked last, "no": {"part spot": tick},
"set": the sliders the book was read from, "born": the first year seen, "say": lines for the journal}."""
from __future__ import annotations

import lots
import war_answers
import war_events
import war_ways
from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _refused_wait, abs_tick, stone_short, young_fort
from util import is_int

CONFIG = {
    "warway_on": True,
    "warway_min_citizens": 30,
    "warway_refused_days": 56,           # a part the game had no place for rests this long
    "warway_stuck_days": 120,            # a gate work not done by then no longer holds the next one up
    "warway_rooms_most": 3,              # archers' rooms and bolt throwers in one fort, each
    "warway_throwers_most": 2,
    "warway_bolts_second": 1000,         # bolts in the fort before a second thrower (the design, section 4)
    "warway_stone": 60,                  # boulders the masons may use, before a level begins
    "warway_lure_on": False,             # the ambush lane: only once the scene open_lane has shown that an army walks in
    "warway_work_cooldown_ticks": 300,
    "warway_cages_cooldown_ticks": TICKS_PER_DAY,
    "warway_level_cooldown_ticks": TICKS_PER_DAY,
}
GATE_WORK = {"archers": "room", "thrower": "bolts"}
LEVEL = {"barracks": "barracks", "storage": "storage", "hospital": "hospital", "memorial": "memorial", "garden": "garden"}
SLIDERS = sorted({k for row in war_ways.WEIGHTS.values() for k in row})


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _spot(e: dict) -> str:
    return f"{e.get('x')},{e.get('y')},{e.get('z')}"


def _year(s: dict):
    y = _d(s.get("date")).get("year")
    return y if is_int(y) else None


# --- what happened ----------------------------------------------------------------------------------

def told(entries: list, memory) -> None:
    """The journal's lines of the siege watch: a siege's record is an event or more."""
    m = _d(getattr(memory, "ext", None)).get("warway")
    if not isinstance(m, dict):
        return
    for e in _l(entries):
        if isinstance(e, dict) and e.get("what") == "siege_summary" and is_int(e.get("until")):
            m["rows"] = war_events.from_siege(m.get("rows"), e, e["until"])


def note(s: dict, memory, cfg: dict) -> list:
    now, m = abs_tick(s), memory.ext.setdefault("warway", {})
    if not is_int(now):
        return []
    for r in _l(m.get("rows")):                                         # an older save was loaded: works not begun yet do not count
        part = _d(r).get("part")
        if is_int(_d(r).get("done")) and r["done"] > now and isinstance(part, str) and _n(_d(m.get("given")).get(part)) > 0:
            m["given"] = {**m["given"], part: _n(m["given"][part]) - 1}
    rows, err = war_events.drop_future(m.get("rows"), now), _d(s.get("_errors"))
    m["no"] = {k: t for k, t in _d(m.get("no")).items() if is_int(t) and t <= now}
    if is_int(m.get("last")) and m["last"] > now:
        m.pop("last"), m.pop("work", None), m.pop("asked", None)
    if "others_on_map" not in err and "entrances" not in err:
        from planner_core_threats import thief_rows
        inside = [i for i in _l(_d(s.get("entrances")).get("intruders_inside")) if is_int(i)]
        seen = {t["id"]: t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict) and is_int(t.get("id"))}
        for t in thief_rows(s):
            seen[t["id"]] = {**_d(seen.get(t["id"])), "id": t["id"], "name": t.get("name"), "thief": t.get("kind") or True}
            if t.get("inside") is True:
                inside.append(t["id"])
        rows = war_events.from_rows(rows, list(seen.values()), inside, now)
    year = _year(s)
    if year is not None:
        if not is_int(m.get("born")) or m["born"] > year:
            m["born"] = year
        rows = war_events.from_peace(rows, _d(memory.culture).get("last_siege_year"), m["born"], year, now)
    m["rows"] = rows
    return []


def _draw(memory, area: str):
    """Lots among close calls, from the fort's own seed and history; None: the best always (a test's twin, culture_lots_on off)."""
    h = memory.culture
    if not isinstance(h, dict) or not lots.enabled(h):
        return None

    def draw(options, event=None):
        e = _d(event)
        return lots.draw(options, h["seed"], h, f"{area}:{e.get('k')}:{e.get('t')}" if e else area, war_answers.NEAR)
    return draw


def _way(s: dict, ctx, m: dict) -> dict:
    """The fort's way of war: kept, or changed for something that called for it."""
    now_set = [_n(_d(ctx.traits).get(k)) for k in SLIDERS]
    book, cause = m.get("book"), ""
    if m.get("set") not in (None, now_set):
        cause = "the sliders were moved"
    elif (new := [r for r in war_events.open_rows(m.get("rows"), ctx.now) if r["k"] != "quiet"]):
        cause = new[0]["why"]
    sliders = dict(zip(SLIDERS, now_set))
    got = war_ways.keep(book, sliders, _year(s), cause, ctx.cfg["warway_lure_on"] is True, _draw(ctx.memory, "way of war"))
    if _d(book).get("first") != got.get("first"):
        _say(m, "way", war_ways.words(got) + (f" ({got['why']})" if got.get("why") else ""))
    # (sliders moved within the year: `set` stays old, so that the cause is still there when the year is over)
    if cause != "the sliders were moved" or got.get("since") == _year(s) and got.get("first") != _d(book).get("first") \
            or max(war_ways.scores(sliders, ctx.cfg["warway_lure_on"] is True).items(), key=lambda kv: kv[1])[0] == got.get("first"):
        m["set"] = now_set
    m["book"] = got
    return got


def _say(m: dict, what: str, text: str, **more) -> None:
    m["say"] = (_l(m.get("say")) + [{"kind": "warway", "what": what, "text": text, **more}])[-6:]


# --- what can be begun ------------------------------------------------------------------------------

def _gates(s: dict) -> list:
    from planner_defence import _gated
    return [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and is_int(e.get("x")) and is_int(e.get("id"))
            and _gated(e) and not e.get("deep_road")]


def _gate_at(s: dict, memory, spot: str) -> dict | None:
    """The gate of an event; the main one where the event names none."""
    from planner_defence import _at_of, _near
    from planner_gates_lockdown import main_gate
    gates = _gates(s)
    if spot:
        at = _at_of({"spot": spot})
        return next((e for e in gates if _near(e, at)), None)
    main = _d(main_gate(s, memory))
    return next((e for e in gates if e["id"] == main.get("id")), None)


def _gate_work(s: dict, ctx, part: str, e: dict) -> bool:
    import planner_defence as pd
    from planner_siege import engines_wanted, siege_lean, siege_of
    cfg, st, kind = ctx.cfg, _d(s.get("settings")), GATE_WORK[part]
    if not cfg.get("defence_archers_on") or not pd._live(s, "archers") or not siege_of(s):
        return False
    all_ = [w for w in pd._works(s) if w.get("kind") == kind]
    if pd.work_at(s, kind, e) or pd._refused(s, f"{kind}:{_spot(e)}") or any(w.get("state") != "ready" and not w.get("given_up") for w in all_):
        return False                                    # (it has one, or one is being built: planner_defence's own first)
    stand = sum(w.get("state") == "ready" for w in all_)
    if part == "archers":
        return st.get("archer_posts") is not False and stand < cfg["warway_rooms_most"]
    if st.get("siege_engines") is False or engines_wanted(siege_lean(s), cfg) <= 0 or stand >= cfg["warway_throwers_most"]:
        return False
    row = next((r for r in _l(siege_of(s).get("entrances")) if isinstance(r, dict) and r.get("id") == e["id"]), {})
    bolts = _n(_d(s.get("gear")).get("bolts"))
    return bool(row.get("posts")) and (stand == 0 or bolts >= cfg["warway_bolts_second"])


def _cages(s: dict, ctx, e: dict) -> bool:
    """As planner_defence._cages asks: only what lies in store, the lane's own traps first, no creed against them."""
    from culture import profile_from
    from planner_siege_lane import lane_unfinished
    c, each = _d(_d(s.get("siege_lane")).get("cages")), int(ctx.cfg["defence_cages_a_gate"])
    empty, free, mech = c.get("empty"), c.get("free"), _d(s.get("entrances")).get("free_mechanisms")
    asked = _d(_d(_d(ctx.memory.ext).get("defence")).get("cages")).get(_spot(e))
    if is_int(asked) and 0 <= ctx.now - asked < int(ctx.cfg["defence_cages_retry_days"]) * TICKS_PER_DAY:
        return False                                    # (planner_defence asked for cages here: one book for both)
    if not ctx.cfg.get("defence_sneaks_on") or not all(is_int(v) for v in (empty, free, mech)) or free - empty < each or mech < each + 2:
        return False
    return profile_from(ctx.traits, ctx.memory.culture)["traps"] not in ("none", "cage") and not lane_unfinished(s, ctx.cfg, e)


def _level(s: dict, ctx, part: str) -> dict | None:
    """The start_project action of a level, or None: not now."""
    from planner_ownworks import _open, held, pieces_waiting
    from planner_season_place import free_places, rests
    cfg, memory, kind, cit = ctx.cfg, ctx.memory, LEVEL[part], ctx.citizens
    if {"projects", "buildings", "dwarves", "homes"} & set(_d(s.get("_errors"))) or not free_places(s) or rests(s, cfg, memory):
        return None
    if held(s, cfg, memory, kind) or any(p.get("kind") == kind for p in _open(s)) or stone_short(s, cfg["warway_stone"]):
        return None
    if _n(_d(s.get("homes")).get("rooms_wanted")) or pieces_waiting(s) >= cfg["ownworks_pieces"]:
        return None                                     # (beds first; and no hall more while pieces are owed)
    a = {"type": "start_project", "kind": kind}
    if part == "barracks":
        if _n(_d(s.get("military")).get("soldiers")) < 8:
            return None
        a["beds"] = 10
    elif part == "hospital":
        a["beds"] = max(4, min(8, cit // 15))
    elif part == "garden":
        from planner_building_rooms import garden_name
        a["name"] = garden_name(s, memory)
    elif part == "memorial":
        from planner_building_stores import memorial_due
        from planner_core import player_rules
        if not memorial_due(s, memory, player_rules(s)):
            return None                                 # (your pace of memorials holds here too)
        a["name"] = "Fallen"
    return a


def _can(s: dict, ctx, m: dict, proposals: list):
    """can(part, spot) for war_answers: might the fort begin this now?"""
    from planner_season_place import free_places
    rest = ctx.cfg["warway_refused_days"] * TICKS_PER_DAY
    types = [(_d(p.action).get("type"), _d(p.action).get("kind")) for p in proposals]
    full = sum(t == "start_project" for t, _ in types) >= free_places(s)       # (another rule's level takes the last place first)

    def can(part: str, spot: str) -> bool:
        at = _d(m.get("no")).get(f"{part} {spot}")
        if is_int(at) and 0 <= ctx.now - at < rest:
            return False
        if part in LEVEL:
            a = None if full else _level(s, ctx, part)
            return a is not None and _refused_wait(ctx.memory, Proposal("warway_level", a, "", 6), ctx.now, s.get("bridge_version"), s) is None
        if ("defence_work", GATE_WORK.get(part)) in types or part == "cages" and any(t == "place_traps" for t, _ in types):
            return False                                # (the defence's own rule is at one this cycle)
        e = _gate_at(s, ctx.memory, spot)
        return e is not None and (_cages(s, ctx, e) if part == "cages" else _gate_work(s, ctx, part, e))
    return can


# --- the rule ---------------------------------------------------------------------------------------

def _go_on(s: dict, ctx, m: dict, proposals: list) -> bool:
    """The next step of the gate work under way. True: it still holds the next one up."""
    import planner_defence as pd
    w = m.get("work")
    if not isinstance(w, dict) or w.get("part") not in GATE_WORK or not is_int(w.get("since")):
        m.pop("work", None)
        return False
    kind, at = GATE_WORK[w["part"]], pd._at_of({"spot": w.get("at") or ""})
    row = next((x for x in pd._works(s) if x.get("kind") == kind and pd._near(pd._at_of(x), at)), None)
    if pd._refused(s, f"{kind}:{w['at']}") and not row or row and (row.get("state") == "ready" or row.get("given_up")) \
            or not 0 <= ctx.now - w["since"] < ctx.cfg["warway_stuck_days"] * TICKS_PER_DAY:
        m.pop("work", None)
        return False
    if any(_d(p.action).get("type") == "defence_work" and p.action.get("kind") == kind and pd._near(pd._at_of(p.action), at) for p in proposals):
        return True                                     # (planner_defence asks for it itself this cycle)
    if row and row.get("wants") == "engine" and row.get("wait"):
        pd._thrower_part(s, proposals, ctx.cfg)
    pd._step(s, ctx, m.setdefault("steps", {}), proposals, "warway_work", row, {"kind": kind, "spot": _d(row).get("spot") or w["at"]},
             w.get("why") or "a work of the fort's own", 6)
    return True


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_siege_lane import lane_quiet
    if ctx.memory is None or not is_int(ctx.now):
        return
    m = ctx.memory.ext.setdefault("warway", {})
    ways = _way(s, ctx, m)
    if young_fort(s, ctx.cfg) or ctx.citizens < ctx.cfg["warway_min_citizens"] or not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    if _d(ctx.rules).get("fortify_entrances") is False or _go_on(s, ctx, m, proposals) or not war_answers.due(m.get("last"), ctx.now):
        return
    got = war_answers.choose(war_events.open_rows(m.get("rows"), ctx.now), ways, _can(s, ctx, m, proposals), _draw(ctx.memory, "war work"), _d(m.get("given")))
    if not got:
        return
    part, why, e = got["part"], got["why"], None
    if part in LEVEL:
        a = _level(s, ctx, part)
    else:
        e = _gate_at(s, ctx.memory, got["spot"])
        a = {"type": "place_traps", "entrance_id": e["id"], "kind": "cage", "count": int(ctx.cfg["defence_cages_a_gate"])} \
            if part == "cages" else {"type": "defence_work", "kind": GATE_WORK[part], "spot": _spot(e)}
        why += f" at x{e['x']} y{e['y']}"
    if a["type"] == "start_project":
        from culture import layout_style, new_history, profile_from
        from planner_building import apply_customs
        import masterplan
        profile = profile_from(ctx.traits, ctx.memory.culture or new_history())
        a["style"] = {**layout_style(profile, a["kind"]), **masterplan.variety(ctx.memory, a["kind"])}
        apply_customs(a, ctx.memory, ctx.traits, profile, ctx.citizens)
    m["asked"] = {"part": part, "spot": got["spot"], "at": _spot(e) if e else "", "why": why, "tick": ctx.now,
                  "act": [a["type"], a.get("kind"), a.get("spot") or a.get("entrance_id")], "row": {k: got["event"].get(k) for k in ("k", "t", "spot")}}
    if part in LEVEL:
        proposals.append(Proposal("warway_level", a, why, 6))
    elif part == "cages":
        proposals.append(Proposal("warway_cages", a, why, 6))
    else:
        proposals.append(Proposal("warway_work", a, why, 6))


def record(action, reply, memory, now) -> None:
    a, r, m = _d(action), _d(reply), _d(_d(memory.ext).get("warway"))
    q = m.get("asked")
    if not str(r.get("_rule") or "").startswith("warway_"):
        return                                          # (another rule's: a barracks asked for by two is one of theirs)
    if not isinstance(q, dict) or a.get("dry_run") or [a.get("type"), a.get("kind"), a.get("spot") or a.get("entrance_id")] != q.get("act"):
        return
    if r.get("ok") is not True:
        if r.get("ok") is False and r.get("rejected"):
            no = {k: t for k, t in _d(m.get("no")).items() if is_int(t) and 0 <= now - t < 336 * TICKS_PER_DAY}
            m["no"] = {**no, f"{q['part']} {q['spot']}": now}
            m.pop("asked")
        return
    if r.get("searching"):
        return                                          # (its place is still looked for: asked again next cycle)
    m.pop("asked")
    m["rows"] = war_events.answered(m.get("rows"), q["row"], q["part"], now)
    m["given"] = {**_d(m.get("given")), q["part"]: _n(_d(m.get("given")).get(q["part"])) + 1}
    m["last"] = now
    if q["part"] == "cages":
        memory.ext.setdefault("defence", {}).setdefault("cages", {})[q["at"]] = now       # (the defence's own rule asks here no second time)
    if q["part"] in GATE_WORK:
        m["work"] = {"part": q["part"], "at": q["at"], "since": now, "why": q["why"]}
    _say(m, "begun", q["why"], part=q["part"], event=q["row"]["k"], spot=q["at"] or None)


def journal(s: dict, memory) -> list:
    return _d(_d(memory.ext).get("warway")).pop("say", None) or []
