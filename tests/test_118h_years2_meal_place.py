"""(0.118h years2) A stack of meals that rots is told with how long it lay there and where it lay before.

27 Dec, five new forts: 38 whole stacks rotted in the kitchens, 33 of them 20 to 165 days old, though one left there rots
in 16 to 18 days: whether they came back from a pile, or lay in another way, no line said.

    python tests/test_118h_years2_meal_place.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import test_116c_late_food as L  # noqa: E402
from harness import RESULTS, test, finish  # noqa: E402
RESULTS.clear()


@test("lua: carried from a pile to the kitchen, rotten there")
def t1():
    W, look = L.stacks()
    W.add(3, 30, 5)
    m = W.add(1, 16, 5)
    assert look() == [] and look(100) == []
    m.x, m.shop = 50, True                                             # (from the pile to the kitchen)
    assert look(2) == [] and look(14) == []
    m.flags.rotten = True
    g = look()[0]
    assert g["id"] == 1 and g["days"] == 117 and g["was"]["here"] == 14, g
    assert g["was"].get("prior") and g["was"]["prior"] != g["was"]["place"], g


@test("the log's words")
def t2():
    s, m = copy.deepcopy(L.BASE), L.Memory()
    s["food_store"]["stacks_gone"] = [{"id": 1, "n": 16, "days": 142, "ago": 3, "now": {"place": "Kitchen", "rot": 6, "flags": "rotten"},
                                       "was": {"place": "Kitchen", "x": 1, "y": 2, "z": 3, "rot": 167, "here": 14, "prior": "barrel, Stockpile"}}]
    L.FO.note_food(s, m, L.CFG)
    got = L.FO.stacks_words(s, {})
    assert "rot 167, there for 14 day(s), before that: barrel, Stockpile" in got, got


if __name__ == "__main__":
    finish()
