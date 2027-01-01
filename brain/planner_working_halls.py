"""Siting hints for an ordinary workshop which has lost its building slot."""
from __future__ import annotations

from design_rules import mix_of, nearest_preset
from digest import _d
from planner_config_base import PART as BASE_CONFIG

CLEAN = frozenset({"Kitchen", "Craftsdwarfs"})
INDUSTRIAL = frozenset({"Smelter", "MetalsmithsForge"})
HIGH = 50  # Guess where the slider should begin to favor this kind of room.


def hint(s: dict, cfg: dict, action: dict, shops: list[str]) -> dict:
    if not cfg.get("working_halls_on", True) or s.get("civ_alert") or s.get("_crisis") or len(shops) != 1:
        return {}
    if any(action.get(key) for key in ("urgent", "need", "mood", "ruler", "grand")):
        return {}
    shop = shops[0]
    if shop not in CLEAN | INDUSTRIAL:
        return {}
    traits = _d(_d(s.get("settings")).get("traits"))
    mixed = mix_of(traits)
    preset = mixed[0][0] if mixed else nearest_preset(traits)
    industrious = traits.get("industriousness")
    verticality = traits.get("verticality")
    civic = shop in CLEAN and (preset == "Merchant city" or type(industrious) is int and industrious >= HIGH)
    stack = preset == "Deep mine" or type(verticality) is int and verticality >= HIGH
    if not (civic or stack):
        return {}
    work = _d(action.get("work"))
    out = {"civic": civic, "stack": stack}
    if type(work.get("level")) in (int, float):
        out["level"] = work["level"]
    scan_ticks = cfg.get("entrance_scan_ticks")
    if type(scan_ticks) is int and scan_ticks > 0 and scan_ticks != BASE_CONFIG["entrance_scan_ticks"]:
        out["scan_ticks"] = scan_ticks
    return out


def dance_layout(s, ctx, proposals, notes) -> None:
    if not ctx.cfg.get("working_halls_on", True):
        return
    for proposal in proposals:
        a = proposal.action
        if a.get("type") in {"public_tavern", "tavern_drink", "seats_mend"}:
            proposal.action = dict(a, dance_floor=True)
