"""planner_squad_arms (0.110, 7.4): squads with weapons of their own.

Run200: seven melee squads, seven times battle axes. In a fort of `gear_kinds_squads` melee squads
or more one squad (two from twice as many on) carries another weapon the forge can make:

  * by its own skill first: a squad whose men know the spear or the mace better than the fort's
    weapon gets that;
  * else by the fort's character: maces where Militarism is `gear_kinds_warlike` or more, spears in
    a quieter one. Only a squad still green with the fort's own weapon: no axe lord is handed a mace.

The Rules tab's weapon stays the fort's (most squads, every recruit, every spare one). The other kind is
forged only once every soldier is armed and bars lie idle, and a squad changes over when there are
enough for all of it, in peace. planner_gear_arms counts such a squad's places apart (`apart`).
`gear_kinds_on` False: as in 0.109.5; the squads go back to the fort's weapon by the old rule."""

from __future__ import annotations

from digest import _d, _l
from planner_core import GEAR_METALS, GEAR_WEAPONS, Proposal, abs_tick, is_ranged, player_rules, queued
from planner_core import reachable_threats
from planner_gear_state import ai_squad_ids, gear_mem, on

__all__ = ["CONFIG", "own_kinds", "apart", "squad_kinds", "book_kind", "choose", "room_of"]

CONFIG = {
    "gear_kinds_on": True,             # (0.110 7.4) all of the above
    "gear_kinds_squads": 4,            # melee squads for one of another weapon
    "gear_kinds_warlike": 50,          # Militarism: maces from here on, spears below
    "gear_kinds_part": 3,              # (0.118) forged so many at a time at the least, when the bars don't do for all; 0: all at once
    "gear_kinds_green": 5.0,           # mean skill with the fort's weapon under this: it may change
    "gear_kinds_bars": 10,             # weapon-grade bars left after such an order...
    "gear_kinds_bars_busy": 30,        # ...while the forge works for the soldiers' own gear too
}
SKILL = {"axe": "AXE", "spear": "SPEAR", "mace": "MACE"}


def _ids() -> dict:
    from planner_military_squads import WEAPON_IDS
    return WEAPON_IDS


