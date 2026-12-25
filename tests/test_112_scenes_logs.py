"""(0.112) What the logs of the third bench game (fort B, 25 Dec 2026) showed beside its verdicts: goods in the workshops
never asked for (a rule stopped 19 times by its own yes-or-no field), and a patient's drink five days on the way.

    python tests/test_112_scenes_logs.py
"""
from __future__ import annotations

import ast
import sys

from harness import ROOT, finish, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from planner import Memory, Proposal, select  # noqa: E402


def borrow(name: str) -> dict:
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return space


H = borrow("test_110_health_people")


@test("select: carry_first with shops = true (yes, the workshops' goods too) passes the limits; a level's list of shops is counted as before")
def _():
    p = Proposal("carry_first", {"type": "carry_first", "shops": True}, "296 haul jobs wait", 6)
    allowed, held = select([p], H["real"](), Memory())
    assert allowed == [p] and not any("limits' check failed" in h for h in held), held
    m = Memory()
    m.shops_started = {"Still": 2}
    lvl = Proposal("workshops", {"type": "start_project", "kind": "workshops", "shops": ["Still"]}, "a level", 6)
    _allowed, held = select([lvl], H["real"](), m)
    assert any("Still" in h and "twice already" in h for h in held) or m.shops_started["Still"] != 2, (held, m.shops_started)


@test("wounded_first: a drink for a parched patient in bed goes behind the bleeding; one not thirsty, or already served, is left")
def _():
    env, w, t = H["world"]("ai-wounded")
    env.df.job_type[4] = "GiveWater"
    a, b, c = (w.unit(i, 60, t({"care": True})) for i in (1, 2, 3))
    bled = w.unit(4, 5, t({"care": True, "bleeds": True}))
    for u, thirst in ((a, 35837), (b, 9000), (c, 40000)):
        u.counters2 = t({"thirst_timer": thirst})
    w.job(10, 4, a), w.job(11, 4, b), w.job(12, 4, c, "Urist"), w.job(13, 1, bled)
    assert env.report().first == 2
    assert env.first(t({})).ok and list(w.first.values()) == [13, "|", 10], list(w.first.values())


@test("wounded_first: a GiveWater job that names its patient by another ref than UNIT_PATIENT is found, its carrier never taken for him")
def _():
    env, w, t = H["world"]("ai-wounded")
    env.df.job_type[4] = "GiveWater"
    env.df.general_ref_type.UNIT_WORKER = 2
    a, b = w.unit(1, 60, t({"care": True})), w.unit(2, 5, t({}))
    a.counters2, b.counters2 = t({"thirst_timer": 30000}), t({"thirst_timer": 30000})
    j = w.job(10, 4, None)
    j.general_refs = env.table.pack(env.setmetatable(t({"unit_id": 2, "k": 2}), t({"__index": t({"getType": lambda r: r.k})})),
                                    env.setmetatable(t({"unit_id": 1, "k": 7}), t({"__index": t({"getType": lambda r: r.k})})))
    assert env.report().first == 1
    j.general_refs = env.table.pack(env.setmetatable(t({"unit_id": 2, "k": 2}), t({"__index": t({"getType": lambda r: r.k})})))
    assert env.report().first == 0


if __name__ == "__main__":
    finish()
