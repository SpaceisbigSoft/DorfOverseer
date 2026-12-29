"""Feature `health` (0.110): bodies gone before they smell (2.4), the moods' rare goods put by and the patients judged by
their thirst (1.12), the bleeding first and the wait for a bed measured (2.9), the care for needs judged by its
effect (6.1), the soldiers' time off by their worst need (6.2: planner_leisure, planner_society read its switch).
The bridge's half: lua/ai-feat-health.lua (ai-bodies, ai-wounded, ai-mood-keep)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick
from planner_health_switch import health_on
from util import int_or_none as _num

CONFIG = {
    "health_on": True,                # the whole file
    "health_bodies_on": True,         # 2.4
    "health_bodies_max": 100, "health_bodies_days": 14, "health_bodies_indoor_days": 3,
    "health_bodies_own_on": True,     # (0.118) the burial jobs of the fort's own dead indoors before other hauling
    "health_bodies_pets_on": True,    # (0.118f) a free tomb opened to each dead pet lying indoors, three left to the dwarves alone
    "health_bodies_fetch_on": True,   # (0.118f) our own dead outside are a reason for the order to gather from outside (planner_industry_disposal)
    "health_bodies_spoil_on": True,   # (0.118e) meals about to rot in a kitchen, no haul job on them, are set in a food pile (0.119) or, with no room there, go before they smell
    "health_bodies_butcher_corpses": 10,    # another butcher's shop at this many bodies waiting for each that stands
    "health_moods_on": True,          # 1.12
    "health_keep_silk": 3, "health_keep_glass": 2,      # put by (forbidden) until a mood asks
    "health_kit_silk": 5, "health_kit_glass": 4,        # wanted of the caravans (once a year each)
    "health_wounded_on": True,        # 2.9
    "health_care_on": True,           # 6.1
    "health_soldiers_on": True,       # 6.2 (planner_off_duty: one owner of who rests)
    # (0.111) old forts
    "health_infection_on": True, "health_still_days": 56,       # an old infection that stands still is no patient (planner_infection)
    "health_turn_on": True, "health_turn_days": 168, "health_turn_out_days": 84,     # lighter days that don't help end (planner_stress_years)
    # (0.112) the unhappy, man by man (planner_people_effect)
    "health_people_on": True,         # marks of each one's stress; lighter days end by it, not by the long-term stress
    "health_people_places_on": True,         # lighter days for each of the miserable
    "health_people_soldier_on": True,        # who stays unhappy in a squad for half a year goes home, one a month
    "health_people_plain_on": True,          # no recreation burrow for the plain unhappy
    "health_moves_on": True,          # (0.114) who rose or fell within a week and what he felt: journal, ranking (planner_minds_moves; changes nothing)
    "health_worn_on": True,           # (0.118) a soldier one fight broke, or whom the squad's life wears down, goes home before he is miserable (planner_minds_worn)
    "health_pick_on": True, "health_pick_max": 2,       # (0.118) the very unhappy get places in the digging crew (planner_minds_pick)
    "minds_pick_cooldown_ticks": TICKS_PER_DAY,
    "health_children_on": True,       # (0.115) children off the chores that show them the dead, more by Welfare (planner_children)
    "child_chores_cooldown_ticks": TICKS_PER_DAY,
    "health_caps_on": True, "health_dead_max": 200,             # what only grows: the dead on the active list, webs nobody can fetch
    "minds_turn_cooldown_ticks": 7 * TICKS_PER_DAY,
    "health_bodies_dry_days": 3,
    "health_bodies_food_days": 1,     # (0.115) rotten food indoors, hauled or not, is gone after this; a War-hold (Welfare under -30) a day more; 0: as the bodies
    "bodies_clear_cooldown_ticks": 600, "bodies_dump_cooldown_ticks": 28 * TICKS_PER_DAY,
    "wounded_first_cooldown_ticks": 150, "mood_keep_cooldown_ticks": TICKS_PER_DAY,
}
MAD = {"melancholy", "raving", "berserk", "catatonic", "traumatized"}
NO_DUMP_DAYS = 7               # a dump out of every dwarf's reach this long is moved (a gate shut for a day is none)


def _on(ctx, name: str) -> bool:
    return health_on(ctx.cfg, name)


def _sec(s: dict, name: str) -> dict:
    v = _d(s.get(name))
    return {} if v.get("error") or name in _d(s.get("_errors")) else v


def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    return ext.setdefault("health", {}) if isinstance(ext, dict) else {}


# --- 2.4 bodies and rot -------------------------------------------------------------------

def dumps_reached(b: dict) -> int:
    """(0.118) The dumps a dwarf can walk to, inside or out: `reach` counts only those under the sky, and a fort that keeps to
    itself, its dump inside, was told that no dwarf could walk to it and given one outside after a week."""
    rows = [d for d in _l(b.get("dumps")) if isinstance(d, dict)]
    return max(_num(b.get("reach")) or 0, sum(1 for d in rows if d.get("reach") is True))


def bodies_rule(s, ctx, proposals, notes) -> None:
    b = _sec(s, "bodies")
    if not b:
        return
    on = _on(ctx, "health_bodies_on")
    days = max(3, _num(ctx.cfg.get("health_bodies_days")) or 14)
    indoor = max(1, _num(ctx.cfg.get("health_bodies_indoor_days")) or 3)
    dry = max(0, _num(ctx.cfg.get("health_bodies_dry_days", 3)) or 0)     # (0.111 hands) a shop's dry waste; 0: as the rest
    food = max(0, _num(ctx.cfg.get("health_bodies_food_days", 1)) or 0)
    welfare = _d(_d(s.get("settings")).get("traits")).get("welfare")
    if food and isinstance(welfare, (int, float)) and welfare < -30:
        food += 1
    if isinstance(b.get("on"), bool) and (b["on"] != on or on and "days" in b and ((b["days"], b.get("indoor_days")) != (days, indoor) or b.get("dry_days", dry) != dry or b.get("food_days", food) != food)):
        proposals.append(Proposal("bodies_mode", {"type": "bodies_mode", "on": on, **({"days": days, "indoor_days": indoor, **({"dry_days": dry} if "dry_days" in b else {}), **({"food_days": food} if "food_days" in b else {})} if on else {})},
                                  "the bridge's look after the dead lying about follows the setting health_bodies_on", 5))
    if not on:
        return
    n = {k: _num(b.get(k)) or 0 for k in ("mark", "unmark", "first", "rot", "marked", "over14")}
    own = _d(b.get("own"))
    bury = bool(own) and _on(ctx, "health_bodies_own_on")
    n["own"] = (_num(own.get("first")) or 0) if bury else 0
    alert = bool(_d(s.get("disposal")).get("siege") or s.get("civ_alert"))
    if alert:
        n["mark"] = n["first"] = n["own"] = 0             # nobody is sent out for a body now; what is overdue crumbles all the same
    n["spoil"] = (_num(b.get("spoil")) or 0) if _on(ctx, "health_bodies_spoil_on") else 0
    pets = _d(own.get("pets"))
    n["pets"] = (_num(pets.get("want")) or 0) if _on(ctx, "health_bodies_pets_on") and not alert else 0
    if n["marked"] or n["mark"]:
        notes.append(f"{n['marked']} bodies and rotten things marked for the dump ({b.get('jobs')} jobs, {b.get('taken')} taken, the "
                     f"oldest {b.get('oldest_days')} days), {n['mark']} lying indoors unmarked")
    if _num(own.get("indoors3")):
        notes.append(f"{own['indoors3']} of the fort's own dead have lain indoors for 3 days and more, unburied (the longest "
                     f"{own.get('oldest_days')} days; {own.get('on_job')} of {own.get('n')} unburied"
                     + (f", {own['parts']} of them severed parts," if _num(own.get("parts")) else "")
                     + f" have a burial job, {own.get('taken')} taken)")
    if _num(pets.get("indoors3")):
        notes.append(f"{pets['indoors3']} dead pet(s) have lain indoors for 3 days and more (the longest {pets.get('oldest_days')} days): "
                     f"DF buries them only in a tomb that takes pets, {pets.get('open')} of the free ones do")
    if n["mark"] or n["unmark"] or n["first"] or n["rot"] or n["own"] or n["spoil"] or n["pets"]:
        what = [w for k, w in (("own", f"{n['own']} burial(s) indoors before other work, the fort's own dead first"),
                               ("mark", f"{n['mark']} bodies or rotten things indoors marked for the dump before they smell"),
                               ("first", f"{n['first']} of their dump jobs before other work"),
                               ("unmark", f"{n['unmark']} useful bones, shells and wool off the dump list (they never rot; moods want them)"),
                               ("rot", f"{n['rot']} nobody hauled in time crumbled away, as DFHack's deteriorate does it"),
                               ("pets", f"{n['pets']} free tomb(s) opened to the fort's dead pets, who lie indoors"),
                               ("spoil", f"{n['spoil']} stack(s) of meals left in a kitchen, about to rot and nobody sent for them: set in a food pile, or taken away before they smell where none has room"))
                if n[k]]
        a = {"type": "bodies_clear", "max": ctx.cfg.get("health_bodies_max", 100), "days": days, "indoor_days": indoor}
        if alert:
            a["haul"] = False
        elif bury:
            a["own"] = True           # (each time: the class's list is whole, one not named loses its place)
        if n["pets"]:
            a["pets"] = True
        if n["spoil"]:
            a["spoil"] = True
        proposals.append(Proposal("bodies_clear", a, "; ".join(what), 3))
    dumps = [d for d in _l(b.get("dumps")) if isinstance(d, dict)]
    if alert or not n["marked"] and not n["mark"]:
        return
    coming = _d(_d(s.get("buildings")).get("clearing")).get("dump")
    if not dumps and not coming:
        a = {"type": "place_surface", "kind": "dump"}
        from planner_industry_disposal import dump_asked
        if not dump_asked(proposals):
            proposals.append(Proposal("bodies_dump", a, "bodies lie about and the fort has no garbage dump: one made outside", 4))
    elif dumps and not dumps_reached(b) and isinstance(_book(ctx.memory).get("no_dump"), int) \
            and ctx.now - _book(ctx.memory)["no_dump"] >= NO_DUMP_DAYS * TICKS_PER_DAY:
        proposals.append(Proposal("bodies_dump", {"type": "place_dump", "inside": False, "move": True},
                                  f"no dwarf has been able to walk to the garbage dump for {NO_DUMP_DAYS} days: another in its place, "
                                  "in reach", 4))


# --- 1.12 moods and patients ----------------------------------------------------------------

def mood_keep_rule(s, ctx, proposals, notes) -> None:
    k = _sec(s, "mood_keep")
    if not k:
        return
    silk, glass = _num(k.get("silk")) or 0, _num(k.get("glass")) or 0
    if k.get("moody") is True or not _on(ctx, "health_moods_on"):
        if silk or glass or _num(k.get("far")):
            proposals.append(Proposal("mood_keep", {"type": "mood_keep", "release": True},
                                      f"{silk} silk cloth(s) and {glass} raw green glass put by for a strange mood: let go", 0))
        return
    st = _sec(s, "mood_stock")
    ws, wg = int(ctx.cfg.get("health_keep_silk", 3)), int(ctx.cfg.get("health_keep_glass", 2))
    more = (silk < ws and (_num(st.get("silk")) or 0) > silk) or (glass < wg and (_num(st.get("glass")) or 0) > glass)
    if more or _num(k.get("far")):
        proposals.append(Proposal("mood_keep", {"type": "mood_keep", "silk": ws, "glass": wg},
                                  "silk cloth and raw green glass put by for the next strange mood (6 and 3 of the 8 that failed "
                                  "lacked them; what was bought had been cut up)", 5))


def shells_rule(s, ctx, proposals, notes) -> None:
    """No shell in the fort: turtles, mussels and oysters carry them, and only a fishery takes them out (no caravan sells
    one). With water to fish in, or a raw catch lying there, and no fishery: one is built, in the ordinary turn."""
    if not _on(ctx, "health_moods_on") or s.get("civ_alert") or ctx.citizens < 20:
        return
    if _num(_sec(s, "mood_stock").get("shells")) != 0:
        return
    from planner_core import _has_shop, _workshops_busy, shop_count
    b, raw = _d(s.get("buildings")), _num(_d(s.get("stocks")).get("raw_fish")) or 0
    water = _num(_d(s.get("labor")).get("fish_water")) or 0
    if not b or _has_shop(b, "Fishery"):
        if raw and shop_count(b, "Fishery"):
            notes.append(f"no shell for a strange mood; {raw} raw fish wait at the fishery (turtles, mussels and oysters have one)")
        return
    if not (raw or water) or _workshops_busy([p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]) \
            or any("Fishery" in _l(_d(p.action).get("shops")) for p in proposals):
        return
    proposals.append(Proposal("mood_shells", {"type": "start_project", "kind": "workshops", "shops": ["Fishery"]},
                              "no shell for a strange mood, water to fish in and no fishery: one, for the shells of turtles, mussels "
                              "and oysters (and the catch for the kitchen)", 6))


def _missing(m: dict) -> list:
    from planner_moods import mood_item_text
    out = []
    for x in _l(m.get("missing")):
        if isinstance(x, dict):
            try:
                out.append(mood_item_text(x))
            except Exception:  # noqa: BLE001
                out.append(str(x.get("item") or "?"))
    return out


MOOD_GRACE = 3 * TICKS_PER_DAY


def mood_ends(s: dict, book: dict, now: int) -> list[dict]:
    """The moods that ended since the last look: failed with what was missing, or done."""
    if "moods" in _d(s.get("_errors")) or not isinstance(_d(s.get("moods")).get("list"), (list, dict)):
        return []
    rows = {str(m.get("unit_id")): m for m in _l(_d(s.get("moods")).get("list")) if isinstance(m, dict)}
    was, out = _d(book.get("moods")), []
    book["moods"] = {}
    made = _num(_d(_sec(s, "artifacts").get("counts")).get("mine"))
    late = _d(book.pop("moods_gone", None))          # (0.118d) gone with something missing: judged MOOD_GRACE days on, by the artifact
    for uid, m in rows.items():
        if m.get("craft"):
            old = _d(was.get(uid) or late.get(uid))      # (0.118p) back on the list within MOOD_GRACE: the same mood
            base = old["made"] if old.get("made") is not None else made       # (kept over a look that has no count)
            book["moods"][uid] = {"name": str(m.get("name") or uid)[:60], "at": old.get("at", now), "missing": _missing(m)[:4],
                                  "shop": m.get("workshop"), **({"made": base} if base is not None else {})}
    for uid, old in late.items():
        if isinstance(old, dict) and uid not in was:
            was[uid] = old
    for uid, old in was.items():
        if uid in book["moods"] or not isinstance(old, dict):
            continue
        m = _d(rows.get(uid))
        # gone from the list with something still missing: dead or mad before this look (a finished one had it all days before)
        failed = str(m.get("mood") or "").lower() in MAD or not m and bool(old.get("missing"))
        # (0.118d) the list tells what lies in the workshop as missing till the last look: the War-hold's battle axe of 27 Dec was told
        # as a mood that failed. An artifact more than when the mood came: done
        if failed and not m and old.get("made") is not None:
            if made is not None and made > old["made"]:
                failed = False
            elif now - old.get("gone", now) < MOOD_GRACE:
                book.setdefault("moods_gone", {})[uid] = {**old, "gone": old.get("gone", now)}
                continue
        end = old.get("gone", now)
        row = {"kind": "mood_end", "name": old.get("name"), "failed": failed, "days": max(0, end - _num(old.get("at", end))) // TICKS_PER_DAY}
        if failed:
            row["missing"] = old.get("missing") or (["a workshop it could claim"] if not old.get("shop") else ["nothing named"])
        out.append(row)
    return out


def patients(s: dict, book: dict, now: int) -> list[dict]:
    """The patients who can't get up: is their thirst falling? A drink given is a lower number, not a job counted."""
    sec = _sec(s, "thirst")
    if not isinstance(sec.get("list"), list):
        return []
    was, is_, out = _d(book.get("thirst")), {}, []
    for r in _l(sec["list"]):
        if not isinstance(r, dict) or r.get("can_stand") is not False or r.get("insane"):
            continue
        uid, t = str(r.get("id")), _num(r.get("timer"))
        if t is None:
            continue
        old = _d(was.get(uid))
        if not old or t < (_num(old.get("top")) or 0) - 500:
            if old.get("n"):
                out.append({"kind": "patient", "name": r.get("name"), "drank": True, "thirst_before": old["top"], "thirst": t, "asked": old["n"]})
            old = {"at": now, "from": t, "n": 0}
        is_[uid] = dict(old, top=t, name=str(r.get("name") or uid)[:60])
    book["thirst"] = is_
    return out


