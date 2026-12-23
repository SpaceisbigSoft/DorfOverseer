"""(item10) Wood that lasts: cavern trees logged when safe, and a grove kept.

The `forestry` report (lua/ai-forestry.lua): the revealed trees and saplings
by where they stand (surface, cavern, inside: the fort's own underground
soil), the cavern and inside trees the dwarves can reach, those marked for
felling (`ai_marked`: by the AI and still standing), the cavern layers (z
bands, `danger`: a danger on a cavern tile near it), the cavern dangers, and
the AI's grove.

Cavern logging (`cavern_logging`, Rules switch "cavern_logging", on by
default) when all of these hold:

  * wood is short (fewer logs than `wood_per_dwarf` a citizen) and the
    surface has few trees left to fell (`cavern_logging_surface_min`, the
    grove's not counted), or autochop is held off by the elves' quota;
  * the caverns are watched: every opening onto them the AI knows (the
    threats report's `openings`) has a built door or hatch the gate watcher
    can shut, at least one is known, and no seal is in place (a great beast);
  * the layer has no danger near it (the bridge leaves those trees out too,
    and none within 25 tiles of any danger);
  * the elves' quota has room: the DF wiki (Elf) says fungus "trees" count
    toward it as well, so cavern logging stops where surface felling stops
    (`tree_quota_share` of the cap), and marks no more than the room left.

`cavern_logging_stop` (stop: true): every mark of the AI's still standing is
lifted while a seal is up, the switch is off, or an opening stands without a
door. A danger lifts only the marks it makes unsafe (`unsafe_only`: the
report's `ai_marked_unsafe`, in a layer near the danger or within the
bridge's DANGER_TILES of it); the safe layers' marks stand, and new marks go
only to safe layers, so nothing is marked and unmarked over and over.

The grove (`keep_grove`): once the fort has `grove_min_saplings` saplings on
the surface, a patch near the fort with the most of them is kept (restricted
traffic; its trees' felling marks lifted). After, while wood is not in crisis
(`grove_release_wood` logs or more), autochop's marks in it are lifted
(`grove_guard`, keep_grove guard: true) as soon as the report sees them (it
counts the grove from its tiles every report) and at most every
`grove_guard_cooldown_ticks`: autochop re-marks trees each of its cycles and
can't be told to leave an area alone (its burrows only limit felling TO
them), so a weekly guard lost the grove. The guard also sets the grove's
tiles back at normal traffic to restricted. In a crisis the grove is left to
the woodcutters (said).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import AGENDA_THEMES, LOOP_EXEMPT, Proposal, player_rules
from planner_labor import trees_this_year, wood_need

__all__ = ["_cavern_logging_rule", "_grove_rule", "caverns_watched", "forestry_line"]

AGENDA_THEMES.update({"cavern_logging": "fell cavern trees for wood", "cavern_logging_stop": "call the woodcutters back",
                      "grove": "keep a grove of young trees", "grove_guard": "keep the axes off the grove"})
# the guard answers autochop each of its cycles: often by design, never a loop
LOOP_EXEMPT.add("grove_guard")


def caverns_watched(s: dict) -> tuple[bool, str]:
    """Every known opening onto the caverns has a built door or hatch, and no
    seal is up. (ok, why not)."""
    th = _d(s.get("threats"))
    if "error" in th or not th:
        return False, "no threats report"
    if any(isinstance(v, dict) for v in _d(th.get("sealed")).values()):
        return False, "the caverns are sealed against a great beast"
    ops = [o for o in _l(_d(th.get("openings")).get("list")) if isinstance(o, dict)]
    if not ops:
        return False, "no known way into the caverns"
    bare = [o for o in ops if o.get("building") not in ("Door", "Hatch") or o.get("built") is not True]      # (0.106: unread is not built)
    if bare:
        return False, f"{len(bare)} way(s) into the caverns without a door or hatch"
    return True, ""


def _wood_short(s: dict, cfg: dict, citizens: int) -> tuple[bool, int]:
    wood, floor = wood_need(s, max(1, citizens), cfg)      # (0.106 wood) those a dwarf can walk to
    return wood < floor, wood


def _cavern_logging_rule(s: dict, memory, cfg: dict, citizens: int, proposals: list, notes: list) -> None:
    f = _d(s.get("forestry"))
    if not f or "error" in f:
        return
    rules_ = player_rules(s)
    watched, why = caverns_watched(s)
    layers = [l for l in _l(f.get("layers")) if isinstance(l, dict)]
    danger = any(l.get("danger") for l in layers) or int(f.get("cavern_dangers") or 0) > 0
    ai_marked = int(f.get("ai_marked") or 0)
    if ai_marked > 0 and (not watched or not rules_["cavern_logging"]):
        reason = why if not watched else "cavern logging is switched off"
        proposals.append(Proposal("cavern_logging_stop", {"type": "cavern_logging", "stop": True},
                                  f"{ai_marked} cavern tree(s) marked for felling and {reason}: "
                                  "unmark them (the woodcutters stay out)", 2))
        return
    # (item12) a great beast below the fort hasn't seen yet (C 5 Dec: work went on in Cavern1 for
    # 14 days with Knotechoes hidden in Cavern2): the AI's marks lifted once, none made while it
    # lives (none inside either: a mark made and lifted each cycle would flap)
    from planner_unseen import unseen_great, unseen_words
    unseen = unseen_great(s)
    if unseen:
        if ai_marked > 0:
            proposals.append(Proposal("cavern_logging_stop", {"type": "cavern_logging", "stop": True},
                                      f"{ai_marked} cavern tree(s) marked for felling and {unseen_words(unseen)} "
                                      "is below the fort, not yet seen: unmark them (the woodcutters stay out "
                                      "while it lives)", 2))
        elif rules_["cavern_logging"] and _wood_short(s, cfg, citizens)[0]:
            notes.append(f"wood is short, but {unseen_words(unseen)} is below the fort, not yet seen: no cavern "
                         "tree is marked while it lives")
        return
    # a danger: only the marks it makes unsafe are lifted (the bridge knows which); the
    # safe layers' stand. A report without the count: every mark, as before.
    if "ai_marked_unsafe" in f:
        unsafe = min(ai_marked, int(f.get("ai_marked_unsafe") or 0))
    else:
        unsafe = ai_marked if danger else 0
    if unsafe > 0:
        proposals.append(Proposal("cavern_logging_stop", {"type": "cavern_logging", "stop": True, "unsafe_only": True},
                                  f"{unsafe} of the AI's {ai_marked} marked tree(s) stand near a danger: unmark "
                                  "those (the woodcutters stay out of there; the safe layers' marks stand)", 2))
        return
    if not rules_["cavern_logging"]:
        return
    short, wood = _wood_short(s, cfg, citizens)
    if not short:
        return
    if cfg.get("wood_on"):                    # (0.106 wood) nobody sent into the caverns under an alarm
        from features.f_wood import calm
        if not calm(s):
            return
    felled, cap = trees_this_year(s, memory)
    room = None
    if cap:
        room = int(cap * cfg["tree_quota_share"]) - felled
        if room <= 0:
            notes.append(f"wood is short ({wood}) and the elves' quota is near ({felled} of {cap} felled): "
                         "cavern trees count toward it too (DF wiki), so none are felled until the new year")
            return
    cave, inside = _d(f.get("cavern")), _d(f.get("inside"))
    grove_trees = int(_d(f.get("grove")).get("trees") or 0)
    surface_left = int(_d(f.get("surface")).get("trees") or 0) - grove_trees
    if surface_left >= cfg["cavern_logging_surface_min"]:
        return
    reach = int(cave.get("reachable") or 0) + int(inside.get("reachable") or 0)
    if reach <= 0:
        if int(cave.get("trees") or 0) > 0:
            notes.append(f"wood is short ({wood}) and {cave.get('trees')} cavern tree(s) stand where the "
                         "woodcutters can't reach")
        return
    inside_only = False
    if int(cave.get("reachable") or 0) > 0 and not watched:
        notes.append(f"wood is short ({wood}) and cavern trees stand within reach, but {why}: "
                     "no woodcutter goes down")
        if int(inside.get("reachable") or 0) <= 0:
            return
        inside_only, reach = True, int(inside.get("reachable") or 0)
    if danger:
        notes.append("wood is short, but a danger is in the caverns: the woodcutters fell none in the "
                     "layers near it (only in the safe layers and inside the fort)")
    want = cfg["cavern_logging_batch"] - ai_marked
    if room is not None:
        want = min(want, room)
    want = min(want, reach)
    if want <= 0:
        return
    action = {"type": "cavern_logging", "limit": want}
    if inside_only:
        action["inside_only"] = True
    proposals.append(Proposal("cavern_logging", action,
                              f"wood is short ({wood} logs for {citizens} dwarves) and {max(0, surface_left)} "
                              f"tree(s) left on the surface: fell {want} "
                              + ("underground tree(s) inside the fort" if inside_only else
                                 f"cavern tree(s) ({reach} within reach, the caverns' ways in watched)"), 5))


def _grove_rule(s: dict, cfg: dict, citizens: int, proposals: list, notes: list, memory=None) -> None:
    f = _d(s.get("forestry"))
    if not f or "error" in f:
        return
    g = _d(f.get("grove"))
    short, wood = _wood_short(s, cfg, citizens)
    if not g:
        sap = int(_d(f.get("surface")).get("saplings") or 0)
        if sap >= cfg["grove_min_saplings"] and memory is not None:
            # (fix148 B4) a refused grove waits grove_cooldown_ticks doubled per
            # refusal in a row, at least an hour of real time
            from planner_retry_wait import waiting
            from planner_core_base import abs_tick
            if waiting(s, memory, "grove", cfg["grove_cooldown_ticks"], abs_tick(s)):
                return
        if sap >= cfg["grove_min_saplings"]:
            proposals.append(Proposal("grove", {"type": "keep_grove"},
                                      f"{sap} saplings on the surface: keep a grove near the fort (restricted "
                                      "traffic, no felling) so the wood grows back over the years", 6))
        return
    if int(g.get("marked") or 0) <= 0:
        return
    if wood < cfg["grove_release_wood"]:
        notes.append(f"only {wood} logs: the grove's {g.get('marked')} marked tree(s) are left to the woodcutters")
        return
    proposals.append(Proposal("grove_guard", {"type": "keep_grove", "guard": True},
                              f"{g.get('marked')} tree(s) in the AI's grove marked for felling: unmark them "
                              "(the grove grows the fort's wood for later years)", 6))


def forestry_line(s: dict) -> str:
    """The forestry in one line; "" without the section."""
    f = _d(s.get("forestry"))
    if not f or "error" in f:
        return ""
    sur, cave = _d(f.get("surface")), _d(f.get("cavern"))
    bits = [f"trees: {sur.get('trees', 0)} surface ({sur.get('saplings', 0)} saplings), "
            f"{cave.get('trees', 0)} cavern ({cave.get('reachable', 0)} in reach)"]
    if f.get("ai_marked"):
        bits.append(f"{f['ai_marked']} marked by the AI")
    g = _d(f.get("grove"))
    if g:
        bits.append(f"grove {g.get('trees', 0)} trees, {g.get('saplings', 0)} saplings")
    return "; ".join(bits)
