"""(0.109 u1) A fort composed whole: when it is drawn, what the fort's character leans it to, when its rooms are asked for.

lua/ai-grandplan.lua composes: several levels on one staircase, from many choices that do not hang together
(what lies at the heart, how it repeats, how the ways run, the halls' shape, which level holds what, how a
level follows the one over it, voids, where it grows). Here:

  lean(...)     the weights of those choices, from the charter and the sliders: nothing is ruled out, much is
                made likelier; the fort's seed draws and the rock decides
  plan_rule     the plan looked for once the fort has grown to `grandplan_min_citizens`, in quiet times; the
                rings of its voids, one at a time
  offer         every ordinary new level is offered to the plan first (start_project{grand}); what it can't take
                is placed as before. Urgent levels and a need's own shops never wait for it.

`grandplan_on` False (as shipped): nothing of this runs and no level is dug otherwise than before.
"""

from __future__ import annotations

import zlib

from digest import _d, game_text
from planner_core import Proposal, young_fort

__all__ = ["CONFIG", "GENES", "KINDS", "lean", "size", "plan_rule", "offer", "journal"]

CONFIG = {
    "grandplan_on": False,
    "grandplan_min_citizens": 30,
    "grandplan_seed": 0,                    # 0: the fort's own seed
    "grand_plan_cooldown_ticks": 300,
}
KINDS = ("bedrooms", "workshops", "storage", "dining", "tavern", "temple", "library", "barracks", "memorial", "tombs")
# the choices, as lua/ai-grandplan.lua GENES
GENES = {
    "heart": ("well", "terraces", "cloister", "grove", "nave", "street"),
    "heart_shape": ("square", "octagon", "round", "diamond", "slot", "cross", "hex"),
    "symmetry": ("mirror", "turned", "both", "free"),
    "ways": ("spine", "cross", "comb", "branch", "spiral", "loop", "zigzag", "fan", "bow"),
    "hall_shape": ("square", "octagon", "round", "diamond", "hex", "cross", "slot"),
    "relation": ("stack", "turn", "taper", "swell", "mirror"),
    "order": ("commons_low", "commons_mid", "commons_high"),
    "works": ("facing", "woven", "apart"),
    "width": ("2", "3"),
    "room": ("square", "deep", "wide"),
    "stairs": ("one", "two"),
}
SHAPE = {"plain": {"square": 2, "slot": 2}, "rounded": {"slot": 3, "round": 2}, "pillared": {"square": 2, "hex": 2},
         "octagonal": {"octagon": 4}, "round": {"round": 4}, "cruciform": {"cross": 4}, "nave": {"slot": 4}}
HEART = {"pillared": {"grove": 3}, "nave": {"nave": 4}, "round": {"well": 2}, "cruciform": {"street": 2}, "octagonal": {"cloister": 2}}
MOTIF = {"ring": {"ways": {"loop": 3}}, "cross": {"ways": {"cross": 3}}, "spiral": {"ways": {"spiral": 4, "bow": 2}, "relation": {"turn": 3}},
         "star": {"ways": {"fan": 4}}, "wave": {"ways": {"zigzag": 3, "bow": 3}}}
DANGER = {"hides": {"symmetry": {"free": 2}, "width": {"2": 2}, "heart": {"street": 2}, "order": {"commons_low": 2}},
          "holds": {"symmetry": {"both": 2}, "width": {"2": 1.5}, "heart": {"cloister": 2}},
          "baits": {"ways": {"comb": 2, "branch": 2}, "stairs": {"two": 1.5}},
          "duels": {"heart": {"terraces": 2.5, "well": 1.5}, "width": {"3": 2}, "order": {"commons_high": 2}}}
SPACING = {"close": {"width": {"2": 2}, "room": {"deep": 2}}, "wide": {"width": {"3": 2}, "room": {"wide": 2}, "stairs": {"two": 2}}}
# a slider at +100 multiplies by this (at -100 it divides)
SLIDERS = {"grandeur": {"heart": {"terraces": 2.5, "well": 2, "street": 0.4}, "width": {"3": 2}},
           "verticality": {"heart": {"well": 2, "terraces": 2}, "stairs": {"two": 1.5}},
           "deference": {"symmetry": {"both": 2, "mirror": 1.5, "free": 0.4}},
           "engineering": {"works": {"facing": 1.5}, "relation": {"turn": 1.5}},
           "piety": {"heart": {"nave": 2}}}


