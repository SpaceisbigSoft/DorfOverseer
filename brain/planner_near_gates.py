"""(0.105.47, I7d 2a) Surface work kept near the gates while a great danger
the squads can't beat is about.

Why (C, y258-259): a savanna titan and a hill titan walked in at the map's
edge. The alarm was up 50 ticks after each arrival, and still the
fisherdwarves 60 to 200 tiles out died within 500-1000 ticks: the alarm can't
bring a dwarf home from that far. B lost a fishery worker 800 ticks after its
titan came, A an outpost liaison on the surface.

What it reads: the report's `others_on_map.threats` (great_danger, kinds,
layer, the threat facts), `military.squads` (power), the bridge's
`near_gates` section (lua/ai-near-gates.lua: on, members, radius, gates, the
citizens outside farther than the radius from every surface way in), and
`field_watch` (merchants on the map).

What it does (rule `near_gates`, action `near_gates`):
  * a danger: a great danger (or a titan, megabeast or semi-megabeast) on the
    map that isn't down in the caverns, the magma sea or the underworld (it
    can walk to the surface), that the squads can't beat: planner_matchup's
    judge of the able squads against all of them under `fight_ratio`, a
    fight with it called off, or no squad at all;
  * while one is on the map, and `near_gates_hold_days` after the last one
    left: every civilian goes into the "AI near gates" burrow (the fort's
    inside and `near_gates_radius` tiles round each surface way in): fishing,
    gathering, felling, herding and hunting go on near the gates and nowhere
    farther, so the alarm finds them a short walk from home;
  * then off, the members let out; (0.106.3) the real seconds held beside the
    days (near_gates_hold_s) are not served out once the alarm itself would
    stand down: quiet for its cycles and days, the alarm down, and the game's
    own watch follows no live beast outside (_all_quiet);
  * the members are refreshed once a day while a far-out civilian who isn't
    a member is seen (a migrant, one let out of the hospital), but not for one
    the burrow doesn't take (`skip`: a soldier, off duty too, a patient...);
  * a note names the citizens still out far, and any merchants on the map
    (arrivals walk in from the edge, the AI can't stop them; the caravan
    guard rule sends a squad where the matchup allows).
Not while the weather keep-in holds the civilians inside (stricter: the
burrow is let go, and taken again after).

The standing leash (brain/features/f_arrivals.py): without a danger the same
burrow, `arrivals_leash_radius` wide, stays on in a big or rich fort and for a
season after a danger (action `arrivals_leash`); a danger draws it in to
`near_gates_radius`. While the full moon's curfew (the game's own,
lua/ai-feat-arrivals.lua) holds the burrow nothing here loosens it.

(0.109.1) Birds stay for months, and the danger's drawing (open, dug, walkable tiles)
stops every dig. So for birds, and for a stalker past `near_gates_short_days`, the burrow
is drawn as the leash's is (action `arrivals_leash` with `birds`: all that is under the
ground, building sites, fields, wells and wounded farther out, the wood cutters free
while logs are few) and rests for harm as it does (leash_stop). The leash stays off: its
switch is not asked. If that drawing fails, or the game's side lacks it, the old one
stands `near_gates_plain_days` and is let go for `near_gates_plain_off_days`. A great
danger draws the old one again at once.

With `near_gates` False in the
config nothing is proposed. Without the `near_gates` section (an older
bridge) nothing is proposed or noted.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick, can_fight, player_rules

__all__ = ["DEEP_LAYERS", "GREAT_KINDS", "surface_dangers", "unbeatable", "_near_gates_rule", "stalker_kind", "stalker_why"]

DEEP_LAYERS = ("Cavern", "MagmaSea", "Underworld")
GREAT_KINDS = {"Titan", "Megabeast", "SemiMegabeast"}
FAR_NAMES = 4

# (fix148 S3) kept this many real seconds after the last danger too, and the burrow
# flips at most once in it (the Switch); into PLANNER_CONFIG at import
NEAR_GATES_SWITCH_CONFIG = {
    "near_gates_hold_s": 900,
    # (0.106.3) ...unless the fort is quiet by the alarm's own measure (_all_quiet): then
    # this many real seconds after it was taken up are enough (False: always the 900)
    "near_gates_quiet_on": True,
    "near_gates_quiet_s": 30,
    "near_gates_standing_on": True,       # (0.109.1) birds, or a stalker past the short days: the leash's drawing
    "near_gates_short_days": 5,
    "near_gates_plain_days": 14,          # that drawing not to be had: the old one so long...
    "near_gates_plain_off_days": 7,       # ...then none so long
}
PLANNER_CONFIG.update({k: v for k, v in NEAR_GATES_SWITCH_CONFIG.items() if k not in PLANNER_CONFIG})


def stalker_kind(t: dict) -> str:
    """(r36) What a stalker row is, in a word or two, from its own fields."""
    kinds = t.get("kinds") if isinstance(t.get("kinds"), list) else []
    if t.get("transformed") is True or t.get("were_curse") is True:
        return "a were"
    if "NightCreature" in kinds:
        return "a night creature"
    if t.get("ambush") is True:
        return "a hidden ambusher"
    if t.get("hidden") is True:
        return "hidden"
    if t.get("arrival") is True:
        return "a hostile arrival"
    return "a stalker"


def stalker_why(s: dict, prowl: list) -> str:
    """(r36) The near-gates reason for stalkers: inside the fort or outside it
    (B 26 Nov 18:22: an ambusher in the tavern was said to stalk "outside")."""
    from planner_holdfast import _inside_ids
    ins = _inside_ids(s)
    inside = [t for t in prowl if t.get("id") in ins or t.get("inside") is True]
    outside = [t for t in prowl if t not in inside]

    def what(rows):
        ks = []
        for t in rows:
            k = stalker_kind(t)
            if k not in ks:
                ks.append(k)
        return ", ".join(ks)
    parts = []
    if inside:
        parts.append(f"{'it is' if len(inside) == 1 else f'{len(inside)} are'} inside the fort ({what(inside)})")
    if outside:
        parts.append(f"{'it stalks' if len(outside) == 1 else f'{len(outside)} stalk'} the dwarves outside ({what(outside)})")
    return "; ".join(parts)


def _section(s: dict) -> dict | None:
    if "near_gates" in _d(s.get("_errors")):
        return None
    n = s.get("near_gates")
    if not isinstance(n, dict) or not n or n.get("error"):
        return None
    return n


def surface_dangers(s: dict) -> list:
    """The great dangers on the map that can come to the surface."""
    out = []
    for t in _l(_d(s.get("others_on_map")).get("threats")):
        if not isinstance(t, dict):
            continue
        kinds = {str(k) for k in _l(t.get("kinds"))}
        if not (t.get("great_danger") is True or kinds & GREAT_KINDS):
            continue
        layer = str(t.get("layer") or "")
        if any(layer.startswith(d) for d in DEEP_LAYERS):
            continue
        out.append(t)
    return out


def unbeatable(s: dict, memory, cfg: dict, dangers: list) -> tuple[bool, str]:
    """(yes, why): can the squads NOT beat these dangers? planner_matchup's
    judge of the able squads at fight_ratio; a called-off fight; no squad."""
    if not dangers:
        return False, ""
    from planner_matchup import judge
    from planner_military import called_off_ids
    from planner_beast_factor import learned_factor
    if called_off_ids(s, memory) & {t.get("id") for t in dangers}:
        return True, "a fight with it was called off"
    if player_rules(s).get("attack_policy") == "never":
        return True, "the Rules tab says never attack"
    able = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and can_fight(q, cfg, given=True)]
    if not able:
        return True, "no squad able to fight"
    ff = _d(getattr(memory, "fight_factor", None)) if memory is not None else {}
    j = judge(dangers, able, lambda t: learned_factor(ff, t))   # (0.105.140 G6)
    bar = float(cfg.get("fight_ratio", 2.0))
    # (r138, the player 29 Nov) a beast inside the fort, among the dwarves: about even
    from planner_inside_beast import beast_inside
    if all(beast_inside(s, t) for t in dangers):
        bar = min(bar, float(cfg.get("fight_even_ratio", 1.0)))
    if j["ratio"] >= bar:
        return False, f"the squads {j['army']:.0f} against {j['need']:.0f}"
    return True, f"the squads {j['army']:.0f} against {j['need']:.0f}, {bar:g}x needed"


def _book(memory) -> dict:
    if memory is None:
        return {}
    b = getattr(memory, "near_gates_seen", None)
    if not isinstance(b, dict):
        b = {}
        try:
            memory.near_gates_seen = b
        except AttributeError:
            pass
    return b


def _all_quiet(s: dict, memory, cfg: dict) -> bool:
    """(0.106.3) Is the danger over by the alarm's own measure (all_clear), the alarm down
    and no live beast outside followed by the game's watch (a hidden one stands in no
    threats row)? Anything unread: no. A Cyclops off the map on its first day (23 Dec, the
    bench) kept the civilians near the gates for 900 real seconds, 60 game days there."""
    from planner_core import all_clear
    err = _d(s.get("_errors"))
    if (not cfg.get("near_gates_quiet_on", True) or memory is None or "others_on_map" in err or "arrivals" in err
            or not isinstance(_d(s.get("others_on_map")).get("threats"), list)
            or "civ_alert" in err or s.get("civ_alert") is not False):
        return False
    if any(isinstance(r, dict) and not r.get("over") and r.get("place") in ("outside", "under")
           for r in _l(_d(s.get("arrivals")).get("seen"))):
        return False
    return all_clear(s, memory, cfg)[0]


def _ago(book: dict, now) -> str:
    """The danger of the held burrow, never as if it were there still."""
    who, last = book.get("who") or "a great danger", book.get("last")
    days = (now - last) // TICKS_PER_DAY if isinstance(last, int) and isinstance(now, int) else None
    return f"({who} was last seen " + (f"{days} day(s) ago)" if days is not None else "some time ago)")


def _names(rows: list) -> str:
    def where(r):
        bits = ([f"{r['d']} tiles out"] if isinstance(r.get("d"), int) else []) + \
            ([f"not in the burrow: {r['skip']}"] if r.get("skip") else [])
        return f" ({', '.join(bits)})" if bits else ""
    names = [str(r.get("name") or r.get("id")) + where(r)
             for r in rows[:FAR_NAMES]]
    more = len(rows) - FAR_NAMES
    return ", ".join(names) + (f" and {more} more" if more > 0 else "")


def _plain(s: dict, cfg: dict, book: dict) -> str:
    """The leash's drawing for a burrow that stands: "" (to be had), or the old one instead:
    "on" (its days) or "off" (its rest). Asked only while one is to stand."""
    now, arr = abs_tick(s), _d(s.get("arrivals"))
    leash = _d(arr.get("leash"))
    failed = leash.get("tick") if leash.get("failed") else None
    p, off = _d(book.get("plain")), int(cfg.get("near_gates_plain_off_days", 7)) * TICKS_PER_DAY
    if p:
        age, idle = now - p["at"], now - p["last"]
        if 0 <= age < int(cfg.get("near_gates_plain_days", 14)) * TICKS_PER_DAY + off and 0 <= idle <= off:
            p["last"] = now
            return "on" if age < int(cfg.get("near_gates_plain_days", 14)) * TICKS_PER_DAY else "off"
        book.pop("plain", None)
        book["plain_seen"] = failed                      # (that failure has had its days: tried again)
    from feature_part import call
    if (call("arrivals", "section", None, s) is None or not cfg.get("arrivals_on", True)
            or failed is not None and failed != book.get("plain_seen")):
        book["plain"] = {"at": now, "last": now}
        return "on"
    return ""


def _leash_step(s: dict, memory, cfg: dict, sec: dict, sw, why: str, proposals: list, notes: list, birds: int = 0) -> None:
    """The standing leash on: the burrow at its radius, the wood cutters free while
    logs are few, looked over every few days (newcomers, new reasons to go farther).
    birds: the radius of the burrow that stands for birds, drawn the same way."""
    from features.f_arrivals import _c, leash_radius, section, wood_free
    radius = birds or leash_radius(cfg)
    what, live = ("near gates", "birds") if birds else ("work leash", "on")
    leash = _d(_d(section(s)).get("leash"))
    wood = wood_free(s, memory, cfg)
    tick = leash.get("tick")
    old = not isinstance(tick, int) or not (0 <= abs_tick(s) - tick
                                            < int(_c(cfg, "arrivals_leash_refresh_days")) * TICKS_PER_DAY)
    if leash.get("failed") and not old and not birds:
        notes.append(f"work leash: not on, {str(leash['failed'])[:120]}; tried again in a few days")
        return
    logs = _d(section(s)).get("logs_near")
    if wood.state:
        notes.append(f"{what}: {'uncounted' if logs is None else logs} free log(s) within {radius} tiles of the "
                     "gates: the wood cutters and a few haulers may go farther")
    if sec.get("on") is True and leash.get(live) is True and sec.get("radius") == radius and not old \
            and (leash.get("wood") is True) == bool(wood.state):
        return
    proposals.append(Proposal("arrivals_leash",
                              {"type": "arrivals_leash", "on": True, "radius": radius, "wood": bool(wood.state),
                               **({"birds": True} if birds else {})},
                              f"{why}: outdoor work stays within {radius} tiles of the gates (building sites, the depot "
                              "and the fort's own dead farther out excepted"
                              + ("; the wood cutters go free, logs are few)" if wood.state else ")"), 1 if birds else 3))
    sw.expect("arrivals_leash", {"type": "arrivals_leash", "on": True})
    wood.expect("arrivals_leash", {"type": "arrivals_leash", "wood": bool(wood.state)})


def _near_gates_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    from feature_part import call
    call("arrivals", "settings_step", None, s, cfg, proposals, memory)
    if not cfg.get("near_gates", True):
        return
    sec = _section(s)
    if sec is None:
        return
    now = abs_tick(s)
    book = _book(memory)
    dangers = surface_dangers(s)
    bad, why = unbeatable(s, memory, cfg, dangers)
    names = ", ".join(str(t.get("name") or t.get("id")) for t in dangers[:3])
    danger = bool(dangers)
    what_for, fresh = "danger" if bad else "", False      # fresh: a stalker in its short days
    if not bad:
        # (r34b) a stalker out of the deep layers (a hidden hostile, a were, a night
        # creature, a hostile arrival: planner_hostile_arrivals) hunts the dwarves out
        # far whatever the matchup: B's tavern keeper died 100 tiles from the gates
        from planner_hostile_arrivals import stalker_rows
        prowl = stalker_rows(s)
        if prowl:
            bad = danger = True
            what_for = "stalker"
            if isinstance(now, int):
                st, short = _d(book.get("stalk")), int(cfg.get("near_gates_short_days", 5)) * TICKS_PER_DAY
                if not (isinstance(st.get("last"), int) and 0 <= now - st["last"] <= short):
                    st = {"at": now}
                book["stalk"] = {"at": st["at"], "last": now}
                fresh = now - st["at"] < short
            why = stalker_why(s, prowl)
            names = ", ".join(str(t.get("name") or t.get("id")) for t in prowl[:3])
    if what_for != "danger":
        from planner_fliers import work_near        # (0.109.1) agitated birds about the dwarves
        birds = work_near(s, memory, cfg)
        if birds:
            what_for = "birds"
        if birds and not bad:
            bad = danger = True
            why = "agitated, over the dwarves outside"
            names = ", ".join(str(t.get("name") or t.get("id")) for t in birds[:3])
    from planner_switch import Switch, wall_now
    wall = wall_now(s)
    if bad:
        book["last"], book["who"] = now, names[:120]
        book["last_wall"] = wall
        book["for"] = what_for
    last, last_w = book.get("last"), book.get("last_wall")
    from real_hold import as_written, switch_hold_s
    # (0.108) `hold_s` by the game's pace at a raised cap, never under the Switch's own real seconds
    hold_s = switch_hold_s(cfg.get("near_gates_hold_s", 900), s, cfg, days=5)
    # (fix148 S3) kept `near_gates_hold_days` game days after the last danger left
    # AND `near_gates_hold_s` real seconds (a game day passes in ~25 s)
    # (the danger's own burrow alone: the standing leash keeps its hold)
    if (not bad and _d(_d(call("arrivals", "section", None, s)).get("leash")).get("on") is not True
            and _all_quiet(s, memory, cfg)):
        hold_s = min(hold_s, as_written(cfg.get("near_gates_quiet_s", 30), hold_s.least))
    left = hold_s.left_since(last_w, wall, now - last if isinstance(last, int) else None) \
        if isinstance(last_w, (int, float)) and last_w <= wall else 0.0
    held = (not bad and ((isinstance(last, int) and 0 <= now - last < cfg.get("near_gates_hold_days", 3) * TICKS_PER_DAY)
                         or left > 0))
    want = bad or held
    on = sec.get("on") is True
    radius = int(cfg.get("near_gates_radius", 25))
    arr = call("arrivals", "section", None, s)
    radius = min(radius, call("arrivals", "curfew_radius", None, s) or radius)      # never wider than the full moon's curfew holds
    # (fix148 S3) the burrow on the planner's one Switch: on at once for a danger
    # (the emergency), off no sooner than `near_gates_hold_s` after the AI took it
    # up. The weather keep-in's hand-off is the one override, booked on the Switch;
    # it blocks the burrow only while the keep-in holds the civilians inside: once
    # they are let out, a danger puts it back on at once (the emergency).
    sw = Switch(memory, "near_gates", cfg=cfg, hold_s=hold_s)
    from planner_weather import keep_in_active
    # (0.109.1) one that stands (birds; a stalker past the short days): drawn as the leash's
    drawn = _d(_d(arr).get("leash")).get("birds") is True
    standing = want and bool(cfg.get("near_gates_standing_on", True)) and isinstance(now, int) and (
        book.get("for") == "birds" or book.get("for") == "stalker" and (drawn or bad and not fresh))
    rest, plain = "", ""
    if standing:
        plain = _plain(s, cfg, book)
        rest = call("arrivals", "leash_stop", "", s, cfg, book, True, on)
        if rest:
            rest = f"{rest}: everyone may work anywhere for a while"
        elif plain == "off":
            rest = (f"it has stood {cfg.get('near_gates_plain_days', 14)} days as drawn for a short danger (no digging in it): "
                    f"let go for {cfg.get('near_gates_plain_off_days', 7)}")
        if rest:
            notes.append(f"near gates: {'the short drawing only' if bad and fresh else 'off'} with {book.get('who') or 'birds'} about, {rest}")
            standing = False
            want = bad = bad and fresh           # (a stalker's own few days are kept, drawn as ever)
    leash = call("arrivals", "leash_wanted", "", s, cfg, book, danger, on)
    harm = call("arrivals", "leash_stop", "", s, cfg, book)        # (0.109.1) it starves people or stops the work
    leash_on = _d(_d(arr).get("leash")).get("on") is True
    if harm and (leash or leash_on):
        notes.append(f"work leash: off, {harm}; left off for a while")
        leash = ""
    if (want or leash) and keep_in_active(memory):
        if on:
            sw.decide(False, s, observed=on, emergency=False)
            proposals.append(Proposal("near_gates", {"type": "near_gates", "on": False},
                                      "the weather keep-in holds the civilians inside (stricter): the near-gates "
                                      "burrow lets them go to it", 2))
            sw.expect("near_gates", {"type": "near_gates", "on": False})
        return
    # (the game's curfew runs without the feature's Python file: read here then)
    if not want and call("arrivals", "curfew_on", _d(_d(s.get("arrivals")).get("moon")).get("on") is True, s):
        notes.append("near gates: the full moon's curfew holds the civilians near the gates")
        return
    sw.decide(want or bool(leash), s, observed=on,
              emergency=True if bad else False if (rest and not leash or harm and leash_on) and not want else None)
    if leash and not want:
        if sw.state is not True:
            notes.append(f"work leash: not taken up again yet ({sw.held_words()})")
            return
        _leash_step(s, memory, cfg, sec, sw, leash, proposals, notes)
        return
    far = [r for r in _l(sec.get("far")) if isinstance(r, dict)]
    moon = call("arrivals", "curfew_on", False, s)              # (it holds the burrow: drawn anew after it)
    if standing and not plain and sw.state is True and not (moon and not on):
        if not moon:
            _leash_step(s, memory, cfg, sec, sw, f"{names or book.get('who') or 'birds'} ({why or 'seen lately'})", proposals,
                        notes, birds=radius)
    elif want != on and sw.held:
        notes.append(f"near gates: the burrow stays {'on' if on else 'off'} a while yet "
                     f"({sw.held_words()})")
    elif want and not on:
        what = (f"{names} ({why})" if bad else
                f"{book.get('who') or 'a great danger'} left the map under "
                f"{cfg.get('near_gates_hold_days', 3)} days ago")
        proposals.append(Proposal("near_gates", {"type": "near_gates", "on": True, "radius": radius},
                                  f"{what}: the civilians' work outside stays within {radius} tiles of the gates "
                                  "(the AI near gates burrow), so the alarm finds them near home "
                                  "(C's fishers 60-200 tiles out died before they got in)", 1))
        sw.expect("near_gates", {"type": "near_gates", "on": True})
    elif want and on and drawn and not standing:
        proposals.append(Proposal("near_gates", {"type": "near_gates", "on": True, "radius": radius},
                                  f"{names or book.get('who') or 'a great danger'}: the burrow drawn for birds, with its places "
                                  "farther out, is drawn anew without them", 1))
        sw.expect("near_gates", {"type": "near_gates", "on": True})
    elif (want and on and isinstance(sec.get("radius"), int) and sec["radius"] != radius
          and (_d(_d(arr).get("leash")).get("on") is True            # the leash drawn in, or the moon's
               or (arr is not None and cfg.get("arrivals_on", True)))):    # tighter burrow drawn out again
        proposals.append(Proposal("near_gates", {"type": "near_gates", "on": True, "radius": radius},
                                  f"{names or book.get('who') or 'a great danger'}: the work burrow of {sec['radius']} "
                                  f"tiles drawn {'in' if sec['radius'] > radius else 'out'} to {radius}", 1))
        sw.expect("near_gates", {"type": "near_gates", "on": True})
    elif want and on:
        stray = [r for r in far if not r.get("member") and not r.get("skip")]
        if stray:
            proposals.append(Proposal("near_gates_refresh", {"type": "near_gates", "on": True, "radius": radius},
                                      f"{len(stray)} civilian(s) outside far from the gates and not in the near-gates "
                                      "burrow (newcomers?): taken in", 2))
    elif not want and on:
        proposals.append(Proposal("near_gates", {"type": "near_gates", "on": False},
                                  f"the work leash does harm ({harm}): surface work goes anywhere again" if harm and leash_on else
                                  rest if rest else
                                  "no great danger the squads can't beat has been on the map for "
                                  f"{cfg.get('near_gates_hold_days', 3)} days: surface work goes anywhere again", 4))
        sw.expect("near_gates", {"type": "near_gates", "on": False})
    if want:
        if far:
            notes.append(f"near gates: {int(sec.get('far_total') or len(far))} citizen(s) still outside far from the "
                         f"gates {f'while {names} is about' if bad else _ago(book, now)}: {_names(far)}")
        merchants = int(_d(s.get("field_watch")).get("merchants") or 0)
        if bad and merchants:
            notes.append(f"near gates: {merchants} merchant(s) or their animals on the map while {names} is about: "
                         "arrivals walk in from the edge and the AI can't stop them (a squad guards the caravan "
                         "only where the matchup allows)")
