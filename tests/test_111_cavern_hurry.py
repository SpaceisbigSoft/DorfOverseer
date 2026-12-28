"""(0.111 5.8, 5.9) The three cavern scenes on the bench in minutes: lua/ai-scenario-hurry.lua on a small faked game, the bench's
side of it, and the gallery beside a tunnel of eight tiles (fort B's).

    python tests/test_111_cavern_hurry.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402

SIM = r"""
local src, W = ...
local env = setmetatable({}, {__index = _G})
env.dfhack = {}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(_, d) return W.way or d end} end
    if n == 'ai-cavern-way' then return {SITE_KEY = 'w', plan_cells = function(p) return p.cells end} end
    if n == 'ai-choke' then return {GAME = {load = function() return {site = W.gallery} end}, parts = function(s) return s end} end
    error('no ' .. n)
end
assert(load(src, 'ai-scenario-hurry', 't', env))()
local G = env.GAME
local function k(p) return p.x .. ',' .. p.y .. ',' .. p.z end
G.run = function(name, p)
    table.insert(W.ran, name .. ' ' .. k(p))
    local t = W.t[k(p)]
    if name == 'dig-now' and t.mark == 'd' then t.shape, t.mark = 'FLOOR', nil
    elseif name == 'dig-now' and t.mark == 's' and not t.smoothed then t.smoothed, t.mark = true, nil end      -- (it carves nothing)
    if name == 'build-now' then W.bld[k(p)] = W.no_item and 'planned' or 'built' end
end
G.info = function(p) local t = W.t[k(p)]; return t and {shape = t.shape, smoothed = t.smoothed, material = 'STONE'} end
G.folk = function() return W.folk end
G.jobs = function(want) local out = {}; for _, j in ipairs(W.jobs) do if want[k(j.p)] and not j.gone then table.insert(out, {job = j, kind = j.kind, at = want[k(j.p)]}) end end return out end
G.mark = function(r) W.t[k(r.at)].mark = r.kind == 'Dig' and 'd' or 's'; r.job.gone = true; return true end
G.marked = function(p) return W.t[k(p)] and W.t[k(p)].mark ~= nil end
G.unmark = function(p) W.t[k(p)].mark = nil end
G.carve = function(p) W.t[k(p)].shape = 'FORTIFICATION'; return true end
G.unsuspend = function(j) j.suspended = nil end
G.built = function(p) return W.bld[k(p)] ~= 'planned' end
G.greats = function() return W.greats end
G.vanish = function(u) u.gone = true end
return env
"""


class Scene:
    def __init__(self):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = L = LuaRuntime(unpack_returned_tuples=True)
        t = lambda **k: L.table_from(k)      # noqa: E731
        p = lambda x: t(x=x, y=1, z=5)      # noqa: E731
        self.W = t(ran=L.table_from([]), folk=L.table_from({}), bld=L.table_from({"9,1,5": "planned"}), greats=L.table_from([t(name="Alu")]),
                   way=t(plan=t(cells=L.table_from([p(1), p(2), p(9)]))),
                   gallery=t(passage=L.table_from([]), gallery=L.table_from([p(3)]), slits=L.table_from([p(4), p(5)])))
        self.W.t = L.table_from({f"{x},1,5": t(shape="WALL") for x in range(1, 12)})
        self.W.jobs = L.table_from([t(kind="Dig", p=p(1)), t(kind="Dig", p=p(11)), t(kind="ConstructBuilding", p=p(9), suspended=True)])
        self.E = L.execute(SIM, (ROOT / "lua" / "ai-scenario-hurry.lua").read_text(encoding="utf-8"), self.W)
        self.T = t(plain_name=lambda u: u.name)

    def do(self, what="way", dry=False, clear=False):
        return self.E.stage(self.lua.table_from({"what": what, "clear": clear}), dry, self.T)


@test("hurry: what the AI ordered at the scene is dug and built at once, what others ordered is not; a tile somebody stands on waits; dry: nothing")
def _():
    f = Scene()
    r = f.do(dry=True, clear=True)
    assert r.left == 2 and len(list(f.W.ran.values())) == 0 and f.W.greats[1].gone is None and r.removed[1] == "Alu"
    f.W.folk["1,1,5"] = True
    r = f.do(clear=True)
    assert (r.dug, r.built, r.left) == (0, 1, 1) and f.W.greats[1].gone, dict(r)
    f.W.folk = f.lua.table_from({})
    r = f.do()
    assert r.dug == 1 and f.W.t["1,1,5"].shape == "FLOOR" and f.W.t["11,1,5"].shape == "WALL" and f.W.t["2,1,5"].shape == "WALL", dict(r)
    f.W.no_item = True
    assert f.do().left == 1


@test("hurry: the gallery's openings are smoothed, and carved when the AI has them carved, never before")
def _():
    f = Scene()
    f.W.jobs = f.lua.table_from([])
    f.W.t["4,1,5"].mark = "s"
    assert f.do("choke").dug == 1 and f.W.t["4,1,5"].smoothed and f.W.t["4,1,5"].shape == "WALL"
    f.do("choke")
    assert f.W.t["4,1,5"].shape == "WALL"
    f.W.t["4,1,5"].mark = "s"
    assert f.do("choke").dug == 1 and f.W.t["4,1,5"].shape == "FORTIFICATION" and f.W.t["4,1,5"].mark is None
    f.W.way = None
    assert f.do("choke").wait


@test("the bench asks for it while it waits for the scene, twice a game day at most and never after the staging; each scene has it and is short")
def _():
    for name in ("cavern_open", "beast_choke", "beast_drop"):
        sc = SD.SCENARIOS[name]
        assert sc["when"]["hurry"] and sc["when"]["days"] <= (45 if name == "beast_drop" else 35) and sc["days"] <= 14, name
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=lambda *_a: None)
            assert r["outcome"] == how, (name, how, r["reasons"])
    import scenario_bench
    slot = SF.FakeSlot("beast_choke", "pass")
    scenario_bench.Play(slot, "beast_choke", None, None, clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None).run()
    n = slot.calls.index("beast_cavern")
    assert 3 <= slot.calls[:n].count("hurry") <= 2 * 3 + 2 and "hurry" not in slot.calls[n:], slot.calls


@test("a gallery beside fort B's tunnel of eight tiles: three openings, whole rock round it, three tiles left before the door; twelve tiles: four")
def _():
    from test_110_caverns_choke import Way
    for length, n in ((8, 3), (12, 4)):
        f = Way(length=length)
        assert f.do("build")["ok"], length
        p = f.env.parts(f.W.store.site)
        slits = [(c.x, c.y) for c in p.slits.values()]
        assert len(slits) == n and max(x for x, _y in slits) + 3 < 10 + length, slits
        assert len(list(p.gallery.values())) == 2 * n
    assert "tiles long" in Way(length=7).do("build")["error"]


if __name__ == "__main__":
    finish()