def patient_note(s, ctx, proposals, notes) -> None:
    if not _on(ctx, "health_moods_on"):
        return
    for r in _d(_book(ctx.memory).get("thirst")).values():
        r = _d(r)
        if (_num(r.get("n")) or 0) >= 2 and r.get("top", 0) - r.get("from", 0) >= 3 * TICKS_PER_DAY:
            notes.append(f"{r.get('name')} lies helpless and has not drunk: thirst {r.get('from')} to {r.get('top')} though water was "
                         f"asked for {r['n']} times")


# --- 2.9 the wounded ---------------------------------------------------------------------------

OF_WOUND = ("BLEED", "SUFFOCATE", "INFECTION", "THIRST", "HUNGER", "NONE")      # DF's causes that care could have to do with


def _hours(r: dict) -> int:
    """From the first look that saw him hurt to his death, or to the last look that saw him alive."""
    return max(_num(r.get("hours")) or 0, _num(r.get("lived")) or 0)


def lost_why(r: dict) -> str | None:
    """(0.112) Why care came too late for this one of `wounded.lost`, or None: dead within a day of his wound (12 of the 14
    of the night of 24 Dec that bled or choked: hours after the bird struck), which no hospital would have mended.
    (0.118s) Nor who was struck down, drowned or crushed weeks after it. The last look may be days before the death: `lived`."""
    if r.get("cause") and r["cause"] not in OF_WOUND:
        return None
    if (_num(r.get("thirst")) or 0) >= 50000 or (_num(r.get("hunger")) or 0) >= 75000:
        return ("thirst" if (_num(r.get("thirst")) or 0) >= 50000 else "hunger") + (" in a hospital bed" if r.get("bed") else ", never in a bed")
    if _hours(r) < 24:
        return None
    need = str(r.get("need") or "").replace("_", " ")
    what = f"still waiting for {need}" if need else "nothing asked for him"
    job = "" if not r.get("job") else ", a dwarf on the way" if r.get("taken") else ", the job stood and nobody took it"
    return ("" if r.get("bed") else "never in a bed, ") + what + job


