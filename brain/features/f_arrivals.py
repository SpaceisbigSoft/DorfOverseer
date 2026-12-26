"""The watch for beasts that come, the standing work leash, the full moon's curfew.

The watch and the curfew run in the game (lua/ai-feat-arrivals.lua); here:
  * arrivals_set: the switches below given to the game once (kept in the save);
  * the alarm the watch raised taken as the AI's own (note_cycle), so the
    planner lowers it as it does one it raised itself;
  * the journal: "seen at tick, alarm at tick, gates shut at tick, all inside at
    tick" (kind arrival_watch), a line each time one of them is reached;
  * the leash's judgement (leash_wanted, wood_free), used by planner_near_gates.

The leash (R3 and W1, 5 Dec run): the great beasts killed people outside, not
behind the gates; C's Cyclops four, 55 to 123 tiles out, the alarm already up. So
outdoor work stays within arrivals_leash_radius of the gates once the fort has
arrivals_leash_citizens or arrivals_leash_wealth, or for a season after a danger
was on the surface. With few logs within reach of the leashed (or the count
unread) the wood cutters and a few haulers go free: wood must never run out for it.
(0.110) It is ON as shipped, with arrivals_birds_on (package 1.11: with it, soldiers without
orders are kept in it while agitated wildlife is about, a member who can't get home is let out,
and it is drawn to arrivals_leash_angry_radius where the felling has angered the wild);
`"arrivals_leash_on": false` in a fort's config.json (read when the overseer starts) switches it
off there, true keeps it on whatever arrivals_birds_on says; the curfew is not its matter. It is on too while an agitated flier (a raven the woods sent) is about, and
arrivals_leash_flier_days after: arrivals_leash_fliers_on. And it is ended, and left off for
arrivals_leash_rest_days, when it does harm (leash_stop): members grown thirsty or
hungry in it, far more jobs called off a day than before it, or drink or brewable plants
under the planner's own low marks (it does not go on while they are).

The bridge without this feature reports no `arrivals`: nothing is proposed.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick
from util import is_int as _int, is_num as _num

__all__ = ["CONFIG", "FEATURE", "leash_wanted", "leash_stop", "wood_free", "leash_radius", "settings_step", "section", "curfew_on", "curfew_radius",
           "adopt_alarm", "journal"]

CONFIG = {
    "arrivals_birds_on": True,            # (0.110) package 1.11's one switch: the leash as shipped, escorts for hunts, bolts and trees by budget
    "arrivals_leash_angry_radius": 30,    # the leash where the wild is angry (planner_tree's warning): shorter ways out
    "arrivals_on": True,
    "arrivals_watch_on": True,            # the game's own watch for beasts
    "arrivals_invaders_on": True,         # ...and for armed invaders near a dwarf outside
    "arrivals_breach_on": True,              # (0.109.4) ...and for an invader within the walls: written down at once
    "arrivals_breach_send_on": False,              # ...and the squads with no order at all sent at one deep inside (off: never seen in a game; the watch wakes the planner, whose orders they get)
    "arrivals_folk_on": True,             # (0.118) wild beast-folk at grips with the fort's own are a danger, and sound the alarm (lua/ai-wild-folk)
    "arrivals_curfew_on": True,           # civilians near the gates from moon phase 26 to 1
    "arrivals_curfew_citizens": 30,       # ...in a fort of this many
    "arrivals_curfew_radius": 25,
    "arrivals_leash_on": True,            # config.json's own word wins (_own_word)
    "arrivals_leash_radius": 40,
    "arrivals_leash_citizens": 70,
    "arrivals_leash_wealth": 80000,
    "arrivals_leash_min_citizens": 20,    # never in a smaller fort: it needs every hand far and wide
    "arrivals_leash_season_days": 84,     # this long after a danger on the surface
    "arrivals_leash_refresh_days": 3,     # newcomers taken in, the reasons to go farther read again
    "arrivals_leash_fliers_on": True,              # ...and while an agitated flier is about
    "arrivals_leash_flier_days": 7,       # ...and this long after the last
    "arrivals_leash_guard_on": True,               # ended when it does harm:
    "arrivals_leash_parched": 3,          # this many let out of it thirsty or hungry within 3 days
    "arrivals_leash_cancel_times": 3.0,   # jobs called off in a day: this many times what they were before it...
    "arrivals_leash_cancel_least": 40,    # ...and at least this many, on two days
    "arrivals_leash_rest_days": 28,       # then left off this long
    "arrivals_birds_rest_days": 7,        # ...the near-gates burrow that stands for birds, this long
    "arrivals_leash_cooldown_ticks": 300,
    "arrivals_set_cooldown_ticks": 300,
    "arrivals_wood_low": 30,              # free logs within the leash: the cutters go free at this few...
    "arrivals_wood_ok": 60,               # ...and are called back at this many
}


OLD_EXAMPLE = "true = the work leash in this fort"      # how config.example.json explained its `false` up to 0.109


def _own_word(cfg: dict) -> dict:
    """config.json's `arrivals_leash_on`, true or false; anything else is not taken. A false with the old
    example's words beside it was copied, not chosen: as shipped, and said (_leash_said)."""
    try:
        from dfhack import read_config
        conf = read_config()
        v = conf.get("arrivals_leash_on")
        if v is False and str(conf.get("_arrivals_leash_on") or "").startswith(OLD_EXAMPLE):
            return {**cfg, "arrivals_leash_copied": True}
        return {**cfg, "arrivals_leash_on": v, "arrivals_leash_own": v} if isinstance(v, bool) else cfg
    except Exception:  # noqa: BLE001  (no config: as shipped)
        return cfg


