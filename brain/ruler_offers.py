"""Two more kinds on the ruler's menu, of what the forts have been seen to finish by themselves (0.110, package 8.6).

    kinds(cfg)                          the kinds this file adds: () when switched off
    missions(s, memory, cfg, n)         the menu's row: one trip more brought home, to a far place or for a lost artifact
    landmark(s, memory, cfg, n, now)    ruler_works' row: a hall of the drawing library, one level deep
    missions_home / landmarks_built     their measures
    over(memory, cfg)                   the settings of this one plan while such a lease is open
    record(action, reply, memory)       a mission of the sort he chose went out: a step of his
    great_hall(s, memory, cfg, n)       (0.111) the dining row's place taken by the plan's own great hall, or None

Seen in games: the night of 24 Dec brought 20, 18, 17 and 15 missions home in the forts A, B, C and F (six years each), and
a landmark one level deep was built in A, B and C in 77 to 149 days; the two-level tombs three times on 0.115 and 0.116
(26 Dec, one save, about 110 days). Not seen finished in time, so not offered here: the other halls of two levels or more (A and B:
the lower hall 0 of 247 tiles in 337 days), a hall of mist, a petition's guildhall (107 asked, all answered no). They come here
when a game has shown them.

A mission goes as the fort's own rule sends it, with all its checks: whom, when, how many stay home. The ruler's word only
says which sort comes first when there are several, a rescue always before it, and never one that can start a war.

(0.118) All 76 trips home in the journals up to 26 Dec were raids and pillages, the fort's own war: they counted for a lease of his
too, two in some 230 days. Only his two sorts count now (memory.missions_seen["home_by"]), and without a place to go the row is not there.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["CONFIG", "KINDS", "GOALS", "kinds", "missions", "landmark", "missions_home", "landmarks_built", "halls", "over", "record",
           "mission_first"]

CONFIG = {"ruler_menu_on": True,        # 8.6, the master: off, 0.109's menu
          "ruler_great_hall_on": True}  # (0.111) the great hall instead of one more dining hall, where the plan keeps its place
GREAT = "great hall"
DEEP = ("necropolis",)                  # drawings of more than one level that the forts have finished
GREAT_STONE = 120                       # twice a dining hall's stone (docs/ruler-catalog.md: 60)
KINDS = ("landmark", "missions")
GOALS = {"recover_artifact": "artifacts", "explore": "far places"}     # DF's goals that start no war, a rescue apart -> his word
MORE = 1                                # one such errand a season at most, and a place explored rests ten years


def on(cfg) -> bool:
    return _d(cfg).get("ruler_menu_on", True) is True


def kinds(cfg) -> tuple:
    return KINDS if on(cfg) else ()


# --- missions -----------------------------------------------------------------------------

def missions_home(_s, memory):
    """The trips of his two sorts that came home. None: no trip at all has been followed home yet."""
    seen = _d(getattr(memory, "missions_seen", None))
    back, by = seen.get("missions_back"), _d(seen.get("home_by"))
    if type(back) is not int or back < 0:
        return None
    return sum(n for g in GOALS if type(n := by.get(g)) is int and n > 0)


def missions(s, memory, cfg, n) -> dict | None:
    """None where the fort sends none by itself: switched off, or never yet one home (then nobody knows that it works here)."""
    from planner_core import player_rules
    from planner_missions_base import allowed_goals
    home, rules = missions_home(s, memory), player_rules(s)
    if not on(cfg) or home is None or not memory.missions_seen["missions_back"] or rules.get("send_missions") is not True:
        return None
    allowed = [g for g in GOALS if g in allowed_goals(s)]
    if not allowed:
        return None
    # (0.117) where the rule itself looks: a site to explore stands on its own list, never among the game's targets
    from planner_errands import explore_targets, passed_over
    # (0.118) and by the rule's own word on each: explored already, too soon after the last errand, held by a people at peace
    there = {t["goal"] for t in [t for t in _l(_d(s.get("missions")).get("targets")) if _d(t).get("goal") in GOALS]
             + explore_targets(s, memory, cfg) if not passed_over(s, t, memory, cfg)}
    sorts = [GOALS[g] for g in allowed if g in there]
    if not sorts:
        return None
    lost = "recover_artifact" in there
    return {"now": home, "target": home + MORE, "params": {"first": sorts},
            "why": "an artifact of ours is known to be abroad" if lost else "a place no raid can go to waits to be explored"}


def mission_first(cfg) -> str | None:
    """The goal the open lease wants first (planner_missions.mission_target)."""
    g = _d(cfg).get("ruler_mission_first")
    return g if g in GOALS else None


# --- a landmark -----------------------------------------------------------------------------

def landmarks_built(_s, memory):
    from planner_design import landmarks_of
    atlas = getattr(memory, "atlas", None)
    if atlas is not None and not isinstance(atlas, dict):
        return None
    lm = _d(landmarks_of(memory))
    stand = {(_d(e).get("kind"), _d(e).get("for")) for e in _l(lm.get("list")) if _d(e).get("status") == "built"}
    return len(stand | {(k[0], k[1]) for k in _l(lm.get("built_keys")) if isinstance(k, list) and len(k) == 2})


def halls(memory) -> list[str]:
    """The library's halls in the rock that this fort has not tried: one level deep, or DEEP."""
    from planner_design import _env, landmarks_of, library
    lm = _d(landmarks_of(memory))
    had = {_d(e).get("kind") for e in _l(lm.get("list"))} | {k[0] for k in _l(lm.get("built_keys")) if isinstance(k, list) and k}
    out = []
    for kind, bp in sorted(library().items(), key=lambda x: (_env(x[1], x[0])[0] * _env(x[1], x[0])[1], x[0])):
        w, h, levels, ground = _env(bp, kind)
        if (levels == 1 or kind in DEEP) and ground == "rock" and kind not in had:
            out.append(kind)
    return out


