"""The ruler's own building place and own action slot, the planner's side (0.109).

A lease never takes one of the fort's two building places nor one of a cycle's action
slots: with those, a push crowded survival and defence steps out (docs/ruler-catalog.md).
So everything here comes AFTER the fort: select() looks at the lease's steps when all of the
fort's have been through (split), lets ONE of them go beside the cycle's own limit (full),
and the bridge keeps one building place beside the fort's (lua/ai-builder-ruler.lua).

Rule names: "ruler" is a step of a lease, a stance or a decree; "ruler_step" is a step of the
project the lease has under way (dug first, furnished, finished...), which the fort's own
building rule asks for and which would cost the fort a slot and its "project" rule's turn.

Nothing here runs while ruler_mode is "off". Never in danger; what can't be read is danger.
"""

from __future__ import annotations

import json

from digest import _d, _l

__all__ = ["RULER_SLOT_CONFIG", "RULE", "STEP", "RULES", "MODES", "TYPES", "on", "danger", "split", "full", "took", "own_project", "waiting_tiles", "side"]

RULE, STEP, BACK = "ruler", "ruler_step", "ruler_hurry"      # (0.109.5) BACK: his level put back to being dug last, no cooldown
RULES = (RULE, STEP, BACK)
MODES = ("scripted", "frozen", "live")
# what a lease, a stance's slot or a decree may ask for: work, never a gate, a squad or an alarm
TYPES = frozenset({"start_project", "work_order", "give_room", "engrave_memorials", "place_slabs", "polish_room",
                   "furnish_liked", "name_hall", "name_squad", "renewal_begin", "place_in_zone",
                   "stance_bench"})
# the steps of a project under way that go with it
STEP_TYPES = frozenset({"furnish_project", "finish_project", "engrave_project", "cancel_project", "park_project",
                        "prioritize_dig", "unmark_project_dig", "free_dig_jobs"})
# the config defaults of this file (ruler_facts.RULER_CONFIG is the whole; f_ruler merges it)
RULER_SLOT_CONFIG = {
    "ruler_mode": "off",             # off | scripted | frozen | live
    "ruler_backlog_own_on": True,    # (0.109.4) its tiles still to dig don't count when the fort asks if its miners have enough
    "ruler_place_on": True,          # one building place beside the fort's
    "ruler_slot_on": True,           # one action slot beside the cycle's
    "ruler_same_danger_on": True,    # the lease waits while the game's side would refuse its start for danger
    "ruler_shut_danger_on": True,    # (0.109.5) what the fort has shut away, and a cursed dwarf still in his own form, stop no work of his
    "ruler_dig_keep_on": True,       # miners kept for the lease's level while the fort has no digging of its own
    "ruler_hurry_on": True,          # (0.109.5) his level of a kind the fort needs now is dug at the fort's own priority (ruler_hurry)
    "ruler_cooldown_ticks": 1200,    # between two of the ruler's own steps (select reads it by the rule's name)
}
RULER_DIG_RAISED = 4            # DF's ordinary digging priority: a ruler's dig left lying is raised this far, no further
LIMIT_WORDS = "action limit for this cycle reached"


def on(cfg) -> bool:
    return _d(cfg).get("ruler_mode") in MODES


def _on(cfg, key: str) -> bool:
    return on(cfg) and _d(cfg).get(key, True) is True


def side(memory) -> dict:
    """The slot's own small book, memory.ext["ruler_slot"]: {"rest", "starts", "low", "haul"}."""
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    b = memory.ext.get("ruler_slot")
    if not isinstance(b, dict):
        b = memory.ext["ruler_slot"] = {}
    return b


def _same_danger() -> bool:
    from planner_config import PLANNER_CONFIG
    return PLANNER_CONFIG.get("ruler_same_danger_on", True) is True


def _shut_away(s: dict) -> dict:
    """(0.109.5) The report without what the fort itself holds for no danger, by its own measures: a changed
    were sealed in its cell (loose_berserk: no squad goes, no alarm sounds) and a great beast behind the
    cavern seal, farther from every dwarf than the alarm for one that breaks doors asks (named by the game's
    side, lua ruler_below, and looked at again in this report's own row). The bench, 24 Dec: a library's
    lease paused 8 times in 70 days for these two alone."""
    from planner_config import PLANNER_CONFIG
    from planner_military_weres import loose_berserk
    o, h = _d(s.get("others_on_map")), s.get("hazards")
    below = {i for i in _l(_d(s.get("projects")).get("ruler_below")) if type(i) is int}
    near = PLANNER_CONFIG.get("seal_destroyer_alarm_tiles", 40)

    def shut(t):
        far = _d(t).get("distance_to_nearest_dwarf")
        return (type(far) in (int, float) and far > near and t.get("id") in below and not t.get("invader")
                and t.get("can_reach_dwarves") is not True and str(t.get("layer")).startswith("Cavern"))
    s = dict(s)
    if below and isinstance(o.get("threats"), list):
        s["others_on_map"] = dict(o, threats=[t for t in o["threats"] if not shut(t)])
    if isinstance(h, dict) and isinstance(h.get("berserk"), list):
        s["hazards"] = dict(h, berserk=loose_berserk(s))
    return s


