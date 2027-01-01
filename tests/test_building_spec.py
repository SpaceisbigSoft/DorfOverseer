"""The building spec: what each slider asks of the fort's plan, and how they mix (the owner, 1 Jan 2027)."""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
import building_spec as BS  # noqa: E402
import design_rules  # noqa: E402
import planner_grandplan as PG  # noqa: E402
from harness import finish, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

TYPES = design_rules.PRESET_SLIDERS


@test("every choice of the spec is one the composer knows, every slider of the types has one")
def _():
    for name, sides in BS.SPEC.items():
        for rows in sides.values():
            for gene, values, say in rows:
                assert set(values) <= set(PG.GENES[gene]) and say, (name, gene, values)
    assert {k for t in TYPES.values() for k in t} <= set(BS.SPEC)
    for h, ways in BS.AVOID.items():
        assert h in PG.GENES["heart"] and set(ways) <= set(PG.GENES["ways"])


@test("one slider has its first wishes; two share the plan, the stronger having more of it")
def _():
    c = BS.claims({"militarism": 100})
    assert {v["by"] for v in c.values()} == {"militarism"} and c["ways"]["values"] == ("cross",)
    c = BS.claims({"piety": 100, "militarism": 90})
    by = [v["by"] for v in c.values()]
    assert by.count("piety") and by.count("militarism") and c["heart"]["by"] == "piety" and c["ways"]["by"] == "militarism", c
    assert BS.claims({"piety": 19, "trade": "x", "greed": None}) == {} and BS.claims(None) == {}


@test("where two agree they firm it up; a mixed fort of each pair of types has features of both")
def _():
    a, b = BS.claims({"trade": 60})["heart"], BS.claims({"trade": 60, "outsiders": 50})["heart"]
    assert b["values"] == ("street",) and b["with"] == ["outsiders"] and b["force"] > a["force"]
    for x in TYPES:
        for y in TYPES:
            if x < y:
                mix = {k: (TYPES[x].get(k, 0) + TYPES[y].get(k, 0)) * 0.65 for k in {*TYPES[x], *TYPES[y]}}
                by = {n for v in BS.claims(mix).values() for n in [v["by"]] + v["with"]}
                for t in (x, y):
                    assert any(abs(TYPES[t].get(n, 0)) >= 40 and TYPES[t][n] * mix[n] > 0 for n in by if n in TYPES[t]), (x, y, by)


@test("a heart and ways that leave no room for homes are never both wished for")
def _():
    import itertools
    for a, b in itertools.combinations([(s, v) for s in BS.SPEC for v in (100, -100)], 2):
        if a[0] != b[0]:
            c = BS.claims(dict([a, (b[0], b[1] * 0.9)]))
            if "heart" in c and "ways" in c:
                for h in c["heart"]["values"]:
                    assert c["ways"]["values"] and not set(c["ways"]["values"]) & set(BS.AVOID.get(h, ())), (a, b, c)


@test("the weights: within 0 to 9, easing softens them, the AI's picks stand over all and only those on the menu")
def _():
    for t in TYPES.values():
        for row in BS.lean(t, PG.GENES).values():
            assert all(0 <= w <= 9 for w in row.values()) and max(row.values()) > 0
    firm, soft = (BS.lean({"piety": 100}, PG.GENES, None, e)["heart"] for e in (0, 2))
    assert firm["nave"] > soft["nave"] > 1 and firm["street"] < soft["street"]
    got = BS.lean({"piety": 100}, PG.GENES, {"heart": "well", "ways": "magic", "x": "y", "width": 3})
    assert got["heart"] == {v: 9.0 if v == "well" else 0.0 for v in PG.GENES["heart"]} and got["width"]["3"] == 9.0 and got["ways"]["loop"] > 1
    assert BS.lean({}, PG.GENES)["symmetry"]["free"] < 1


def ask(citizens, mem, step="compose", **cfg):
    ctx = SimpleNamespace(memory=mem, cfg=dict(PLANNER_CONFIG, grandplan_on=True, **cfg), traits={"piety": 100}, citizens=citizens, rules={}, now=100000)
    s = {"grand_plan": {"step": step}, "civ_alert": False, "others_on_map": {"threats": []}, "dwarves": {"total": 12, "adults": 12}, "entrances": {}}
    out = []
    PG.plan_rule(s, ctx, out, [])
    return [p.action for p in out]


@test("off as shipped; on, the plan is drawn from the first migrants on; refused, it asks less firmly at once, three times")
def _():
    m = Memory()
    m.ext = {}
    assert PLANNER_CONFIG["grandplan_spec_on"] is False and ask(12, m) == [] and ask(9, m, grandplan_spec_on=True) == []
    eases = []
    a = ask(12, m, grandplan_spec_on=True)
    while a:
        eases.append(a[0]["ease"])
        PG.record(a[0], {"ok": False, "error": "no place for a plan: rock"}, m, 1)
        a = ask(12, m, step="none", grandplan_spec_on=True)
    assert eases == [0, 1, 2, 3], eases


finish()
