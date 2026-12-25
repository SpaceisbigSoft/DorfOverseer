"""(G1, 2 Dec) The cavern way is never left on its door only.

Fort A, 2 Dec 08:51 (0.105.149): a forgotten beast (a building destroyer: it
breaks doors and hatches) came up the AI's cavern way and killed ~29 citizens
in 3 minutes. The way's last report: state "door_building", guard "door
only", its tunnel's drawbridge spot never built and linked; the seal said
"every door and hatch on the way down is locked already" and the planner's
reason "STILL OPEN: the cavern way ... only its door holds it". B (29 Nov,
21 dead to Crawledace) stood at "breach" on its door only.

A building destroyer smashes buildings (doors, hatches, floodgates, even a
drawbridge in some versions); it cannot break a construction or rock. So
(lua/ai-cavern-plug.lua):
  * a way opened into the cavern with no drawbridge built AND linked is
    walled shut (the PLUG: a constructed wall on a tunnel tile on the fort
    side of its door): `cavern_way_plug` (step plug), and while it stands the
    way counts closed: its gate opens for no job (silk, hunts wait);
  * a forgotten beast or a building destroyer on the map (or the seal on
    record not holding, or the seal's answer "NOT HELD" for the way):
    `cavern_way_plug_now`, an emergency (no action limit, no refusal or
    attempt back-off, never held by the strategist); it walls no surface way,
    so it never counts as "sealed in" (planner_never);
  * the drawbridge built and linked: the way's build step takes the plug
    down (and only then);
  * the breach (the last tile into the cavern) never before the drawbridge
    is built and linked (the bridge keeps it so; held here too).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import AGENDA_THEMES, PLANNER_CONFIG, Proposal, ask_player
from planner_core_base import emergency

__all__ = ["PLUG_CONFIG", "PLUG_RULE", "PLUG_NOW_RULE", "NOT_HELD", "plug_row", "plug_needed", "plugged",
           "plug_emergency", "plug_words", "plug_rule", "breach_held"]

PLUG_RULE = "cavern_way_plug"
PLUG_NOW_RULE = "cavern_way_plug_now"
NOT_HELD = "NOT HELD"            # the seal's words for a way that would not hold (lua/ai-cavern-plug.lua seal_plug)
PLUG_CONFIG = {
    "cavern_way_plug_cooldown_ticks": 300,
    "cavern_way_plug_now_cooldown_ticks": 25,   # an emergency: soon again if it didn't take
}
PLANNER_CONFIG.update({k: v for k, v in PLUG_CONFIG.items() if k not in PLANNER_CONFIG})
emergency(PLUG_NOW_RULE)
from planner_core import LIMIT_EXEMPT, STEER_PROTECTED  # noqa: E402
LIMIT_EXEMPT.add(PLUG_RULE)
STEER_PROTECTED.add(PLUG_RULE)
AGENDA_THEMES.update({PLUG_RULE: "a guarded way onto the cavern floor", PLUG_NOW_RULE: "the caverns sealed against a beast"})


def plug_row(w: dict) -> dict:
    """The section's plug ({x, y, z, elevation, state, needed}), {} from an older bridge."""
    return _d(_d(w).get("plug"))


def plugged(w: dict) -> bool:
    """The way walled shut by its plug while its drawbridge doesn't work."""
    p = plug_row(w)
    return p.get("state") == "built" and bool(p.get("needed"))


def plug_needed(w: dict) -> bool:
    """Opened into the cavern, no drawbridge built and linked, no plug yet."""
    p = plug_row(w)
    return bool(p.get("needed")) and p.get("state") == "none"


NOT_HELD_TICKS = 1200            # the seal's "NOT HELD" answer counts this long (a game day)


def _seal_not_held(s: dict, memory) -> bool:
    """The seal answered that the cavern way would not hold: a refusal on
    record, or (planner_cavern_seal.not_held_refused drops those) its tick kept."""
    for k, r in _d(getattr(memory, "refusals", None) if memory is not None else None).items():
        if isinstance(k, str) and k.startswith("seal_cavern:") and isinstance(r, dict) \
                and NOT_HELD in str(r.get("why") or ""):
            return True
    try:
        from planner_cavern_seal import seal_book
        from planner_core import abs_tick
        at, now = seal_book(memory).get("not_held"), abs_tick(s)
    except Exception:  # noqa: BLE001
        return False
    return isinstance(at, int) and isinstance(now, int) and 0 <= now - at < NOT_HELD_TICKS


def plug_emergency(s: dict, memory=None) -> str:
    """Why the plug can't wait ('' if it can): a forgotten beast or a building
    destroyer on the map, the seal on record not holding, or the seal's own
    answer that the cavern way would not hold."""
    try:
        import planner_cavern_seal as pcs
        great = pcs.great_on_map(s)
    except Exception:  # noqa: BLE001
        pcs, great = None, []
    for b in great:
        b = _d(b)
        return f"{b.get('name') or b.get('kind') or 'a great beast'} is on the map"
    for x in _l(_d(s.get("others_on_map")).get("threats")):
        if isinstance(x, dict) and x.get("destroyer") and not x.get("caged"):
            return f"{x.get('name') or 'a building destroyer'} breaks buildings and is on the map"
    if pcs is not None:
        held = pcs.seal_may_not_hold(_d(s.get("threats")))
        if held:
            return f"the seal may not hold against {held}"
    if _seal_not_held(s, memory):
        return "the seal said the cavern way would not hold"
    return ""


