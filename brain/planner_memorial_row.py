"""Add named placements to the ordinary burial and slab actions."""

CONFIG = {"memorial_row_on": True}


def offer(s, ctx, proposals, notes):
    if (ctx.cfg.get("memorial_row_on", CONFIG["memorial_row_on"]) and (ctx.traits.get("piety") or 0) >= 40
            and (s.get("memorial_rows") or {}).get("free_tombs")) and not any(
            p.action.get("type") == "entomb_dead" for p in proposals):
        from planner_core import Proposal
        from planner_welfare import burial_assign_due

        n = burial_assign_due(s, ctx.cfg)
        if n:
            proposals.append(Proposal("burial_assign", {"type": "entomb_dead", "max": min(n, 5)},
                                      "give the fort's reachable dead their places in the tombs", 3))


def placements(s, ctx, proposals, notes):
    if not ctx.cfg.get("memorial_row_on", CONFIG["memorial_row_on"]):
        return
    # Normalization supplies an empty section for saves from an older bridge.
    if not isinstance((s.get("memorial_rows") or {}).get("recesses_planned"), int):
        return
    piety = (ctx.traits.get("piety") or 0) >= 40
    military = (ctx.traits.get("militarism") or 0) >= 50
    for proposal in proposals:
        action = proposal.action
        kind = action.get("type")
        if kind == "place_slabs" and (piety or military):
            action["memorial_row"] = {"piety": piety, "military": military}
        elif (kind == "entomb_dead" and piety) or (kind == "start_project" and
                ((piety and action.get("kind") == "tombs") or (military and action.get("kind") == "barracks"))):
            action["memorial_row"] = True