FATAL = {"STRUCK_DOWN": "struck down", "SHOT": "shot", "BLEED": "bled to death", "SUFFOCATE": "choked"}


def fate(r: dict) -> str | None:
    """(0.118q) How one of `wounded.lost` ended: "care" (came too late), "fight" (struck down or shot, or dead with his slayer still
    standing, within two hours of the first look), "wound" (of the wound, within a day), "other" (drowned, crushed...); None: an older
    bridge, nobody can tell.
    134249: of eleven, eight in the fight, three of the wound, none for want of care."""
    if lost_why(r):
        return "care"
    if not r.get("cause"):
        return None
    return "fight" if r["cause"] in ("STRUCK_DOWN", "SHOT") or r.get("foe") and (_num(r.get("lived")) or 0) <= 2 else \
        "wound" if r["cause"] in OF_WOUND else "other"


def fate_words(r: dict) -> str:
    n = _num(r.get("lived"))
    n = (_num(r.get("hours")) or 0) if n is None else n
    how = FATAL.get(r.get("cause"), str(r.get("cause") or "died").lower().replace("_", " "))
    return (how + (" by an enemy" if r.get("cause") in ("STRUCK_DOWN", "SHOT") else " in the fight" if fate(r) == "fight" else "") + f" {n} hour{'' if n == 1 else 's'} after he was first seen hurt"
            + (", in a hospital bed" if r.get("bed") else "") + (", out of the shelter" if r.get("out") else "")
            + (f", a treatment asked only {r['asked']} hours after" if (_num(r.get("asked")) or 0) > 2 else ""))


