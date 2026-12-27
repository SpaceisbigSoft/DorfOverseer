"""(0.118g) The ninth game's beast_choke, both runs: the gallery's crossbows were taken from it by the rules for the same beast.

Run 2, day 0.95: "squad_attack ... send The Copper Long Eyes -> replaced 1": the station in the gallery was gone, and on day 8.4 the
beast stood in the tunnel (x110 y156 z137) before empty openings. Run 1, day 0: all six squads called to the barracks in the cycle
that asked for the gallery: "no crossbow squad is free".

    python tests/test_118g_fight_gallery.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
import planner_cavern_choke as K  # noqa: E402

POST = {"x": 106, "y": 158, "z": 137}
BOWS = {"id": 200, "name": "The Copper Long Eyes", "members": 10, "ai_uniform": "Crossbows, metal armor", "power": {"armed": 10, "ranged": 10, "power": 90}}
BEAST = {"id": 19719, "name": "Forgotten Beast", "d": 20}


def ask(squad, before=(), threats=(), **choke):
    s = {"date": {"year": 257, "tick": 202230}, "settings": {}, "civ_alert": True, "others_on_map": {"threats": list(threats)}, "military": {"squads": [squad]},
         "caverns": {"choke": {"state": "ready", "stage": "ready", "post": POST, "barrier": True, "inside": 0, "hatch": True, "hatch_for": "fight", "target": BEAST, **choke}},
         "cavern_way": {"state": "ready", "guard": "bridge", "gate": "closed"}}
    out, notes = list(before), []
    K.choke(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG, caverns_choke_on=True), memory=Memory(), now=abs_tick(s), citizens=97), out, notes)
    return [(p.rule, p.action) for p in out], " ".join(notes)


def kill(squad, *ids):
    return Proposal("squad_attack", {"type": "squad_orders", "squad_id": squad, "kill": list(ids)}, "send", 0)


def posted(got):
    return any(r == "caverns_choke_post" and a["type"] == "squad_station" and a["squad_id"] == 200 for r, a in got)


@test("the squad at the openings keeps its post: no kill order on the beast it waits for, no recall, no call to the barracks; the other squads' stand")
def _():
    there = {**BOWS, "stationed": POST, "sheltering": True, "ai_orders": 1, "orders": 1}
    got, _n = ask(there, [kill(192, 19719), kill(200, 19719), Proposal("squad_recall", {"type": "squad_orders", "squad_id": 200, "clear": True}, "back", 0),
                          Proposal("shelter_squads", {"type": "shelter_squads", "squads": [192, 200], "station": {"x": 1, "y": 1, "z": 1}}, "hide", 0)])
    assert [a for _r, a in got if a["type"] == "squad_orders"] == [{"type": "squad_orders", "squad_id": 192, "kill": [19719]}], got
    assert [a["squads"] for _r, a in got if a["type"] == "shelter_squads"] == [[192]], got


@test("a squad called to the barracks, or sent at that very beast, in this cycle or before, goes to the openings")
def _():
    hide = Proposal("shelter_squads", {"type": "shelter_squads", "squads": [200], "station": {"x": 1, "y": 1, "z": 1}}, "hide", 0)
    got, _n = ask(BOWS, [hide])
    assert posted(got) and not any(a["type"] == "shelter_squads" for _r, a in got), got
    assert posted(ask(BOWS, [kill(200, 19719)])[0])
    assert posted(ask({**BOWS, "sheltering": True, "ai_orders": 1, "orders": 1})[0])
    assert posted(ask({**BOWS, "kill_ids": [19719], "ai_orders": 1, "orders": 1})[0])
    # the hatch still shut: it is opened first, and nobody's order is touched yet
    got, _n = ask(BOWS, [hide], hatch=None, hatch_for=None)
    assert [r for r, _a in got] == ["shelter_squads", "caverns_choke_open"], got


@test("not taken from another enemy, a player's order, its drink, or while another danger can reach the dwarves; the note says which")
def _():
    for squad, before, threats, word in (
            (BOWS, [kill(200, 5)], (), "elsewhere"),
            ({**BOWS, "kill_ids": [5], "ai_orders": 1, "orders": 1}, (), (), "another order"),
            ({**BOWS, "orders": 1}, (), (), "not the AI's"),
            ({**BOWS, "parched": 3}, (), (), "thirsty"),
            ({**BOWS, "sheltering": True, "ai_orders": 1, "orders": 1}, (), ({"id": 7, "can_reach_dwarves": True},), "another danger")):
        got, notes = ask(squad, before, threats)
        assert not posted(got) and [a for _r, a in got if a["type"] != "cavern_choke"] == [p.action for p in before] and word in notes, (word, got, notes)


@test("a squad at the openings is sent at another enemy all the same")
def _():
    there = {**BOWS, "stationed": POST, "sheltering": True, "ai_orders": 1, "orders": 1}
    got, _n = ask(there, [kill(200, 5)])
    assert ("squad_attack", {"type": "squad_orders", "squad_id": 200, "kill": [5]}) in got


if __name__ == "__main__":
    finish()
