"""(0.109 u1) A fort composed whole: when it is drawn, what the fort's character leans it to, when its rooms are asked for.

lua/ai-grandplan.lua composes: several levels on one staircase, from many choices that do not hang together
(what lies at the heart, how it repeats, how the ways run, the halls' shape, which level holds what, how a
level follows the one over it, voids, where it grows). Here:

  lean(...)     the weights of those choices, from the charter and the sliders: nothing is ruled out, much is
                made likelier; the fort's seed draws and the rock decides
  plan_rule     the plan looked for once the fort has grown to `grandplan_min_citizens`, in quiet times; the
                rings of its voids, one at a time
  offer         every ordinary new level is offered to the plan first (start_project{grand}); what it can't take
                is placed as before. Urgent levels never wait for it.
  record, book  (0.118) every level of the plan's kinds begun since it was drawn: how many stand in it, why the others
                do not. Is the plan followed? is judged by that, not by how much of it a grown fort had need of

`grandplan_on` False (as shipped): nothing of this runs and no level is dug otherwise than before.
"""

from __future__ import annotations

import zlib

from digest import _d, game_text
from planner_core import Proposal, young_fort

__all__ = ["CONFIG", "GENES", "KINDS", "lean", "size", "plan_rule", "offer", "record", "book", "journal"]

CONFIG = {
    "grandplan_on": False,
    "grandplan_min_citizens": 30,
    "grandplan_spec_on": False,              # (1 Jan) on trial: the plan drawn by the sliders' building spec (brain/building_spec.py)...
    "grandplan_spec_citizens": 5,            # ...as soon as the first stair stands: only the first, urgent shops stand before it (the camp of the seven)
    "grandplan_spec_camp": 12,              # fewer dwarves than this: what is urgent is dug where it is quickest
    "grandplan_seed": 0,                    # 0: the fort's own seed
    "grand_plan_cooldown_ticks": 300,
}
KINDS = ("bedrooms", "workshops", "storage", "dining", "tavern", "temple", "library", "barracks", "memorial", "tombs", "garden")
# a level that never waits for the plan. (0.118) `need` is no more among them: 14 of the 22 bedrooms levels of the seventh game
# were asked for with it (households without a room), and the homes are most of the plan. What is pressing says `urgent`; a level
# the plan has no room for goes where it went, in the same answer.
HELD = ("urgent", "mood", "crossbows", "dormitory", "ruler")
YEAR = 336 * 1200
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