def fates_line(w: dict, now: int) -> str | None:
    n = {}
    for r in _l(w.get("lost")):
        if isinstance(r, dict) and 0 <= now - (_num(r.get("at")) or 0) < 28 * TICKS_PER_DAY:
            n[fate(r)] = n.get(fate(r), 0) + 1
    said = [f"{n[k]} {words}" for k, words in (("fight", "killed in the fight"), ("wound", "died of the wound within a day"), ("care", "for want of care"), ("other", "of something else")) if n.get(k)]
    return f"the wounded lost in four weeks: {', '.join(said)}" if said and any(k in n for k in ("fight", "wound", "other")) else None


def carry_words(r: dict) -> str:
    """(0.118) Three jobs to carry him and still not in a bed: let go again each time, or never taken?"""
    if r.get("job") == "RecoverWounded" and not r.get("taken"):          # (0.118q) why nobody comes
        if r.get("reach") == 0:
            return ", nobody who carries can walk to him"
        if r.get("out"):
            return ", he lies out of the shelter the alarm keeps the carriers in" + (f" ({r['reach']} can walk to him)" if _num(r.get("reach")) else "")
    n = _num(r.get("carries")) or 0
    return "" if n < 3 else f", {n} jobs to carry him so far, " + ("each let go again" if r.get("carrier") else "none seen taken")