def _n(v) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else 0.0


def lean(traits=None, charter=None) -> dict:
    """{choice: {value: weight}}: only what differs from 1."""
    out: dict = {}

    def by(part, f=1.0):
        for gene, row in part.items():
            for v, w in row.items():
                r = out.setdefault(gene, {})
                r[v] = r.get(v, 1.0) * w ** f
    c = _d(charter)
    g = _d(c.get("grammar"))
    shape = g.get("shape")
    if shape in SHAPE:
        by({"hall_shape": SHAPE[shape], "heart_shape": SHAPE[shape], "heart": HEART.get(shape, {})})
    by(MOTIF.get(g.get("motif"), {}))
    by(DANGER.get(c.get("danger"), {}))
    by(SPACING.get(g.get("spacing"), {}))
    for t, part in SLIDERS.items():
        by(part, max(-1.0, min(1.0, _n(_d(traits).get(t)) / 100)))
    return {gene: {v: round(max(0.1, min(9.0, w)), 2) for v, w in row.items() if abs(w - 1) > 0.01}
            for gene, row in out.items() if any(abs(w - 1) > 0.01 for w in row.values())}


def size(citizens: int) -> int:
    """How many dwarves the plan is for: what the fort will be, not what it is."""
    return max(30, min(100, int(round((citizens or 0) * 1.6 / 10)) * 10))


def _section(s: dict) -> dict | None:
    d = s.get("grand_plan")
    if not isinstance(d, dict) or not isinstance(d.get("step"), str) or not d["step"] or "grand_plan" in _d(s.get("_errors")):
        return None
    return d


def plan_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    import ruler_charter
    from planner_building_rooms import room_size
    from planner_siege_lane import lane_quiet
    d, cfg = _section(s), _d(ctx.cfg)
    if d is None:
        return
    if d["step"] == "none":
        notes.append(f"a plan of the whole fort: {game_text(d.get('why'), 160)}; its levels go where each fits best")
        return
    if d["step"] not in ("compose", "void") or not lane_quiet(s, ctx.memory, ctx.traits, cfg):
        return
    if d["step"] == "void":
        proposals.append(Proposal("grand_plan", {"type": "grand_plan", "step": "void"},
                                  "the great void of the fort's plan: the next ring of its floor cut, from the middle out", 6))
        return
    if (ctx.citizens or 0) < int(cfg.get("grandplan_min_citizens", 30)) or young_fort(s, cfg):
        return
    act = {"type": "grand_plan", "step": "compose", "n": size(ctx.citizens),
           "room": room_size(ctx.traits),
           "lean": lean(ctx.traits, ruler_charter.current(ctx.memory, cfg))}
    own = _d(getattr(ctx.memory, "culture", None)).get("seed")
    if cfg.get("grandplan_seed"):
        act["seed"] = int(cfg["grandplan_seed"])
    elif own:                               # the fort's own (brain/fort_seed.py): forts of one save part here too
        act["seed"] = zlib.crc32(str(own).encode())
    proposals.append(Proposal("grand_plan", act, "draw the fort whole: its levels, halls and voids on one staircase, "
                                                 "as its own rock and character have it", 6))


def offer(s: dict, ctx, proposals: list, notes: list) -> None:
    d = _section(s)
    if d is None or d["step"] not in ("build", "void"):
        return
    for p in proposals:
        a = p.action
        if (a.get("type") == "start_project" and a.get("kind") in KINDS
                and not any(a.get(k) for k in ("urgent", "mood", "crossbows", "need", "dormitory", "grand", "ruler"))
                and a.get("join") != "band"):
            p.action = dict(a, grand=True)


def journal(s: dict, memory) -> list[dict]:
    """A line when the plan is drawn, and when a void is done."""
    d = _section(s)
    m = memory.ext.setdefault("grandplan", {})
    if d is None or d["step"] == "compose" or [d["step"], d.get("void")] == m.get("told"):
        return []
    first = not m.get("told")
    m["told"] = [d["step"], d.get("void")]
    if not first and d["step"] == "build" and d.get("void") != "done":
        return []
    return [{"kind": "grand_plan", **{k: d[k] for k in ("step", "why", "genes", "void", "likeness", "elevation_top") if d.get(k) is not None}}]