def plug_words(w: dict, why: str = "") -> str:
    """The journal's reason line for the plug."""
    p = plug_row(w)
    at = f"x{p.get('x')} y{p.get('y')} elevation {p.get('elevation')}"
    gu = _d(_d(w).get("bridge_given_up"))
    lack = ("its drawbridge was given up" if gu else
            "its drawbridge is not built and linked yet" if _d(w).get("bridge_id") else "it has no drawbridge yet")
    return (f"the cavern way has no working drawbridge ({lack}; its door alone does not hold a forgotten beast): "
            f"walled shut at {at} until it does" + (f" ({why}: at once)" if why else ""))


def breach_held(w: dict) -> bool:
    """(G1) The breach asked with the drawbridge not built and linked (a bridge
    spot on record, the new bridge's plug fields): held, never asked."""
    w = _d(w)
    return w.get("state") == "breach" and "breached" in w and bool(w.get("bridge")) \
        and w.get("bridge_linked") is not True


# (item16) the way's own steps under way (its build step answers "... is under way")
UNDER_WAY = ("digging", "lever_building", "hatch_building", "linking", "breaching", "door_building",
             "bridge_building", "bridge_lever_building", "bridge_linking")


def plug_rule(s: dict, cfg: dict, w: dict, proposals: list, notes: list, memory=None) -> bool:
    """The plug's proposal or note; True when the way's other rules wait
    (the plug goes first, or the way stands walled shut with nothing else to do)."""
    p = plug_row(w)
    if not p:
        return False                       # an older bridge: no plug step
    state = p.get("state")
    if p.get("needed") and p.get("error"):
        # (G1) loud: opened into the cavern on its door only, and the plug has nowhere to go
        ask_player(notes, f"the cavern way has no working drawbridge and {p.get('error')}: its door alone guards "
                          "the fort against the caverns (a forgotten beast breaks it); wall its tunnel by hand")
        return False
    if p.get("needed") and p.get("unreachable") and state in ("none", "planned"):
        ask_player(notes, f"the cavern way's plug at x{p.get('x')} y{p.get('y')} elevation {p.get('elevation')}: "
                          f"{p.get('unreachable')}; its door alone guards the fort against the caverns")
    if plug_needed(w):
        why = plug_emergency(s, memory)
        if not why and int(_d(w).get("beyond") or 0) > 0:
            notes.append(f"the cavern way has no working drawbridge: it is walled shut once "
                         f"{w.get('beyond_first') or 'the citizens'} beyond it come back")
            return False
        act = {"type": "cavern_way", "step": "plug"}
        if why:
            act["urgent"] = True
        if why:
            proposals.append(Proposal(PLUG_NOW_RULE, act, plug_words(w, why), 0))
        else:
            proposals.append(Proposal(PLUG_RULE, act, plug_words(w), 2))
        return True
    if state == "built" and p.get("needed") and int(_d(w).get("beyond") or 0) > 0:
        # (0.110 r2) somebody is walled out with no danger about: the bridge takes the wall down and opens for its builder
        from planner_cavern_way import way_danger
        from planner_cavern_ways import switched
        if switched(cfg, "caverns_open_on") and not plug_emergency(s, memory) and not way_danger(s, cfg, w, None)[0]:
            proposals.append(Proposal("cavern_way_build", {"type": "cavern_way", "step": "build"},
                                      f"{w.get('beyond_first') or 'a citizen'} is beyond the walled cavern way and no danger is "
                                      "about: its plug taken down to let them back", 1))
            return True
    if state == "planned" and p.get("needed"):
        notes.append(f"the cavern way's plug (a wall at x{p.get('x')} y{p.get('y')} elevation {p.get('elevation')}) "
                     "waits for its builders; the way stays shut meanwhile")
        return False
    if state == "removing" and w.get("gate") == "closed":
        from planner_cavern_way import way_danger
        from planner_cavern_ways import switched
        if switched(cfg, "caverns_open_on") and not plug_emergency(s, memory) and not way_danger(s, cfg, w, None)[0]:
            # (0.110 r2) its builder can't get to it behind the shut gate
            proposals.append(Proposal("cavern_way_build", {"type": "cavern_way", "step": "build"},
                                      "the cavern way's gate opened for the builder who takes its plug down", 4))
            return True
    if state == "removing" and w.get("gate") == "open":
        # (0.110 r3) its drawbridge down and its wall going: no other rule looked at the danger while it was taken away
        from planner_cavern_way import _way_conf, way_danger
        why, dist = way_danger(s, cfg, w, None)
        beyond, close = int(_d(w).get("beyond") or 0), int(_way_conf(cfg, "cavern_way_close_tiles"))
        if why and (not beyond or dist is not None and dist <= close):
            proposals.append(Proposal("cavern_way_shut", {"type": "cavern_way", "step": "shut", "shut": True, "why": why[:60]},
                                      f"the cavern way's gate, open to take its plug away: {why}"
                                      + (f" ({beyond} citizen(s) still beyond it)" if beyond else ""), 0))
            return True
    if state == "removing":
        notes.append("the cavern way's drawbridge works: its plug is being taken down")
        return True
    if state == "built" and not p.get("needed") and _d(w).get("state") in UNDER_WAY:
        # (item16) C 18:35-18:51: asked every cycle while the bridge answered "the way's door
        # building is under way" (its own step waits; the plug comes down once it is done)
        notes.append(f"the cavern way's drawbridge works: its plug comes down once the way's "
                     f"{str(_d(w).get('state')).replace('_', ' ')} is done")
        return True
    if state in ("built", "planned") and not p.get("needed"):
        proposals.append(Proposal("cavern_way_build", {"type": "cavern_way", "step": "build"},
                                  "the cavern way's drawbridge is built and linked: its plug (the wall at "
                                  f"x{p.get('x')} y{p.get('y')} elevation {p.get('elevation')}) is taken down "
                                  "and the way works as before", 4))
        return True
    return False
