"""The six fort types side by side: soldiers, workers and leisure at 40, 80, 120 and 200 adults, by the planner's own rules.

    python tools/fort_types.py [--before]

A calm fort in good health, half of its civilians badly missing friends, a library with six scholars. `--before`: 0.113's 45%
for every fort, and the presets as they were (no Militarism in the Merchant city and the Deep mine)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

SIZES = (40, 80, 120, 200)
OLD = {"Merchant city": 0, "Deep mine": 0}


def fort(preset: str, adults: int, soldiers: int, before: bool = False) -> dict:
    from design_rules import PRESET_SLIDERS
    traits = dict(PRESET_SLIDERS[preset])
    if before and preset in OLD:
        traits["militarism"] = OLD[preset]
    total, lonely = adults + adults // 25, (adults - soldiers) // 2
    return {"date": {"year": 255, "tick": 50000}, "civ_alert": False, "settings": {"traits": traits},
            "dwarves": {"total": total, "adults": adults, "in_squads": soldiers, "stress": {}, "off_work": {}},
            "military": {"soldiers": soldiers, "soldiers_all": soldiers, "squads": []},
            "others_on_map": {"threats_that_can_reach_dwarves": 0},
            "society": {"recreation": {"members": 0}},
            "needs": {"stressed": [], "needs": {"BeWithFriends": {"badly": lonely, "badly_soldiers": 0}}}}


def row(preset: str, adults: int, before: bool = False) -> dict:
    """What the rules settle on: soldiers wanted and allowed, the floor, civilians at leisure, who works."""
    import planner  # noqa: F401
    import features
    features.load()
    from planner_core import PLANNER_CONFIG, Memory, Proposal
    from planner_fort_type import study_most, workers_share
    from planner_friends import table
    from planner_military_squads import civilian_cap, soldiers_wanted
    from planner_society import _recreation_rule
    from planner_workforce import settle
    cfg = dict(PLANNER_CONFIG, gear_floor_by_type_on=not before)
    if before:
        cfg["friends_places_on"] = True          # (0.118 ended them in three of the types)
    s = fort(preset, adults, 0, before)
    want = soldiers_wanted(s, s["dwarves"]["total"], cfg)
    s = fort(preset, adults, want, before)
    ps, notes = [], []
    _recreation_rule(s, cfg, [], ps, Memory())
    table(s, cfg, ps, notes)
    ps.append(Proposal("taverns_study", {"type": "study_term", "max": min(study_most(s, cfg), 3), "days": 14}, "", 7))
    settle(s, cfg, ps, notes)
    act = {p.action["type"]: p.action for p in ps}
    friends = act.get("recreation", {}).get("friends", 0)
    study = act.get("study_term", {}).get("max", 0)
    mil = s["settings"]["traits"].get("militarism", 0)
    return {"soldiers": want, "cap": civilian_cap(s, cfg), "floor": round(100 * workers_share(s, cfg)), "friends": friends,
            "study": study, "leisure": friends + study, "workers": adults - want - friends - study,
            "free_days": min(int(cfg["freetime_most"]), adults // int(cfg["freetime_one_in"]), want),
            "rest": "one squad in three, by need" if mil >= cfg["train_rotate_below_militarism"] else "half the squads, by turns"}


def main() -> None:
    from design_rules import PRESET_SLIDERS
    before = "--before" in sys.argv
    print("| Type | Floor of workers | " + " | ".join(f"{n} adults" for n in SIZES) + " |\n|---" * 1 + "|---|" + "---|" * len(SIZES))
    for p in PRESET_SLIDERS:
        rows = [row(p, n, before) for n in SIZES]
        print(f"| {p} | {rows[0]['floor']}% | " + " | ".join(f"{r['soldiers']} / {r['workers']} / {r['leisure']}" for r in rows) + " |")
    print("(soldiers / at work / workers at leisure)")
    if "-v" in sys.argv:
        for p in PRESET_SLIDERS:
            print(p, row(p, 80, before))


if __name__ == "__main__":
    main()
