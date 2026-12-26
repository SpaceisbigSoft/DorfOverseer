"""(0.117, the joined reading) The bench and the night: a torn result, a switch the slot's older code lacks, a way opened again
when the beast is gone, an older stack's power given up, a new coal on its way to the pile.

    python tests/test_117c_mendA_bench.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

import night_plan  # noqa: E402
import night_queue as Q  # noqa: E402

def names_of(name):
    """A test file's names, its tests not run."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    sys.modules[name] = mod
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


CW = names_of("test_117_cavernscenes_whole")


class Slot:
    name, finished, woke = "S", False, 0

    def __init__(self):
        self.d = {"job": None, "rows": []}

    def step(self, _now):
        if self.d["rows"]:
            self.finished = True
            return
        self.d["rows"].append(1)
        raise AttributeError("'list' object has no attribute 'get'")

    def drop_rest(self, why):
        self.why = why


def night(tmp, slot):
    n = Q.Night.__new__(Q.Night)
    n.state, n.slots, n.stopping, n.phase = Path(tmp) / "night.json", [slot], None, "running"
    n.clock, n.sleep, n.keep = (lambda: 1000.0), (lambda _s: None), (lambda: None)
    n.ended = []
    n.summary, n.over, n.morning = (lambda: n.ended.append(1)), (lambda: n.ended.append(2)), (lambda: n.ended.append(3))
    return n


@test("a torn result of one slot ends neither the others' night nor the taking up again")
def _():
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        s = Slot()
        n = night(tmp, s)
        assert n.run() == 0 and n.ended == [1, 2, 3]

        def torn(_s):
            raise AttributeError("'list' object has no attribute 'get'")
        n.take_up_one = torn
        n.take_up()
        assert "could not be taken up" in s.why


@test("a switch only the queue's own newer code holds is unknown to the slot; a slot with no code yet asks the queue's")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        slot = Path(tmp)
        assert night_plan.known(slot, "gear_afford_on")
        (slot / "brain").mkdir()
        (slot / "brain" / "a.py").write_text('D = {"old_on": True}\n')
        assert night_plan.known(slot, "old_on") and not night_plan.known(slot, "gear_afford_on")


@test("cavern_open: the way open again at the look the beast is gone, a gatherer out already: he was not shut in with it")
def _():
    way = lambda shut, n: {"cavern_way": {"state": "ready", "shut": shut, "beyond": n}}      # noqa: E731
    assert CW.track("cavern_open", lambda d: ({"dead": d > 2}, way(d <= 2, int(d > 2))))[0] == "pass"
    assert CW.track("cavern_open", lambda d: ({"dead": d > 2}, way(d <= 2, 1)))[0] == "fail"


need_lua()
P = names_of("power_world")
BB = names_of("test_111_brook_bench")
PB = names_of("test_112_power_bench")
for f in ("forge_job", "look_power"):                      # (its own locals, for the tests to call)
    assert f"\nlocal function {f}(" in BB.SRC
    BB.SRC = BB.SRC.replace(f"local function {f}(", f"function {f}(")


@test("works_power: the new stack's power refused beside an older one given up: the refusal stands and it is asked again")
def _():
    b = PB.bench()
    lua = b.g.lua
    asked = []
    st = lua.table_from({"works": lua.table_from({"pump": lua.table_from({"stage": "done"}),
                                                 "power": lua.table_from({"stage": "retired", "why": "old", "plan": lua.table_from({"source": "wheel"})})})})

    def step(*_a):
        asked.append(1)
        return lua.table_from({"ok": False, "error": "no wind"})
    w = lua.table_from({"load_state": lambda: st, "step": step})
    run = lua.table_from({})
    look = b.b.look_power
    look(run, w, 100)
    look(run, w, 150)
    assert run.power.refused == "no wind" and run.power.stage is None, dict(run.power)
    look(run, w, 1400)
    assert len(asked) == 2
    st.works.power = lua.table_from({"stage": "digging", "plan": lua.table_from({"source": "wheel", "dig": lua.table_from([])})})
    look(run, w, 1450)
    assert run.power.stage == "digging"
    st.works.power.stage = "retired"
    look(run, w, 1500)
    assert run.power.stage == "retired" and len(asked) == 2


@test("works_job: a new coal on its way to the pile is no fuel taken; one a furnace's job holds is")
def _():
    b = PB.bench()
    lua, W = b.g.lua, b.W
    lua.execute("""local b = ...
      b.df.job_type = {MakeCrafts = 1, StoreItemInStockpile = 2, attrs = {[1] = {type = 5}, [2] = {type = 7}}}
      b.df.job_type_class = {Hauling = 7}
      b.df.specific_ref_type = {JOB = 3}
      b.dfhack.items = b.dfhack.items or {}
      b.dfhack.items.getSpecificRef = function(it, k) return k == 3 and it.job and {data = {job = {job_type = it.job}}} or nil end""", b.b)
    run, w = lua.table_from({}), lua.table_from({})
    b.b.forge_job(run, w, 10)
    for n, (job, want) in enumerate(((2, 0), (1, 1), (None, 2))):
        it = W.item("BAR", 200 + n, "COAL:CHARCOAL")
        it.flags.in_job, it.job = True, job
        b.b.forge_job(run, w, 60 + n)
        assert it.flags.forbid and run.job.fuel == want, (job, run.job.fuel)


if __name__ == "__main__":
    finish()
