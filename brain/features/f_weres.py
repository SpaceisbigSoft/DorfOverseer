"""(0.106 weres) Werebeasts: the walled cells, their watcher, and who fights a beast.

The watcher (lua/ai-feat-weres.lua, section `werewatch`) puts the cursed in and
out by the game's own clock. Here: how many walled cells the fort keeps before
anyone is bitten; the watcher switched on and off with the config; its people
let out when it stopped working; the orders on a were in beast form filtered
(planner_military_weres.were_fight_filter).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, young_fort
from planner_moon import in_danger, phase_now, watch_alive, watch_of, weres_on

CONFIG = {
    "weres_on": True,
    "weres_vaults_early": 2,        # walled cells kept before anyone is bitten (2 rock tiles and a block each)
    "weres_min_pop": 20,            # ...from this many dwarves on
    "weres_stay_ticks": 7200,       # the watcher's own limit (6 days): past it here, someone is let out by the planner
    "weres_fight_filter_on": True,
    "weres_together_on": True,      # (0.109) few armed soldiers go at one beast together, not one at each
    "weres_dig_first_on": True,     # someone cursed: their walled cells begun all at once and dug before every raised level
    "weres_spared_on": True,        # (0.110, 1.12) no draft and no recruit at a were, the insane walled in while one is loose
    "weres_one_system_on": True,    # (0.110, 2.2) the rock vaults only: planner_one_were
    "weres_failed_days": 14,        # ...unless they failed this long without a break: the old cells again
    "were_vault_cooldown_ticks": 1200,
    "weres_watch_cooldown_ticks": 1200,
    "vault_open_cooldown_ticks": 300,
}


def _c(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _walls(cfg) -> bool:
    from planner_lurkers import walls
    return walls(cfg)


def watch_rule(s, ctx, proposals, notes) -> None:
    """The watcher on or off as the config says, and those walled in let out
    when it has stopped (its passes failing, its timer gone) and the danger is over
    or their six days are up. Nothing without its section (an older game script)."""
    cfg, v = ctx.cfg, watch_of(s)
    if not v:
        return
    on = weres_on(cfg)
    inside = [x for x in _l(v.get("inside")) if isinstance(x, dict)]
    # (someone walled in needs its timer, switched off or not: it lets them out)
    first = _c(cfg, "weres_dig_first_on") is not False
    told = v.get("dig_first") in (None, first)               # (None: an older game script)
    pen = _c(cfg, "weres_spared_on") is not False
    told = told and v.get("pen") in (None, pen)
    walls = _walls(cfg)                                       # (0.115) a vampire's own walled cell (planner_lurkers)
    told = told and v.get("walls") in (None, walls)
    if (v.get("on") is not False) != on or ((on or inside) and v.get("armed") is not True) or not told:
        proposals.append(Proposal("weres_watch", dict({"type": "weres_watch", "on": on, "dig_first": first},
                                                      **({"pen": pen} if "pen" in v else {}),
                                                      **({"walls": walls} if "walls" in v else {})),
                                  "the werebeast watcher in the game " + ("is not running: started" if on else
                                                                         "is off in the config: nobody new walled in"), 1))
    inside = [x for x in inside if not x.get("mad")]     # (0.107.1: berserk, in there for good)
    if not inside:
        return
    over = in_danger(phase_now(s)) is False or v.get("danger") is False      # (either one read)
    late = any(isinstance(x.get("ticks"), int) and x["ticks"] >= _c(cfg, "weres_stay_ticks") and not x.get("changed")
               for x in inside)
    if (late or (over and not watch_alive(s))) and any(not x.get("changed") for x in inside):
        why = "their six days are up" if late else "the full moon is past and the watcher does not answer"
        proposals.append(Proposal("vault_open", {"type": "vault_open"},
                                  f"{len(inside)} dwarves walled in: {why}: let out now", 0))


def vault_rule(s, ctx, proposals, notes) -> None:
    """Walled cells before the first bite, in every settled fort. They are two rock
    tiles and one wall each, dug by the watcher: no building slot. F, 5 Dec:
    nine months between 20 dwarves and the bite, 173 days for the cells ordered after it."""
    cfg, v = ctx.cfg, watch_of(s)
    if not weres_on(cfg) or not watch_alive(s) or _d(s.get("settings")).get("moon_cells") is False:
        return
    pop = _d(s.get("dwarves")).get("total")
    if not isinstance(pop, int) or pop < _c(cfg, "weres_min_pop") or young_fort(s, cfg):
        return
    want = int(_c(cfg, "weres_vaults_early"))
    if int(v.get("want") or 0) < want:
        proposals.append(Proposal("were_vault", {"type": "were_vault", "want": want},
                                  f"{pop} dwarves: {want} walled cells dug into the rock beside a corridor now, before "
                                  "any werebeast bites (a wall holds what breaks every door)", 3))
    elif v.get("no_site"):
        notes.append("no rock beside a corridor found for a werebeast's walled cell: looked for again")


def note_cycle(s, memory, cfg) -> None:
    from planner_one_were import note
    note(s, memory, cfg)


def fight_filter(s, ctx, proposals, notes) -> None:
    if weres_on(ctx.cfg) and _c(ctx.cfg, "weres_fight_filter_on"):
        from planner_military_weres import were_fight_filter
        were_fight_filter(s, ctx.cfg, proposals, notes, ctx.memory)


def journal(s, memory) -> list:
    """(0.107.1) The game watcher's own log (who was walled in, let out, a wall or lock gone)
    into the journal, each line once. It forgets on a restart of the game; here it stays."""
    rows = [x for x in _l(watch_of(s).get("log")) if isinstance(x, dict) and isinstance(x.get("tick"), int)]
    ext = getattr(memory, "ext", None)
    if not rows or not isinstance(ext, dict):
        return []
    b = ext.setdefault("weres", {})
    last, said = b.get("log_tick"), _l(b.get("log_said"))
    top = max(x["tick"] for x in rows)
    if not isinstance(last, int) or last > top + 100800:          # (an older save of the same fort: its own again)
        last, said = -1, []
    out = []
    for x in rows:
        key = f"{x.get('what')}|{str(x.get('text'))[:80]}"
        if x["tick"] < last or (x["tick"] == last and key in said):
            continue
        out.append({"kind": "weres", "at": x["tick"], "phase": x.get("phase"), "what": x.get("what"),
                    "text": str(x.get("text") or "")[:200]})
    if out:
        now = [f"{x['what']}|{x['text'][:80]}" for x in out if x["at"] == top]
        b["log_tick"], b["log_said"] = top, ((said if top == last else []) + now)[-12:]
    return out


FEATURE = {
    "name": "weres",
    "journal": journal,
    "note_cycle": note_cycle,
    "config": CONFIG,
    "rules": [("safety", watch_rule), ("needs", vault_rule), ("filter", fight_filter)],
    "classes": {"weres_watch": "defence", "were_vault": "defence", "vault_open": "survival"},
    "sections": {"werewatch": {}},
    "words": {"weres_watch": "watch the moon for the cursed", "were_vault": "walled cells for werebeasts",
              "vault_open": "let the walled-in out"},
    "themes": {"weres_watch": "lock the werebeasts in for the full moon", "were_vault": "walled cells for werebeasts",
               "vault_open": "let the walled-in out"},
    "emergency": ["vault_open"],
    "limit_exempt": ["weres_watch", "vault_open", "were_vault"],
    "off": watch_rule,        # weres_on False reaches the game's watcher too; whoever is walled in is still let out
}
