"""The silent ends of the sliders (0.118, 7.2): the lower ends of eight, and Piety's upper one.

40 reports of 26 Dec 2026, each slider alone at -100 or +100: Greed, Caution, Engineering, Grandeur, Fortification and Surface
at -100 changed an order in none of them but for another blueprint in four; Justice at -100 one chair, Piety at +100 one
temple. Each end now does what its words in the window say, by actions the bridge has. What is added comes only in a grown,
fed, calm fort (planner_slider_shows.calm), one small thing at a time; nothing that stands is taken away, no gate, wall,
well or squad is touched. From -50 (step 1), more at -100 (step 2).

  Greed         "generous: sets gems into goods"      + idle cut gems set into the fort's furniture, as Craft does from +50
  Caution       "bold, accepts big risks"             + a vein beside the levels being dug, as Mining does from +100
                                                      - one cage trap against thieves fewer behind a gate
  Engineering   "simple"                              + hands and wheels: a wheelbarrow for 10 dwarves (7 at -100), not for 15
  Justice       "lenient"                             + the bed and the chair its cells lack are made (none ever lay ready)
  Piety +       "devout: temples and shrines"         + 1 (2) more statues kept ready while a temple is under its worth
  Grandeur      "rough rock is fine"                  - no statue kept for the halls, no pedestals, no idle polishing;
                                                        what another slider at +50 asks for stays
  Surface       "underground: few woodcutters"        - no grove is kept on the surface
  Fortification "open layout"                         - 2 (1) cage traps against thieves behind a gate, not 3

Still quiet at an end: docs/sliders-hollow.md. Off (`saga_ends_on`): as 0.117.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _has_shop, queued, stone_short
from util import int_or_none as _int

RULES = ("saga_barrows", "saga_cell_parts")
CONFIG = {"saga_ends_on": True, "saga_barrows_cooldown_ticks": 28 * TICKS_PER_DAY, "saga_cell_parts_cooldown_ticks": 14 * TICKS_PER_DAY,
          "saga_barrows_wood": 60}
PLAIN = {"saga_statues", "saga_shrine", "artifact_pedestals", "artifact_furniture", "polish"}      # what a plain fort goes without
GROVE = {"grove", "grove_guard"}


def _of(traits, k) -> float:
    v = _d(traits).get(k, 0)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def on(cfg) -> bool:
    return _d(cfg).get("saga_ends_on") is True and _d(cfg).get("saga_sliders_on") is True


def low(traits, k, cfg) -> int:
    """0 above -50, 1 from there down, 2 from -100."""
    v = _of(traits, k)
    return 0 if not on(cfg) or v > -50 else 1 if v > -100 else 2


def temple_statues(s: dict, traits: dict, cfg: dict, top: int) -> int:
    """Piety +50: more statues ready while a temple is worth less than it should be (one a fortnight dressed one in a year)."""
    piety = _of(traits, "piety")
    if not on(cfg) or piety < 50 or "locations" in _d(s.get("_errors")):
        return 0
    poor = any(e.get("type") == "TEMPLE" and _l(e.get("zones")) and not e.get("inactive") and _int(e.get("value")) is not None
               and e["value"] < top for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict))
    had = 1 if _of(traits, "craftsmanship") <= -50 and cfg.get("saga_deeds_on") is True else 0        # (planner_slider_deeds.more_statues' own)
    return max(0, (1 if piety < 100 else 2) - had) if poor else 0


def thief_cages(n: int, traits: dict, cfg: dict) -> int:
    """Fortification, and Caution (it counts for a gate's traps too): cage traps against thieves behind a gate."""
    return max(1, n - low(traits, "fortification", cfg) - min(1, low(traits, "caution", cfg)))


def adds(s: dict, ctx, proposals: list) -> None:
    """Called by planner_slider_shows.rule in a calm, grown fort."""
    cfg, t, sup = ctx.cfg, ctx.traits, _d(s.get("supplies"))
    if not on(cfg):
        return
    n, have, wood = low(t, "engineering", cfg), _int(sup.get("wheelbarrows")), _int(_d(s.get("stocks")).get("wood")) or 0
    if n and have is not None and wood >= cfg["saga_barrows_wood"] and _has_shop(_d(s.get("buildings")), "Carpenters") \
            and not queued(s, {"wheelbarrow"}) and not any(p.action.get("recipe") == "wheelbarrow" for p in proposals):
        want = ctx.citizens // (10 if n == 1 else 7)
        if have < want:
            proposals.append(Proposal("saga_barrows", {"type": "work_order", "recipe": "wheelbarrow", "amount": min(2, want - have)},
                                      f"Engineering {int(_of(t, 'engineering')):+d}: a simple fort goes by hand and wheel: "
                                      f"{have} wheelbarrows, {want} wanted", 7, True))
    if low(t, "justice", cfg):
        cell_parts(s, ctx, proposals)


def cell_parts(s: dict, ctx, proposals: list) -> None:
    """The bed or the chair a cell still lacks, when none lies ready."""
    from planner_slider_shows import cell_wants
    if "justice" in _d(s.get("_errors")):
        return
    cells = _d(_d(_d(getattr(ctx.memory, "ext", None)).get("saga")).get("cells"))
    jails = [j for j in _l(_d(s.get("justice")).get("jails")) if isinstance(j, dict) and _int(j.get("id")) is not None
             and (_int(j.get("free")) or 0) >= 3 and not (_int(j.get("used")) or 0)]
    b, sup, wood = _d(s.get("buildings")), _d(s.get("supplies")), _int(_d(s.get("stocks")).get("wood")) or 0
    for what in cell_wants(_of(ctx.traits, "justice")):
        recipe = {"bed": "wooden_bed", "chair": "stone_chair"}[what]
        if _int(sup.get(what + "s")) != 0 or not any(what not in _l(cells.get(str(j["id"]))) for j in jails) or queued(s, {recipe}) \
                or any(p.action.get("recipe") == recipe for p in proposals):
            continue
        if not (_has_shop(b, "Carpenters") and wood >= 20 if what == "bed" else _has_shop(b, "Masons") and not stone_short(s, 5)):
            continue
        proposals.append(Proposal("saga_cell_parts", {"type": "work_order", "recipe": recipe, "amount": 1},
                                  f"Justice {int(_of(ctx.traits, 'justice')):+d}: a {what} for a cell that has none", 7, True))
        return


def withhold(s: dict, ctx, proposals: list, notes: list) -> None:
    """What a plain or an underground fort goes without. Only steps that were for looks or for later years."""
    cfg, t = ctx.cfg, ctx.traits
    gone = set()
    if low(t, "surface", cfg):
        gone |= GROVE
    if low(t, "grandeur", cfg):
        gone |= PLAIN
        if _of(t, "craftsmanship") >= 50:
            gone -= {"saga_statues", "polish", "artifact_pedestals", "artifact_furniture"}
        if _of(t, "piety") >= 50:
            gone -= {"saga_statues", "saga_shrine"}
        if max(_of(t, "outsiders"), _of(t, "deference")) >= 50:
            gone -= {"saga_statues"}
        if _of(t, "industriousness") >= 50:
            gone -= {"polish"}
    if gone:
        proposals[:] = [p for p in proposals if p.rule not in gone]