CONFIG = _own_word(CONFIG)


def _c(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def section(s: dict) -> dict | None:
    """The game's `arrivals` report, or None (an older bridge, or it failed)."""
    a = s.get("arrivals")
    if "arrivals" in _d(s.get("_errors")) or not isinstance(a, dict) or "watch" not in a or a.get("error") and not a.get("moon"):
        return None
    return a


def curfew_on(s: dict) -> bool:
    return _d(_d(section(s)).get("moon")).get("on") is True


def curfew_radius(s: dict) -> int | None:
    """The radius the full moon's curfew holds now, None without one."""
    v = _d(_d(_d(section(s)).get("moon")).get("now")).get("radius") if curfew_on(s) else None
    return v if _int(v) else None


def settings_step(s: dict, cfg: dict, proposals: list, memory=None) -> None:
    """The game's switches as the config and the Rules have them."""
    a = section(s)
    if a is None:
        return
    from planner_core import player_rules
    on = bool(_c(cfg, "arrivals_on"))
    want = {"watch": on and bool(_c(cfg, "arrivals_watch_on")), "curfew": on and bool(_c(cfg, "arrivals_curfew_on")),
            "gates": bool(player_rules(s).get("gate_lever")),
            "curfew_min": int(_c(cfg, "arrivals_curfew_citizens")), "curfew_radius": int(_c(cfg, "arrivals_curfew_radius"))}
    if "invaders" in a:                           # (a game side that knows it: 0.106.3)
        want["invaders"] = bool(_c(cfg, "arrivals_invaders_on"))
    if "birds" in a:                              # (0.109.2) the watch for agitated birds between two looks
        from planner_fliers import watch_mode
        want["birds"] = watch_mode(s, memory, cfg) if want["watch"] else "off"
    if "breach" in a:                             # (0.109.4) lua/ai-breach-watch
        send = _c(cfg, "arrivals_breach_send_on") and player_rules(s).get("attack_policy") != "never"
        want["breach"] = "off" if not (want["watch"] and _c(cfg, "arrivals_breach_on")) else "send" if send else "watch"
    if "folk" in a:                               # (0.118) lua/ai-wild-folk
        want["folk"] = on and bool(_c(cfg, "arrivals_folk_on"))
    runs = want["watch"] or want["curfew"]
    if all(a.get(k) == v for k, v in want.items()) and (a.get("on") is True or not runs):
        return
    if not runs and not a.get("watch") and not a.get("curfew"):
        return                                    # off, and never switched on
    proposals.append(Proposal("arrivals_set", {"type": "arrivals_set", **want},
                              "the game's own watch for beasts that come and the full moon's curfew: "
                              + ("set as the config has them" if runs else "switched off"), 1))


def answered(cfg: dict) -> bool:
    return bool(_c(cfg, "arrivals_birds_on"))


def leash_asked(cfg: dict) -> bool:
    """The standing leash is this fort's: as shipped with package 1.11, or by config.json's own word."""
    return bool(_c(cfg, "arrivals_leash_on")) and (answered(cfg) or _d(cfg).get("arrivals_leash_own") is True)


def leash_extra(s: dict, cfg: dict) -> dict:
    """(0.110) What goes with the leash's action: members who can't get home let out; soldiers with no orders
    taken in while agitated wildlife is about. {}: switched off, or a bridge that doesn't know it."""
    if not answered(cfg) or _d(_d(section(s)).get("leash")).get("v") != 2:
        return {}
    about = agitated_fliers(s) or any(isinstance(t, dict) and t.get("agitated") is True and t.get("can_reach_dwarves") is True
                                      for t in _l(_d(s.get("others_on_map")).get("threats")))
    return {"guard": True, **({"soldiers": True} if about else {})}


def leash_extra_same(s: dict, cfg: dict) -> bool:
    """The game holds the leash with what leash_extra asks (soldiers too many wait for the next look over it)."""
    leash, want = _d(_d(section(s)).get("leash")), leash_extra(s, cfg)
    return leash.get("v") != 2 or (leash.get("guard") is True) == ("guard" in want) and (
        leash.get("soldiers") is True or "soldiers" not in want)


def leash_radius(cfg: dict, memory=None) -> int:
    """Always wider than the danger's: the game tells the two burrows apart by it."""
    near = cfg.get("near_gates_radius", 25) if isinstance(cfg, dict) else 25
    radius = int(_c(cfg, "arrivals_leash_radius"))
    if answered(cfg) and _d(_d(getattr(memory, "ext", None)).get("tree")).get("warn") is True:
        radius = min(radius, int(_c(cfg, "arrivals_leash_angry_radius")))
    return min(60, max(radius, int(near) + 1))


def agitated_fliers(s: dict) -> int:
    """The agitated fliers about (not down in the caverns)."""
    return sum(1 for t in _l(_d(s.get("others_on_map")).get("threats"))
               if isinstance(t, dict) and t.get("agitated") is True and t.get("flier") is True
               and not str(t.get("layer") or "").startswith(("Cavern", "MagmaSea", "Underworld")))


def leash_wanted(s: dict, cfg: dict, book: dict, danger: bool, on: bool = False) -> str:
    """Why the outdoor work stays near the gates now ("" if it need not). danger:
    one is on the surface now (booked). on: the leash is on (a little slack below
    the marks, so it doesn't flap)."""
    now = abs_tick(s)
    if danger and _int(now):
        book["any_last"] = now
    fliers = agitated_fliers(s) if _c(cfg, "arrivals_leash_fliers_on") else 0
    if fliers and _int(now):
        book["flier_last"] = now
    if not (_c(cfg, "arrivals_on") and leash_asked(cfg)) or section(s) is None:
        return ""
    from fort_people import fort_people
    pop = fort_people(s)                 # (0.110) the leash doesn't come off while a squad is out
    if not _int(pop) or pop < int(_c(cfg, "arrivals_leash_min_citizens")):
        return ""
    slack = 0.85 if on else 1.0
    if pop >= _c(cfg, "arrivals_leash_citizens") * slack:
        return f"{pop} citizens"
    wealth = s.get("wealth")
    if _num(wealth) and wealth >= _c(cfg, "arrivals_leash_wealth") * slack:
        return f"the fort's wealth ({int(wealth)}) draws great beasts"
    if fliers:
        return f"{fliers} agitated flier(s) about"
    last = book.get("flier_last") if _c(cfg, "arrivals_leash_fliers_on") else None
    if _int(last) and _int(now) and 0 <= now - last < int(_c(cfg, "arrivals_leash_flier_days")) * TICKS_PER_DAY:
        return f"an agitated flier was about {(now - last) // TICKS_PER_DAY} day(s) ago"
    last = book.get("any_last")
    if _int(last) and _int(now) and 0 <= now - last < int(_c(cfg, "arrivals_leash_season_days")) * TICKS_PER_DAY:
        return f"a danger was on the surface {(now - last) // TICKS_PER_DAY} day(s) ago"
    return ""


def _want(s: dict, cfg: dict) -> str:
    """Drink or brewable plants under the planner's own low marks: every hand far and wide."""
    from planner_core import PLANNER_CONFIG
    from planner_farms import drink_known_short
    from planner_farms_supply import brew_plants_low
    cfg = {**PLANNER_CONFIG, **cfg}
    return "drink runs low" if drink_known_short(s, cfg) else "plants to brew run low" if brew_plants_low(s, cfg) else ""


def leash_stop(s: dict, cfg: dict, book: dict, birds: bool = False, standing: bool = False) -> str:
    """Why the leash must be off now, for the harm it did ("" if it need not). The
    jobs called off a day are measured while no burrow holds the work (book:
    leash_cancels, a running mean) and compared on two days with it on.
    birds: asked for the burrow that stands for birds (planner_near_gates; `standing`:
    it does now), which rests by its own book and days."""
    a, now = section(s), abs_tick(s)
    if a is None and not birds or not _int(now) or not _c(cfg, "arrivals_leash_guard_on"):
        return ""
    rkey, bkey, days = ("birds_rest", "birds_bad", "arrivals_birds_rest_days") if birds else \
        ("leash_rest", "leash_bad", "arrivals_leash_rest_days")
    rest = _d(book.get(rkey))
    if _int(rest.get("at")) and 0 <= now - rest["at"] < int(_c(cfg, days)) * TICKS_PER_DAY:
        return str(rest.get("why") or "it did harm")
    # (0.110) one burrow, two reasons for it: let go for harm under the one, it isn't drawn at once for the other
    rest = _d(book.get("leash_rest" if birds else "birds_rest")) if answered(cfg) else {}
    if _int(rest.get("at")) and 0 <= now - rest["at"] < int(_c(cfg, "arrivals_birds_rest_days")) * TICKS_PER_DAY:
        return str(rest.get("why") or "it did harm")
    leash, near = _d(_d(a).get("leash")), _d(s.get("near_gates"))
    n, why = leash.get("cancels"), _want(s, cfg)
    # (0.118) an alarm calls everybody in and off their work: 405 to 1,171 jobs called off a day under one, five times in
    # games 7 and 8, laid at the leash's door (38 days without harm till then): off for 7 to 28 days, once with the birds still there
    if s.get("civ_alert") is True:
        book["leash_alarm"] = now
    if _int(book.get("leash_alarm")) and 0 <= now - book["leash_alarm"] <= TICKS_PER_DAY:
        n = None                                     # (the count is the last day's: no word on the leash, nor on the days without)
        book.pop(bkey, None)
    if not (standing if birds else leash.get("on") is True):
        book.pop(bkey, None)
        read = book.get("leash_read")
        if _int(n) and near.get("on") is not True and not (_int(read) and 0 <= now - read < TICKS_PER_DAY):
            was = book.get("leash_cancels")
            book["leash_cancels"] = round(was * 0.8 + n * 0.2, 1) if _num(was) else n
            book["leash_read"] = now
        return why
    dry = leash.get("parched")
    if not why and _int(dry) and dry >= int(_c(cfg, "arrivals_leash_parched")):
        why = f"{dry} let out of it thirsty or hungry within 3 days"
    was, since = book.get("leash_cancels"), near.get("since")
    if not why and _int(n) and _num(was) and _int(since) and now - since > TICKS_PER_DAY:
        bad = _d(book.get(bkey))
        if n < max(int(_c(cfg, "arrivals_leash_cancel_least")), was * float(_c(cfg, "arrivals_leash_cancel_times"))):
            book.pop(bkey, None)
        elif not _int(bad.get("at")):
            book[bkey] = {"at": now}
        elif now - bad["at"] >= TICKS_PER_DAY:
            why = f"{n} jobs called off in a day, {was:g} before it"
    if why:
        book[rkey] = {"at": now, "why": why}
        book.pop(bkey, None)
    return why


def wood_free(s: dict, memory, cfg: dict):
    """The Switch for the cutters' freedom, decided: .state True while free logs
    within the leash are few or uncounted (at once: wood never waits for a hold)."""
    from planner_switch import Switch
    a = _d(section(s))
    low, ok = int(_c(cfg, "arrivals_wood_low")), int(_c(cfg, "arrivals_wood_ok"))
    n = a.get("logs_near")
    n = n if _int(n) else None
    leash = _d(a.get("leash"))
    sw = Switch(memory, "arrivals_wood", on_at=low, off_at=max(ok, low + 1), cfg=cfg)
    short = n is None or n <= low
    sw.decide(True if n is None else n, s, observed=leash.get("wood") is True if leash.get("on") or leash.get("birds") else None,
              emergency=True if short else None)
    if sw.state is None:
        sw.state = n < ok                         # a new leash, between the marks: free until there is enough
    return sw


def adopt_alarm(s: dict, memory) -> bool:
    """The alarm the game's watch raised is the AI's (the planner lowers it later)."""
    al = _d(_d(section(s)).get("alarm"))
    if memory is None or s.get("civ_alert") is not True or getattr(memory, "ai_alert_raised", False) or not _int(al.get("tick")):
        return False
    from planner_alarm import note_alarm_change
    from planner_switch import wall_now
    memory.ai_alert_raised = True
    memory.quiet_cycles = 0
    note_alarm_change(memory, al["tick"], True,
                      f"1 threat(s) can reach the dwarves ({al.get('name') or al.get('kind')}: the game's own watch)",
                      wall=wall_now(s),
                      raiser={"id": al["id"], "name": str(al.get("name") or "?")} if _int(al.get("id")) else None)
    return True


def _escorts(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_birds import escort_rule
    escort_rule(s, ctx, proposals, notes)


def _record(action: dict, reply: dict, memory, now) -> None:
    from planner_bolts import book_wood, record_practice
    book_wood(action, reply, memory, now)
    record_practice(action, reply, memory, now)


def _leash_said(s: dict, memory, cfg: dict) -> list:
    """(0.110) Once a game year: what this fort's config.json has to do with the leash being off or on."""
    if not answered(cfg):
        return []
    line = ("the work leash is on: the false in config.json came with the old example (its words stand beside it); to keep "
            "the leash off, take the line _arrivals_leash_on out") if _d(cfg).get("arrivals_leash_copied") is True else \
        "the work leash is off: this fort's config.json says arrivals_leash_on: false" \
        if _d(cfg).get("arrivals_leash_own") is False else ""
    ext, year = getattr(memory, "ext", None), _d(s.get("date")).get("year")
    if not line or not isinstance(ext, dict) or not _int(year):
        return []
    book = ext.setdefault("arrivals", {})
    if book.get("leash_said") == year:
        return []
    book["leash_said"] = year
    return [line]


def _note_cycle(s: dict, memory, cfg: dict):
    if answered(cfg):
        from planner_bolts import note_wood
        note_wood(s, memory)
    return _leash_said(s, memory, cfg) + _alarm_said(s, memory)


def _alarm_said(s: dict, memory) -> list:
    if adopt_alarm(s, memory):
        return ["the game's own watch raised the alarm for "
                f"{_d(_d(section(s)).get('alarm')).get('name') or 'a danger'}: the AI's from here"]
    return []


STAGES = ("recall_tick", "alarm_tick", "armed_tick", "shut_tick", "civilians_tick", "inside_tick", "over")


def journal(s: dict, memory) -> list:
    """A line for each beast each time a stage was reached; one for each curfew ended."""
    a = section(s)
    if a is None or memory is None:
        return []
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return []
    book = ext.setdefault("arrivals", {})
    said = _d(book.get("said"))
    out, keep = [], {}
    for r in _l(a.get("seen")):
        if not isinstance(r, dict) or not _int(r.get("came")):
            continue
        key = f"{r.get('id')}:{r['came']}"
        have = [k for k in STAGES if _int(r.get(k))]
        why = r.get("alarm_why") or r.get("gates_why") or r.get("recall_why")
        stamp = ",".join(have) + ("!" if why else "")
        keep[key] = stamp
        if said.get(key) == stamp:
            continue
        seen = r["surface_tick"] if _int(r.get("surface_tick")) else r["came"]
        line = {"kind": "arrival_watch", "id": r.get("id"), "name": r.get("name"), "what": r.get("kind"),
                "place": r.get("place"), "came": r["came"], "seen": seen,
                "after": {k[:-5] if k.endswith("_tick") else k: r[k] - seen for k in have}}
        for k in ("sx", "sy", "sz", "alarm_by", "outside_at", "outside_now", "called_in", "gates", "gates_over", "open_for", "below", "over_why"):
            if r.get(k) not in (None, [], {}):
                line[k] = r[k]
        if why:
            line["why_not"] = str(why)[:160]
        out.append(line)
    book["said"] = keep
    last = _d(_d(a.get("moon")).get("last"))
    if _int(last.get("since")) and book.get("moon") != last["since"]:
        book["moon"] = last["since"]
        out.append({"kind": "moon_curfew", **{k: v for k, v in last.items() if v is not None}})
    return out


FEATURE = {
    "name": "arrivals",
    "config": CONFIG,
    "rules": [("needs", _escorts)],
    "sections": {"arrivals": {}},
    "classes": {"arrivals_set": "defence", "arrivals_leash": "defence"},
    "words": {"arrivals_set": "set the game's watch for beasts and the full moon's curfew",
              "arrivals_leash": "keep the civilians' work outside near the gates (the standing leash)"},
    "themes": {"arrivals_set": "watch for beasts", "arrivals_leash": "keep outdoor work near the gates"},
    "note_cycle": _note_cycle,
    "record": _record,
    "journal": journal,
}
