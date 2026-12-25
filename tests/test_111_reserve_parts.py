"""(0.111 reserve) A new well's parts by buildingplan's own list, on real reports.
    python tests/test_111_reserve_parts.py"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
from planner_wells import _well_parts  # noqa: E402
import features  # noqa: E402

features.load()


def state(name):
    s = json.load(gzip.open(ROOT / "tests" / "fixtures" / "f106" / "states" / f"{name}.json.gz"))
    s = s.get("state", s)
    s["orders"] = []
    s["stocks"].update(mechanisms_free=0, chains_free=0, blocks_free=0)
    s["supplies"].update(buckets=0, ropes=0)
    s["stocks"]["wood"] = 50
    s["buildings"]["workshops"].update(Mechanics=1, Masons=1, Carpenters=1)
    return s


def orders(s, **cfg):
    wells = [p for p in s["projects"]["open"] if p.get("kind") == "well"]
    p, n = [], []
    _well_parts(s, None, {**PLANNER_CONFIG, **cfg}, wells, p, n)
    return {x.action["recipe"]: x.action["amount"] for x in p if x.action.get("recipe")}


@test("a placed well that wants one mechanism: a mechanism alone is made, no second chain, bucket or block (A, autumn 250; the "
      "first game of 0.110); switched off: by the stock, all four")
def _():
    s = state("a-y250-autumn")
    assert orders(s) == {"mechanisms": 1}, orders(s)
    off = orders(s, water_well_parts_on=False)
    assert {"mechanisms", "stone_blocks", "wooden_bucket"} <= set(off) and off["mechanisms"] == 1


@test("twelfth in buildingplan's queue: enough for those ahead of it, six at most; a free one is not enough then")
def _():
    s = state("a-y250-autumn")
    row = next(b for b in s["planned"]["list"] if b["kind"] == "Well")
    row["items"][3]["queue"] = 4
    s["stocks"]["mechanisms_free"] = 1
    assert orders(s) == {"mechanisms": 4}
    row["items"][3]["queue"] = 12
    assert orders(s) == {"mechanisms": 6}


@test("a second well still being dug, a list cut short, words it can't read: the stock is asked as before; a placed well gone "
      "from a whole list has its parts")
def _():
    s = state("c-y250-winter")
    assert "stone_blocks" in orders(s), "project 7 is still a dig"
    s = state("a-y250-autumn")
    pl = s["planned"]
    pl["list"] = [b for b in pl["list"] if b["kind"] != "Well"]
    pl["n"] = len(pl["list"])
    assert orders(s) == {}
    pl["n"] += 1
    assert "mechanisms" in orders(s)
    s = state("a-y250-autumn")
    next(b for b in s["planned"]["list"] if b["kind"] == "Well")["items"][0]["want"] = "Block (any)"
    assert "stone_blocks" in orders(s)


if __name__ == "__main__":
    finish()