def _or0(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def own_kinds(memory, cfg: dict, squads: list) -> dict:
    """{squad id: kind} of the squads the AI gave a weapon of their own, as their uniforms say."""
    if memory is None or not on(cfg, "gear_kinds_on"):
        return {}
    book, ids, out = _d(gear_mem(memory).get("kinds")), _ids(), {}
    for q in squads:
        k = book.get(str(_d(q).get("id")))
        if k in ids and f"|weapon:{ids[k]}" in str(q.get("ai_uniform") or ""):
            out[q["id"]] = k
    return out


def _bare(q: dict) -> int:
    a = _d(q.get("power")).get("armed")
    return max(0, _or0(q.get("members")) - a) if isinstance(a, int) and not isinstance(a, bool) else 0


def apart(memory, cfg: dict, squads: list) -> tuple[list, int]:
    """(the squads without those, how many places of those stand unarmed): the fort's weapon arms none of them."""
    kinds = own_kinds(memory, cfg, squads)
    return [q for q in squads if q.get("id") not in kinds], sum(_bare(q) for q in squads if q.get("id") in kinds)


def room_of(memory, cfg: dict, gear: dict, q: dict) -> int | None:
    """How many more such a squad may take (its own weapons lying free); None: not such a squad."""
    k = own_kinds(memory, cfg, [q]).get(q.get("id"))
    return None if k is None else max(0, _or0(_d(gear.get("spare_weapons")).get(_ids()[k])) - _bare(q))


def _arms(s: dict, sid) -> dict | None:
    r = next((r for r in _l(_d(s.get("army")).get("squads")) if isinstance(r, dict) and r.get("id") == sid), None)
    return None if r is None else _d(r.get("arms"))


def choose(s: dict, cfg: dict, squads: list, kinds: dict, fort: str, militarism, last=None) -> tuple[dict, str, str] | None:
    """(squad, kind, why) of the next squad to change, or None."""
    foot = [q for q in squads if q.get("id") not in kinds and _arms(s, q["id"]) is not None]

    def total(q, kind):
        return float(_d(_d(_arms(s, q["id"])).get(SKILL[kind])).get("sum") or 0)
    better = [(total(q, k) - total(q, fort), q, k) for q in foot for k in SKILL if k != fort
              and total(q, k) > total(q, fort) and total(q, k) >= _or0(q.get("members"))]
    if better:
        _more, q, k = max(better, key=lambda x: (x[0], -x[1]["id"]))
        return q, k, f"its men know the {k} better than the {fort}"
    # (0.118: `last`, the kind begun: Militarism on the line would leave half a squad's maces and begin its spears)
    k = "mace" if militarism >= float(cfg.get("gear_kinds_warlike", 50)) + {"mace": -10, "spear": 10}.get(last, 0) else "spear"
    k = k if k != fort else ("spear" if k == "mace" else "mace")
    green = [q for q in foot if total(q, fort) / max(1, _or0(q.get("members"))) < float(cfg.get("gear_kinds_green", 5.0))]
    if k in kinds.values() or not green:
        return None
    q = min(green, key=lambda q: (total(q, fort), q["id"]))
    return q, k, ("a warlike fort breaks armour with maces" if k == "mace" else "a quiet fort keeps its enemies off with spears")


def squad_kinds(s, ctx, proposals, notes) -> None:
    """(works) Another weapon for one squad in four: forged when there are bars to spare, then handed over."""
    cfg, memory, rules_ = ctx.cfg, ctx.memory, player_rules(s)
    if not on(cfg, "gear_kinds_on") or memory is None or not rules_.get("make_gear", True):
        return
    mil = _d(s.get("military"))
    gear = _d(mil.get("gear"))
    spare = gear.get("spare_weapons")
    if not spare and _d(gear.get("spare")).get("weapons") == 0:
        spare = {}                                   # (0.118) none lies free: the bridge leaves the row out (and [] is an empty table)
    if "error" in gear or not isinstance(spare, dict):
        return
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and _or0(q.get("members")) > 0 and not is_ranged(q)
              and not q.get("training") and q.get("id") is not None]
    kinds = own_kinds(memory, cfg, squads)
    # a squad that has its own: the weapons its men lack, whatever else holds (the fort's own rule counts them out)
    for q in squads:
        k = kinds.get(q["id"])
        if k and _order(s, cfg, gear, k, _bare(q) - _or0(spare.get(_ids()[k])), q, "some of its men have none", proposals, bare=True):
            return
    if s.get("civ_alert") is True or not rules_.get("fill_squads", True):
        return
    if reachable_threats(s, ctx.traits, cfg):
        return
    from planner_squad_trim import trimmed_since
    if any(p.rule == "squad_trim" for p in proposals) or trimmed_since(memory, abs_tick(s), 28):
        return                                       # the army shrinks: the greenest squad may be the next to go home
    mine = ai_squad_ids(memory, squads)
    from planner_counter_kit import protected
    own = [q for q in squads if q["id"] in mine and q.get("ai_uniform") and not q.get("orders") and not protected(s, q["id"], cfg)]
    each = max(1, int(cfg.get("gear_kinds_squads", 4)))
    if len(kinds) >= min(2, len(squads) // each) or any(_bare(q) for q in squads):
        return
    fort = rules_["gear_weapon"]
    got = choose(s, cfg, own, kinds, fort, _d(ctx.traits).get("militarism") or 0,
                 gear_mem(memory).get("kind_begun"))
    if not got:
        return
    q, k, why = got
    n, have = _or0(q["members"]), _or0(spare.get(_ids()[k]))
    name = q.get("name") or f"squad {q['id']}"
    if have >= n:
        if any(p.action.get("type") in ("set_uniform", "set_uniform_weapon") and p.action.get("squad_id") == q["id"]
               for p in proposals):
            return
        proposals.append(Proposal("squad_kinds", {"type": "set_uniform_weapon", "squad_id": q["id"], "weapon": _ids()[k],
                                                  "kind": k}, f"{have} {k}s lie ready for the {n} of {name}: {why}", 4))
        return
    if _order(s, cfg, gear, k, n - have, q, why, proposals, int(cfg.get("gear_kinds_part", 3))):
        gear_mem(memory)["kind_begun"] = k


def _order(s: dict, cfg: dict, gear: dict, k: str, n: int, q: dict, why: str, proposals: list, part: int = 0,
           bare: bool = False) -> bool:
    n -= queued(s, {GEAR_WEAPONS[k]})
    if n <= 0 or not gear.get("forges"):
        return False
    # the soldiers' own needs come first at the forge; a growing fort always has some: then only from plenty
    busy = any(p.rule in ("arms", "arms_kit") for p in proposals)
    bars, keep = _d(gear.get("bars")), int(cfg.get("gear_kinds_bars_busy" if busy else "gear_kinds_bars", 10))
    if bare:
        # (0.118v) men with empty hands leave no bars lying (five maces waited for 15 bars, 35 with armour on order), one at a time if need be
        keep, part = 0, 1
    metal = next((m for m in GEAR_METALS if _or0(bars.get(m)) >= n + keep), None)
    if not metal and 0 < part < n:
        # (0.118) 16 of 20 reports with four melee squads held no 20 bars of one metal, a squad of ten's: a few at a time
        metal = next((m for m in GEAR_METALS if _or0(bars.get(m)) >= part + keep), None)
        n = min(n, _or0(bars.get(metal)) - keep)
    if not metal:
        return False
    proposals.append(Proposal("arms_kinds", {"type": "work_order", "recipe": GEAR_WEAPONS[k], "amount": n,
                                             "material": f"INORGANIC:{metal}"},
                              f"{n} {k}(s) in {metal.lower()} for {q.get('name') or 'squad ' + str(q['id'])}: {why}", 3 if bare else 5, True))
    return True


def book_kind(action: dict, reply: dict, memory, now) -> None:
    """(the feature's record hook)"""
    if _d(action).get("type") == "set_uniform_weapon" and action.get("kind") in SKILL and _d(reply).get("ok") is True:
        gear_mem(memory).setdefault("kinds", {})[str(action.get("squad_id"))] = action["kind"]
        gear_mem(memory).pop("kind_begun", None)         # (0.118) handed over: the next squad's kind is chosen afresh