def danger(state, memory=None) -> str:
    """Why the ruler rests now ("" in a calm fort). The same strict reading as the game's fast speed:
    a threat about, the alarm, a siege, the gates shut, or a section that could not be read."""
    try:
        import game_speed
        from digest import normalize
        from planner_config import PLANNER_CONFIG
        s = normalize(state)
        shut = PLANNER_CONFIG.get("ruler_shut_danger_on", True) is True
        if shut:
            s = _shut_away(s)
        why = game_speed.danger(s, memory)
        if shut and why == game_speed.NEAR_CHANGE:       # (changed and loose he is a danger; the game's side says the same)
            why = game_speed._leased(s)
        if why:
            return why
        if _d(getattr(memory, "crisis", None)).get("why"):
            return "the fort is in crisis"
        from planner_recovery import in_recovery
        if in_recovery(memory):
            return "the fort is recovering from a collapse"
        # (0.109.3) the game's side refuses a start by its own reading (lua ruler_danger): with only this
        # side calm the lease stayed open, was refused 20 times and ended "missed", its row locked for 60 days
        why = _d(_d(state).get("projects")).get("ruler_danger")
        if why and _same_danger():
            return f"the game's side: {why}"
        return ""
    except Exception as e:  # noqa: BLE001  (not judged is not calm)
        return f"the danger could not be judged ({type(e).__name__})"


def own_project(state) -> dict | None:
    """The report's unfinished project in the ruler's place."""
    for p in _l(_d(_d(state).get("projects")).get("open")):
        if isinstance(p, dict) and p.get("ruler") is True:
            return p
    return None


def own_ids(state) -> set:
    """The ids of the ruler's unfinished projects: a landmark's levels are a project each."""
    return {p["id"] for p in _l(_d(_d(state).get("projects")).get("open"))
            if isinstance(p, dict) and p.get("ruler") is True and type(p.get("id")) is int}


def waiting_tiles(state, cfg) -> int:
    """The ruler's tiles still to dig: they wait for the fort's, so the fort never waits for them. None with the
    ruler off: a level left from his time is then counted as before."""
    if not _on(cfg, "ruler_backlog_own_on"):
        return 0
    n = 0
    for p in _l(_d(_d(state).get("projects")).get("open")):
        if isinstance(p, dict) and p.get("ruler") is True and p.get("phase") == "dig":
            d = {k: v if type(v) is int and v > 0 else 0 for k, v in _d(p.get("dig")).items()}
            n += max(0, d.get("total", 0) - d.get("dug", 0) - d.get("stuck", 0) - d.get("marked", 0))
    return n


def _readable(state) -> bool:
    pr = _d(state).get("projects")
    return (isinstance(pr, dict) and "error" not in pr and isinstance(pr.get("open"), list)
            and "projects" not in _d(state.get("_errors")))


def _refused(p, state, cfg, why_danger: str) -> str:
    a = _d(p.action)
    off = a.get("type") == "cancel_work_order" and a.get("stance") and a.get("ruler") is True      # (0.110: an order of his own, back)
    if a.get("type") not in TYPES and not off or a.get("urgent") or a.get("need") or a.get("mood"):
        return "not a step of the ruler's"
    if not _on(cfg, "ruler_slot_on"):
        return "the ruler's own action slot is off"
    if why_danger:
        return f"the ruler rests: {why_danger}"
    if a["type"] == "start_project":
        if a.get("ruler") is not True or not _on(cfg, "ruler_place_on"):
            return "the ruler's own building place is off"
        if not _readable(state):
            return "the building projects could not be read"
        q = own_project(state)
        if q:
            return f"the ruler's building place is taken (project {q.get('id')})"
    return ""


MOURNS = "the fort mourns its dead"
NEW_WORK = ("furnish_project", "engrave_project", "prioritize_dig")     # (finishing, calling off, setting aside go on)


def _mourns(memory, cfg) -> bool:
    """(0.110) His dead count holds the level he has begun too, not only his next step."""
    from ruler_honest import grief, honest
    return honest(cfg) and bool(grief(memory))