def wounded_rule(s, ctx, proposals, notes) -> None:
    w = _sec(s, "wounded")
    if not w or not _on(ctx, "health_wounded_on"):
        return
    n = _num(w.get("first")) or 0
    if n:
        proposals.append(Proposal("wounded_first", {"type": "wounded_first"},
                                  f"{n} job(s) carry in, tend or water a bleeding, fallen or parched dwarf: before the fort's other work, the emptiest "
                                  "of blood first", 1))
    if _num(w.get("waiting")):
        who = ", ".join(f"{r.get('name')} ({r.get('hours')} hours{', bleeding, ' + str(r.get('blood')) + '% of the blood left' if r.get('bleeding') else ''}{carry_words(r)})"
                        for r in _l(w.get("list"))[:3] if isinstance(r, dict))
        notes.append(f"{w['waiting']} wounded out of a hospital bed: {who}"
                     + (f"; so far {w['n']} waited {w.get('mean_hours')} hours on average, {w.get('worst_hours')} at worst" if w.get("n") else ""))
    line = fates_line(w, ctx.now)
    if line:
        notes.append(line)
    lost = [(r, lost_why(r)) for r in _l(w.get("lost")) if isinstance(r, dict) and 0 <= ctx.now - (_num(r.get("at")) or 0) < 28 * TICKS_PER_DAY]
    late = [f"{r.get('name')} ({_hours(r)} hours after the wound: {why})" for r, why in lost if why]
    if late:
        notes.append(f"died for want of care: {'; '.join(late[-3:])}")