def size(citizens: int, cap=None, refused: bool = False) -> int:
    """How many dwarves the plan is for: what the fort will be, not what it is. (0.118) Its population cap: forts A, B, C and F
    had 30 dwarves in the spring of 252 and 78 to 97 two years later; a plan for 50 would have been full by then. No place
    found for that many: the next search asks for fewer."""
    n = int(round((citizens or 0) * 1.6 / 10)) * 10
    if isinstance(cap, int) and not isinstance(cap, bool) and not refused:
        n = max(n, cap // 10 * 10)
    return max(30, min(100, n))


def _section(s: dict) -> dict | None:
    d = s.get("grand_plan")
    if not isinstance(d, dict) or not isinstance(d.get("step"), str) or not d["step"] or "grand_plan" in _d(s.get("_errors")):
        return None
    return d


def plan_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    import building_spec
    import ruler_charter
    from planner_building_rooms import room_size
    from planner_siege_lane import lane_quiet
    d, cfg = _section(s), _d(ctx.cfg)
    if d is None:
        return
    b = book(ctx.memory, d["step"] in ("build", "void"), ctx.now)
    if b:
        s["_grand"] = {k: b[k] for k in ("drawn", "asked", "in", "held")} | {"why": dict(b["why"])}
    m = ctx.memory.ext.setdefault("grandplan", {})
    spec = cfg.get("grandplan_spec_on") is True
    again = spec and d["step"] == "none" and _n(m.get("refusals")) > _n(m.get("eased"))      # (asks less firmly than the one refused)
    if d["step"] == "none" and not again:
        notes.append(f"a plan of the whole fort: {game_text(d.get('why'), 160)}; its levels go where each fits best")
        return
    if d["step"] not in ("compose", "void") and not again or not lane_quiet(s, ctx.memory, ctx.traits, cfg):
        return
    if d["step"] == "void":
        proposals.append(Proposal("grand_plan", {"type": "grand_plan", "step": "void"},
                                  "the great void of the fort's plan: the next ring of its floor cut, from the middle out", 6))
        return
    if (ctx.citizens or 0) < int(cfg.get("grandplan_spec_citizens" if spec else "grandplan_min_citizens", 30)) or not spec and young_fort(s, cfg):
        return
    act = {"type": "grand_plan", "step": "compose", "n": size(ctx.citizens, _d(s.get("society")).get("pop_cap"), _n(m.get("refusals")) >= 3 if spec else bool(m.get("refused"))),
           "room": room_size(ctx.traits),
           "lean": building_spec.lean(ctx.traits, GENES, m.get("picks"), _n(m.get("refusals"))) if spec
           else lean(ctx.traits, ruler_charter.current(ctx.memory, cfg))}
    if spec:
        act["ease"] = ease = int(_n(m.get("refusals")))
        act["wide"] = {"works": 2 if ease < 2 else 1, "commons": 2 if ease < 1 else 1}      # (less rock, fewer levels)
        m["spec"] = building_spec.words(ctx.traits, m.get("picks"))[:12]
    own = _d(getattr(ctx.memory, "culture", None)).get("seed")
    if cfg.get("grandplan_seed"):
        act["seed"] = int(cfg["grandplan_seed"])
    elif own:                               # the fort's own (brain/fort_seed.py): forts of one save part here too
        act["seed"] = zlib.crc32(str(own).encode())
    proposals.append(Proposal("grand_plan", act, "draw the fort whole: its levels, halls and voids on one staircase, "
                                                 "as its own rock and character have it", 6))


def book(memory, stands: bool, now) -> dict | None:
    """The levels counted since the plan was drawn; begun anew with another plan, gone with it (an older save)."""
    m = memory.ext.setdefault("grandplan", {})
    b = m.get("book")
    if not stands:
        m.pop("book", None)
        return None
    if not isinstance(b, dict) or not isinstance(b.get("why"), dict) or not isinstance(b.get("drawn"), int) or b["drawn"] > now:
        b = m["book"] = {"drawn": now, "asked": 0, "in": 0, "held": 0, "why": {}, "told": 0}
    return b


def record(action: dict, reply: dict, memory, now) -> None:
    """A level begun: in the plan, or why not. `held`: one that never waits for the plan. And a search that found no place."""
    m = _d(_d(getattr(memory, "ext", None)).get("grandplan"))
    if action.get("type") == "grand_plan" and action.get("step") == "compose" and not action.get("dry_run"):
        if reply.get("ok") is not True and str(reply.get("error")).startswith("no place for a plan"):
            if reply.get("waiting") is not True:
                m["eased"] = int(_n(action.get("ease")))
                m["refusals"] = min(3, int(_n(m.get("refusals"))) + 1)      # (the spec asks less firmly the next time)
            m["refused"] = True
        return
    b = m.get("book")
    if (not isinstance(b, dict) or action.get("type") != "start_project" or action.get("kind") not in KINDS or reply.get("ok") is not True
            or action.get("dry_run") or reply.get("dry_run") is True or reply.get("reused") or reply.get("how") in ("free_room", "extension")):
        return                              # (rooms that stood already are no level)
    if not action.get("grand") and any(action.get(k) for k in HELD):
        b["held"] = b.get("held", 0) + 1
        return
    b["asked"] += 1
    if reply.get("grand"):
        b["in"] += 1
        return
    why = game_text(reply.get("not_in_plan") or "not offered", 60)
    if why not in b["why"] and len(b["why"]) >= 12:
        why = "other"
    b["why"][why] = b["why"].get(why, 0) + 1


def offer(s: dict, ctx, proposals: list, notes: list) -> None:
    d = _section(s)
    if d is None or d["step"] not in ("build", "void"):
        return
    # (with the spec only the first camp is dug in haste beside the plan: an urgent room has a place in it, or goes where it went)
    cfg = _d(getattr(ctx, "cfg", None))
    held = HELD[1:] if cfg.get("grandplan_spec_on") is True and (ctx.citizens or 0) >= int(cfg.get("grandplan_spec_camp", 12)) else HELD
    for p in proposals:
        a = p.action
        if (a.get("type") == "start_project" and a.get("kind") in KINDS
                and not a.get("grand") and not any(a.get(k) for k in held)
                and a.get("join") != "band"):
            p.action = dict(a, grand=True)


def followed(s: dict, m: dict) -> list[dict]:
    """Once a year: how the plan was followed."""
    from planner_core import abs_tick
    b, d = m.get("book"), _d(_section(s))
    now = abs_tick(s) if isinstance(s.get("date"), dict) else None
    if not isinstance(b, dict) or not isinstance(now, int) or not d:
        return []                               # (not read this once: told at the next look)
    years = (now - b["drawn"]) // YEAR
    if years <= b.get("told", 0):
        return []
    b["told"] = years
    ls = [v for v in d.get("levels") or [] if isinstance(v, dict)] if isinstance(d.get("levels"), list) else []
    used, free = (sum(v.get(k) or 0 for v in ls) for k in ("used", "free"))
    why = "; ".join(f"{n} {w}" for w, n in sorted(b["why"].items(), key=lambda t: (-t[1], t[0])))
    return [{"kind": "grand_plan", "step": "followed", "years": years, "asked": b["asked"], "in": b["in"], "held": b.get("held", 0), "why": dict(b["why"]), "used": used, "free": free,
             "text": f"{years} year(s) after the plan was drawn: {b['in']} of the {b['asked']} levels that could wait for it stand in it"
                     + (f" (the others: {why})" if why else "") + f"; {b.get('held', 0)} could not wait; {used} of its {used + free} rooms are used, on {sum(1 for v in ls if v.get('used'))} of {len(ls)} levels"}]


def journal(s: dict, memory) -> list[dict]:
    """A line when the plan is drawn, when a void is done, and once a year."""
    m = memory.ext.setdefault("grandplan", {})
    return _drawn(s, m) + followed(s, m)


def _drawn(s: dict, m: dict) -> list[dict]:
    """(0.118) Once each: no place, drawn, its voids done. (A void of eleven rings was told eleven times.)"""
    d = _section(s)
    if d is None or d["step"] == "compose":
        return []
    was = m.get("told")
    if isinstance(was, list):                   # (as told before 0.118: [step, void])
        was = "none" if was[:1] == ["none"] else "done" if was[1:] == ["done"] else "drawn"
    is_ = "none" if d["step"] == "none" else "done" if d.get("void") == "done" else "drawn"
    m["told"] = "done" if was == "done" and is_ == "drawn" else is_
    if m["told"] == was:
        return []
    return [{"kind": "grand_plan", **({"spec": m["spec"]} if m.get("spec") else {}), **{k: d[k] for k in ("step", "why", "genes", "void", "likeness", "elevation_top") if d.get(k) is not None}}]
