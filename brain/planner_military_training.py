"""planner_military_training (106 gear, split out of planner_military): the
squads' routines. With `gear_on` planner_gear_train's rules run (Constant
training, rests on Ready); off, the rules as they stood in 0.105.152."""

from __future__ import annotations

from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_military_squads import *  # noqa: F401,F403
from planner_military_squads import _training_rotation

__all__ = ["training_rules"]


def training_rules(s: dict, memory, cfg: dict, rules_: dict, traits: dict, citizens: int, squads: list,
                   routines: list, any_reach: bool, proposals: list) -> bool:
    """The routines' proposals; returns `many_idle` (the drafting reads it)."""
    if cfg.get("gear_on", True) and cfg.get("gear_ready_on", True):
        from planner_gear_train import train_rules
        return train_rules(s, memory, cfg, rules_, traits, citizens, squads, routines, any_reach, proposals)
    train_to = next((r for r in routines if "staggered" in r.lower()), None) or \
        next((r for r in routines if "training" in r.lower()), None)
    small = citizens < cfg["train_min_citizens"]
    off = next((r for r in routines if "off duty" in r.lower()), None)
    if rules_["train_squads"] and not any_reach and small and off:
        # A small fort needs every pair of hands: a squad the AI put on
        # training goes back to work until the fort has grown (yours stay)
        for q in squads:
            if (q["id"] in memory.squads_trained and q["id"] not in memory.squads_rested
                    and not q.get("ai_orders") and "off duty" not in str(q.get("routine") or "").lower()):
                proposals.append(Proposal("train", {"type": "squad_routine", "squad_id": q["id"], "routine": off},
                                          f"{q.get('name') or 'a squad'}: only {citizens} dwarves, every pair of "
                                          f"hands is needed: off duty until the fort has {cfg['train_min_citizens']}", 4))
    rotating = set()
    # (0.83) with many idle hands every squad trains: the rotation exists to
    # keep hands at work, and they would sit idle anyway
    # (0.105.82) not while the soldiers badly miss what only time off gives (B,
    # 23 Nov: 20-34% truly idle civilians kept all 4 squads on constant
    # training; 20 of 20 dwarves missing drink and 13 of 13 merriment were
    # soldiers, 28 miserable, dwarves strangling dwarves): idle civilians gain
    # nothing from more training, the soldiers lose every hour off
    # (0.105.97) nor while a fifth of them badly miss friends (in an unhappy
    # fort), drink or prayer (planner_leisure.company_short)
    from planner_leisure import soldiers_short_of_leisure, company_short
    many_idle = (idle_hands(s, memory, cfg) and not soldiers_short_of_leisure(s, cfg)
                 and not company_short(s, cfg))
    if (rules_["train_squads"] and not any_reach and train_to and off and not small and not many_idle
            and traits.get("militarism", 0) < cfg["train_rotate_below_militarism"]):
        # (0.100) the rotation trains on "Constant training": "Staggered" has
        # DF's own 3-month blocks, which fought the monthly turns (uniforms off and on)
        rotate_to = next((r for r in routines if "constant" in r.lower() and "training" in r.lower()), None)
        rotating = _training_rotation(s, memory, squads, rotate_to or train_to, off, cfg, proposals)
    # (0.104.59) while many badly want to train, "Staggered training" (DF's own
    # months off) isn't enough: the AI's squads go on constant training
    # (Enxah, summer y74: MartialTraining 31 badly, Fight 24, squads 26 and 46
    # staggered while the idle-hands path skipped the rotation)
    constant = next((r for r in routines if "constant" in r.lower() and "training" in r.lower()), None)
    cit_n = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    # (0.105.82) the soldiers' own longing when the report counts it (as the rotation, 0.105.81)
    mtd = _d(_d(_d(s.get("needs")).get("needs")).get("MartialTraining"))
    mts = mtd.get("badly_soldiers")
    mt_badly = int(mts if isinstance(mts, int) and not isinstance(mts, bool) else (mtd.get("badly") or 0))
    train_all = mt_badly >= max(5, cit_n * cfg["train_all_share"])
    if train_all and constant:
        train_to = constant
    staggered = next((r for r in routines if "staggered" in r.lower()), None)
    keen_n = int(_d(s.get("needs")).get("keen_civilians") or 0)
    starved = [x for x in _l(_d(s.get("needs")).get("starved_soldiers")) if isinstance(x, dict)]
    if rules_["train_squads"] and not any_reach and train_to and traits.get("militarism", 0) > -50 and not small:
        # the AI's squads: trained or made by it, or wearing a uniform it set
        # (Enxah's 26 and 46 wear the AI's uniform; its memory of training
        # them was lost on a reload)
        ai_squads = (set(memory.squads_trained) | set(getattr(memory, "squads_made", None) or [])
                     | {q.get("id") for q in squads if q.get("ai_uniform")})
        for q in squads:
            if q.get("id") in rotating:
                continue
            if (q.get("members") or 0) > 0 and "off duty" in str(q.get("routine") or "").lower():
                if q["id"] in memory.squads_trained and q["id"] not in memory.squads_rested:
                    continue          # the AI trained it before and you sent it off duty: your call
                # (0.105.99) a squad the rotation rested keeps its month off even
                # on a cycle the rotation doesn't run (a threat seen a moment,
                # idle hands): E, 24 Nov, squads 191/210/217/219 sent off duty
                # and put back on staggered training every few minutes
                ra = getattr(memory, "rested_at", None)
                t_r = ra.get(str(q["id"])) if isinstance(ra, dict) else None
                if (isinstance(t_r, int) and q["id"] in memory.squads_rested and not small and len(squads) > 1
                        and 0 <= abs_tick(s) - t_r < cfg.get("train_rest_month_ticks", 28 * 1200)):
                    continue
                proposals.append(Proposal("train", {"type": "squad_routine", "squad_id": q["id"], "routine": train_to},
                                          f"{q.get('name') or 'a squad'} sits off duty: put it on {train_to.lower()}", 4))
            elif (train_all and constant and (q.get("members") or 0) > 0 and q.get("id") in ai_squads
                  and not q.get("ai_orders") and "staggered" in str(q.get("routine") or "").lower()):
                proposals.append(Proposal("train", {"type": "squad_routine", "squad_id": q["id"], "routine": constant},
                                          f"{mt_badly} dwarves badly want to train: {q.get('name') or 'a squad'} "
                                          f"goes from staggered to {constant.lower()}", 4))
            elif (not train_all and staggered and (q.get("members") or 0) > 0 and q.get("id") in ai_squads
                  and not q.get("ai_orders") and "constant" in str(q.get("routine") or "").lower()
                  and keen_n < cfg["soldier_swap_keen_min"] and len(starved) >= cfg["staggered_starved_min"]
                  and traits.get("militarism", 0) < cfg["train_rotate_below_militarism"]):
                # (0.104.72) the training wanted is met, the civilians' too, and
                # the soldiers miss everything else: DF's staggered months off
                proposals.append(Proposal("train", {"type": "squad_routine", "squad_id": q["id"], "routine": staggered},
                                          f"training is met and {len(starved)} soldiers badly miss other things: "
                                          f"{q.get('name') or 'a squad'} goes to {staggered.lower()} (months off by turns)", 5))

    # (0.105.54, "fight back") enemies about: a squad sitting off duty that
    # isn't sent or posted goes on training, whatever the fort's size or
    # Militarism: on duty the soldiers wear their uniform and pick up the
    # gear the gap rules hand out (off duty they put it away), and they
    # train at the barracks instead of hiding with the civilians. The AI's
    # own rests end here too; one the player sent off duty stays theirs
    if rules_["train_squads"] and any_reach and train_to:
        for q in squads:
            if (q.get("id") is not None and (q.get("members") or 0) > 0
                    and "off duty" in str(q.get("routine") or "").lower() and not q.get("ai_orders") and not (q.get("orders") or 0) and not q.get("sheltering")
                    and not (q["id"] in memory.squads_trained and q["id"] not in memory.squads_rested)):
                proposals.append(Proposal("train", {"type": "squad_routine", "squad_id": q["id"],
                                                    "routine": train_to},
                                          f"enemies can reach the dwarves and {q.get('name') or 'a squad'} sits off "
                                          f"duty: on {train_to.lower()} (in uniform and armed, ready at the "
                                          "barracks)", 2))
    return many_idle