# --- 6.1 the care judged -------------------------------------------------------------------------

def care_filter(s, ctx, proposals, notes) -> None:
    import planner_people_effect as PE
    PE.plain(s, ctx.cfg, proposals, notes)
    if not _on(ctx, "health_care_on"):
        return
    import planner_care_effect as CE
    book, keep = _d(_book(ctx.memory).get("care")), []
    for p in proposals:
        why = CE.held(book, p, ctx.now)
        if not why:
            keep.append(p)
            continue
        less = CE.without_friends(s, _d(p.action)) if p.rule == "recreation" else None
        if less is not None:                      # (0.116) the lonely's places rest, not the cure of the miserable nor the soldiers'
            p.action = less
            notes.append(f"the recreation burrow without places for the lonely: {why}")
            keep.append(p)
            continue
        notes.append(f"{p.rule} left out: {why}")
        if _d(p.action).get("type") == "recreation" and _num(_d(_d(s.get("society")).get("recreation")).get("members")):
            keep.append(Proposal("recreation", {"type": "recreation", "release": True, "max": 1, "days": p.action.get("days")},
                                 "the recreation burrow rests: everyone in it back to the fort", 4))
    proposals[:] = keep


# --- 6.2 who is off duty ---------------------------------------------------------------------------

def _floor_now(s, ctx) -> int:
    """(0.111) The soldiers a real threat on the map asks for (0: none is there)."""
    from planner_defence_floor import defence_floor
    try:
        f = defence_floor(s, ctx.memory, ctx.cfg, ctx.citizens)
    except Exception:  # noqa: BLE001  (never stops the cycle)
        return 0
    return int(f.get("soldiers") or 0) if ctx.cfg.get("gear_life_rest_on") and float(f.get("real") or 0) > 0 else 0