def _needed(a: dict, memory) -> bool:
    """A level put back to being dug last, or one the fort itself needs now (ruler_hurry), is no work of his alone."""
    b = _d(side(memory).get("hurry"))
    return a.get("lower") is True or bool(b.get("want")) and b.get("id") == a.get("project_id")


def split(proposals: list, state: dict, memory, cfg: dict, held: list) -> tuple[list, list]:
    """(the fort's proposals, the ruler's steps to look at after them). Steps that may not go are
    said in `held`. Whatever fails here, the fort's own proposals come back whole."""
    try:
        mine = [p for p in proposals if p.rule == RULE]
        fort = [p for p in proposals if p.rule != RULE]
    except Exception:  # noqa: BLE001
        return proposals, []
    try:
        if not on(cfg):
            held += [f"{RULE}: the ruler is off" for _ in mine]
            return fort, []
        ids = own_ids(state)
        steps, mourns, peril = [], _mourns(memory, cfg), None
        if ids and _on(cfg, "ruler_slot_on"):
            from planner_core import Proposal
            for p in list(fort):
                a = _d(p.action)
                if a.get("type") in STEP_TYPES and a.get("project_id") in ids:
                    fort.remove(p)
                    if mourns and a["type"] in NEW_WORK and not _needed(a, memory):
                        held.append(f"{STEP}: the ruler's work rests: {MOURNS}")
                        continue
                    # (0.117) his lease rests in danger, its level too: no goods carried, no engraver sent. (A dig left lying is
                    # still raised to DF's ordinary priority: behind the fort's own)
                    if a["type"] in NEW_WORK[:2] and not _needed(a, memory):
                        peril = danger(state, memory) if peril is None else peril
                        if peril:
                            held.append(f"{STEP}: the ruler's work rests: {peril}")
                            continue
                    if a["type"] == "prioritize_dig":
                        from ruler_hurry import step          # (0.109.5) at 2 while the fort itself needs it
                        a = step(a, memory, cfg)
                    if p.rule == BACK:
                        steps.append(p)
                        continue
                    steps.append(Proposal("ruler_step", a, str(p.reason).replace(
                        f"(priority {p.action.get('priority')})", f"(priority {a.get('priority')})"), p.priority))
        # (0.109 w3) the building steps of a great work a lease switched on (brain/ruler_works.py)
        import ruler_works
        works = [p for p in fort if ruler_works.mine(p, memory)] if _on(cfg, "ruler_slot_on") else []
        why = (danger(state, memory) or (MOURNS if mourns else "")) if works or mine else ""
        for p in works:
            fort.remove(p)
            if why:
                held.append(f"{p.rule}: the ruler's work rests: {why}")
            else:
                p.own_slot = True
                steps.append(p)
        if not mine:
            return fort, steps
        kept = []
        for p in mine:
            no = _refused(p, state, cfg, why)
            if no:
                held.append(f"{RULE}: {no}")
            else:
                kept.append(p)
        if kept and not why:
            book = side(memory)
            if book.pop("rest", None):               # one cycle of two at most
                held.append(f"{RULE}: its slot rests this cycle")
                kept = []
        return fort, steps + kept
    except Exception as e:  # noqa: BLE001
        held.append(f"{RULE}: its steps wait ({type(e).__name__}: {str(e)[:80]})")
        return fort, []


def _twin(a: dict, b: dict) -> bool:
    """Is b, already let go this cycle, the same work as a?"""
    if a.get("type") != b.get("type"):
        return False
    if a["type"] == "start_project":
        if a.get("kind") != b.get("kind"):
            return False
        return a.get("kind") != "workshops" or bool(set(_l(a.get("shops"))) & set(_l(b.get("shops"))))
    if a["type"] == "work_order":
        return a.get("recipe") == b.get("recipe")

    def bare(x):
        return json.dumps({k: v for k, v in x.items() if k != "ruler"}, sort_keys=True, default=str)
    return bare(a) == bare(b)


def full(p, allowed: list, held: list) -> str:
    """Why the lease's step does not go this cycle ("" when it goes, beside the cycle's limit)."""
    if p.rule in (STEP, BACK):
        return ""
    if getattr(p, "own_slot", False):
        return "the ruler's work has its step this cycle" if any(getattr(q, "own_slot", False) for q in allowed) else ""
    if any(q.rule == RULE for q in allowed):
        return "its one step this cycle is taken"
    if any(_twin(_d(p.action), _d(q.action)) for q in allowed):
        return "the fort does the same this cycle"
    rule = getattr(p, "copy_of", None)
    if rule and f"{rule}: {LIMIT_WORDS}" not in held:
        return f"the fort's own {rule} step waits for something else than a slot"
    return ""


def took(p, memory) -> None:
    if p.rule == RULE:
        side(memory)["rest"] = True