def landmark(s, memory, cfg, n, now) -> dict | None:
    from features.f_showpieces import hands
    from planner_core import _traits
    from planner_design import active_landmark, landmark_times
    from ruler_place import own_project
    left = halls(memory)
    have = landmarks_built(s, memory)
    errors = _d(s.get("_errors"))
    if not on(cfg) or not left or have is None or any(k in errors or "error" in _d(s.get(k)) for k in ("buildings", "projects")):
        return None
    # (0.118) what the landmarks' own rule would wait for once the lease is open; idle hands it does not ask of his
    waits = landmark_times(s, memory, _traits(s), cfg)
    return {"now": have, "target": have + 1, "params": {"hall": left[:4]},
            "why": f"{have or 'no'} landmark{'' if have == 1 else 's'} built; a hall drawn whole, with a name of its own",
            "block": ["a landmark is under way" if active_landmark(memory) else "",
                      "the ruler's last building work is not finished" if own_project(s) else "",
                      waits if waits and waits != "no hands to spare" else "",
                      "" if hands(s, cfg) else "too few workers or miners, or they have enough to dig"]}


# --- the great hall (0.111) ------------------------------------------------------------------

def great_hall(s, memory, cfg, n) -> dict | None:
    """{"title", "params", "why"} when the plan keeps a place for its great hall and the fort can dig it now. No row of its own
    (the page would grow): it stands where the ordinary dining hall stood. None was ever begun by the rules, which ask for
    idle hands and a taste for looks first; the level itself is a dining hall like the 87 the forts finished, dressed
    as a set piece, so its sizes stay theirs. The game finds no site for it: an ordinary hall is begun (_note_great)."""
    from masterplan import open_slot
    from planner_core import PLANNER_CONFIG
    if not on(cfg) or _d(cfg).get("ruler_great_hall_on", True) is not True or memory is None or _refused_great(memory):
        return None
    from features.f_showpieces import hands
    zones, stocks = _d(_d(s.get("buildings")).get("zones")), _d(s.get("stocks"))
    stone = sum(v for k in ("boulders", "blocks") if type(v := stocks.get(k)) in (int, float))
    # (0.118) hands as a landmark's: four idle ones stood about in 7 of 99 calm reports, and the 33 dining halls finished asked for none
    if n < PLANNER_CONFIG["great_hall_min_citizens"] or not zones.get("DiningHall") or not open_slot(memory, GREAT) \
            or stone < GREAT_STONE or not hands(s, cfg):
        return None
    return {"title": "The great hall", "params": {"tables": [30, 20, 40], "hall": [GREAT]},
            "why": f"the plan keeps a place for it; {n} dwarves"}


def _slot_book(memory) -> dict:
    from ruler_place import side
    return side(memory)


def _refused_great(memory) -> bool:
    return _d(_d(_d(getattr(memory, "ext", None)).get("ruler_slot"))).get("no_great") is True


def _note_great(a, r, memory) -> None:
    """Its start refused for good (no site; not a danger that passes): the lease goes on as an ordinary dining hall."""
    if a.get("ruler") is True and a.get("set_piece") == GREAT and not a.get("dry_run") and r.get("ok") is False and not r.get("waiting"):
        _slot_book(memory)["no_great"] = True


# --- the leases -------------------------------------------------------------------------------

def _lease(memory, kind) -> dict | None:
    book = _d(_d(getattr(memory, "ext", None)).get("ruler"))
    return next((e for e in _l(book.get("leases")) if isinstance(e, dict) and e.get("kind") == kind and e.get("state") == "open"), None)


def _goal(e) -> str | None:
    word = _d(_d(e).get("params")).get("first")
    return next((g for g, w in GOALS.items() if w == word), None)


def over(memory, cfg) -> dict:
    """{} without such a lease, with the ruler off, or switched off."""
    c = _d(cfg)
    if not on(c) or c.get("ruler_mode") not in ("scripted", "frozen", "live") or c.get("ruler_on", True) is False:
        return {}
    g = _goal(_lease(memory, "missions"))
    return {"ruler_mission_first": g} if g else {}


def record(action, reply, memory) -> None:
    """His step is the mission of his own choosing; another sort that went out is the everyday rules' work."""
    _note_great(_d(action), _d(reply), memory)
    a, e = _d(action), _lease(memory, "missions")
    if e is not None and a.get("type") == "send_mission" and a.get("goal") == _goal(e) and _d(reply).get("ok") is True and not a.get("dry_run"):
        e["did"] = (e["did"] if type(e.get("did")) is int else 0) + 1