def duty_filter(s, ctx, proposals, notes) -> None:
    if not _on(ctx, "health_soldiers_on"):
        return
    from planner_core import reachable_threats
    import planner_off_duty as OD
    OD.settle(s, ctx.cfg, proposals, notes, bool(s.get("civ_alert") or reachable_threats(s, ctx.traits, ctx.cfg)),
              ctx.citizens < ctx.cfg["train_min_citizens"] or (_num(ctx.traits.get("militarism")) or 0) <= -50, _floor_now(s, ctx))


# --- (0.111, 10.1) the few unhappy for years ------------------------------------------------------------

def minds_turn_rule(s, ctx, proposals, notes) -> None:
    import planner_stress_years as SY
    SY.turn(s, ctx.memory, ctx.cfg, ctx.now, proposals)
    import planner_minds_pick
    planner_minds_pick.pick(s, ctx.memory, ctx.cfg, ctx.now, proposals)
    from planner_people_effect import words as cures
    from planner_minds_moves import words as causes
    import planner_children as PC
    PC.rule(s, ctx, proposals, notes)
    for w in (SY.coming(s, ctx.cfg), cures(ctx.memory), causes(ctx.memory, ctx.cfg), PC.words(s, ctx.cfg)):
        if w:
            notes.append(w)


# --- every cycle -----------------------------------------------------------------------------------

def note_cycle(s, memory, cfg) -> list:
    import planner_care_effect as CE
    book, now = _book(memory), abs_tick(s)
    lines, notes = [], []
    b = _sec(s, "bodies")
    if b and _l(b.get("dumps")) and not dumps_reached(b):
        if not isinstance(book.get("no_dump"), int) or book["no_dump"] > now:
            book["no_dump"] = now
    else:
        book.pop("no_dump", None)
    import planner_infection
    planner_infection.note(s, memory, cfg, now)
    if health_on(cfg, "health_moods_on"):
        for r in mood_ends(s, book, now):
            lines.append(r)
            if r["failed"]:
                notes.append(f"the strange mood of {r['name']} failed after {r['days']} days: it lacked {', '.join(r['missing'])}")
        lines += patients(s, book, now)
    import planner_people_effect as PE
    lines += PE.note(s, memory, cfg, now)
    PE.names(s, memory)
    if isinstance(getattr(memory, "ext", None), dict):
        import planner_minds_pick as MP
        lines += MP.journal(s, memory)
    import planner_minds_moves as MM
    moves = MM.note(s, memory, cfg)
    import planner_minds_worn
    planner_minds_worn.note(s, memory, cfg)
    if health_on(cfg, "health_care_on"):
        for r in CE.judge(book.setdefault("care", {}), s, now):
            lines.append(r)
            notes.append(f"care judged: {r['what'].replace('_', ' ')} {r['verdict']}: {r['need']} badly missed by {r['before']}% of the "
                         f"{'citizens' if r['whom'] == 'all' else r['whom']} before, {r['after']}% after {r['days']} days")
    if lines:
        book["say"] = (_l(book.get("say")) + lines)[-20:]
    if moves:
        book["say"] = _l(book.get("say")) + moves            # (seven a week at most: never at the cost of the other lines)
    return notes


def journal(s, memory) -> list:
    return _book(memory).pop("say", None) or []


def record(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    if a.get("dry_run") or r.get("ok") is not True:
        return
    book = _book(memory)
    import planner_stress_years
    planner_stress_years.record(a, memory, now)
    import planner_people_effect
    planner_people_effect.record(a, r, memory, now)
    import planner_minds_worn
    planner_minds_worn.record(a, memory, now)
    import planner_minds_pick
    planner_minds_pick.record(a, memory, now)
    if a.get("type") in ("thirst_patient", "patient_water", "held_thirst", "wounded_first"):
        # the bridge's own list where it answers with one: whoever it passed by got nothing
        # (0.118s) wounded_first puts a standing water job first: asked for as well (Udil, Monastery: four times, thirst still rising)
        rows = [_d(u).get("id") for u in _l(r.get("units")) if _d(u).get("what") == "water"] if a["type"] == "wounded_first" else \
            [_d(u).get("id") for u in _l(r.get("units")) if _d(u).get("watered")] if a["type"] in ("patient_water", "held_thirst") and "units" in r else \
            [a.get("unit_id"), a.get("unit")] + _l(a.get("units"))
        for uid in {str(i) for i in rows if i is not None}:
            if uid in _d(book.get("thirst")):
                book["thirst"][uid]["n"] = (_num(book["thirst"][uid].get("n")) or 0) + 1
    if isinstance(book.get("care"), dict):
        import planner_care_effect as CE
        CE.opened(book["care"], a, now, r.get("_rule"), r)


def off(s, ctx, proposals, notes) -> None:
    """health_on False: the bridge as before too."""
    if _sec(s, "bodies").get("on") is True:
        proposals.append(Proposal("bodies_mode", {"type": "bodies_mode", "on": False}, "the bodies rule is switched off (health_on)", 5))
    k = _sec(s, "mood_keep")
    if _num(k.get("silk")) or _num(k.get("glass")) or _num(k.get("far")):
        proposals.append(Proposal("mood_keep", {"type": "mood_keep", "release": True}, "what was put by for moods let go (health_on)", 5))
    import planner_children
    planner_children.off(s, proposals)
    import planner_minds_pick
    planner_minds_pick.pick(s, ctx.memory, ctx.cfg, ctx.now, proposals)          # (switched off: whoever mends in the crew goes home)


FEATURE = {
    "name": "health",
    "config": CONFIG,
    "rules": [("safety", wounded_rule), ("needs", bodies_rule), ("needs", mood_keep_rule), ("needs", patient_note), ("needs", shells_rule), ("needs", minds_turn_rule),
              ("filter", care_filter), ("filter", duty_filter)],
    "classes": {k: "survival" for k in ("bodies_clear", "bodies_mode", "bodies_dump", "wounded_first", "mood_keep", "mood_shells", "minds_turn", "minds_pick", "child_chores")},
    "sections": {"bodies": {}, "wounded": {}, "mood_keep": {}, "minds_why": {}, "minds_moves": {}, "children": {}},
    "words": {"bodies_clear": "the dead and what rots indoors taken away", "bodies_mode": "the look after the dead lying about",
              "wounded_first": "the bleeding carried in and tended first", "mood_keep": "silk and glass put by for a strange mood",
              "child_chores": "the children's chores"},
    "themes": {"bodies_clear": "clear what rots indoors", "bodies_mode": "clear what rots indoors", "bodies_dump": "clear what rots indoors",
               "wounded_first": "care for the wounded", "mood_keep": "materials for a strange mood", "mood_shells": "materials for a strange mood",
               "minds_turn": "time off for the unhappiest", "minds_pick": "digging for the unhappiest", "child_chores": "care for the children"},
    "emergency": ["wounded_first"],
    "limit_exempt": ["wounded_first", "bodies_mode", "mood_keep", "child_chores"],
    "note_cycle": note_cycle,
    "record": record,
    "journal": journal,
    "off": off,
}
