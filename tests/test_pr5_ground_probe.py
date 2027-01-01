"""P5's numbered scenes through the offline scenario launcher."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import sys

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("every P5 scene writes numbered evidence through the ordinary dry-run command")
def _():
    from scenario_bench import SCENARIOS, main

    scenes = {name: sc for name, sc in SCENARIOS.items() if sc.get("probe_code", "").startswith("P5.")}
    assert len(scenes) == 17, list(scenes)
    assert {sc["probe_code"] for sc in scenes.values()} == {f"P5.{i}" for i in range(1, 18)}
    for name, sc in scenes.items():
        for play, word, code in (("pass", "SHOWN", 0), ("fail", "NOT SHOWN", 1), ("void", "VOID", 2)):
            out = StringIO()
            with redirect_stdout(out):
                rc = main(["dry-run", "--scenario", name, "--play", play])
            text = out.getvalue()
            result = json.loads(text[text.find("{"):])
            assert rc == code and result["dry_run"] is True, (name, result)
            assert result["probe_code"] == sc["probe_code"]
            assert result["probe_line"].startswith(f"{sc['probe_code']} {word}:")
            assert "samples=" in result["probe_line"] and "Offline fixture" in result["probe_line"]
            assert result["checkpoint"]
            if play == "void":
                assert "ground fixture precondition" in result["probe_line"]
            if name == "p5_cut_reload" and play != "void":
                assert result["pending_checkpoint"] and result["reloads"] == 1
            if name == "p5_kit" and play != "void":
                assert result["pending_checkpoint"] and result["reloads"] == 1
                assert result["probe_facts"]["kit_identity"]["unit"] == result["staged"]["kit_unit"]


@test("an unstageable P5 trial leaves its own VOID while the batch starts a separate next copy")
def _():
    import scenario_bench as bench
    from scenario_fake import play

    names = ["p5_enemy_works", "p5_repair"]
    seen = []
    with TemporaryDirectory(prefix="dfai-pr5-batch-") as tmp:
        path = Path(tmp)

        def popen(cmd):
            name = cmd[cmd.index("--scenario") + 1]
            assert "--check-for" not in cmd
            seen.append(name)
            result = play(name, "void" if name == names[0] else "pass", log=lambda *_: None)
            Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps(result), encoding="utf-8")
            return SimpleNamespace(wait=lambda *_: 0)

        a = SimpleNamespace(slot_dir=str(path / "slot"), game_dir=str(path / "game"), save="B", out_dir=str(path / "results"),
                            args=None, days=None)
        with redirect_stdout(StringIO()):
            assert bench.one_slot(a, names, popen) == 2
        runs = json.loads(next((path / "results").glob("*/batch.json")).read_text(encoding="utf-8"))["runs"]
        assert seen == names
        assert runs[0]["probe_line"].startswith("P5.9 VOID:") and runs[1]["probe_line"].startswith("P5.10 SHOWN:")
        assert all(r["dry_run"] for r in runs)


@test("the bench stops before resuming a checkpoint without its paused pending-cut proof")
def _():
    from scenario_bench import Play
    from scenario_fake import FakeSlot

    class CutSlot(FakeSlot):
        checkpoint_read, resumed = False, False

        def reload(self, folder, step=None):
            self.info["reloads"] = 1
            if step:
                self.checkpoint_read = True
                step()
            self.resumed = True

        def ask(self, op, **q):
            report = super().ask(op, **q)
            if op == "watch" and self.checkpoint_read and not self.resumed:
                report["probe_ground"] = {"void": "the staged cut had already completed"}
            return report

    slot = CutSlot("p5_cut_reload", "pass")
    result = Play(slot, slot.name, None, None, clock=slot.clock, sleep=slot.sleep, log=lambda *_: None).run()
    assert result["outcome"] == "void" and "had already completed" in result["probe_line"], result["probe_line"]
    assert slot.checkpoint_read and not slot.resumed


@test("marked Lua staging writes one baseline and reload needs fresh progress on the same run and fort")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    source = (ROOT / "lua/ai-scenario-pr5.lua").read_text(encoding="utf-8")
    LuaRuntime().execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'pr5', 't', env))()
        local p, copied, allowed, saved, writes, tick = {x = 2, y = 3, z = 4}, 'B copied', false, nil, 0, 20
        local state = {cur_savegame = {save_dir = copied}, status = {reports = {}}}
        env.df = {global = {plotinfo = {site_id = 7}, world = state, pause_state = true, enabler = {calculated_fps = 82}}}
        env.dfhack = {timeout = function() return 1 end, maps = {getTileSize = function() return 10, 10, 10 end}}
        local modules = {
            ['ai-feat-scenario'] = {unmarked = function(run) if not allowed or run ~= 'test-run' then return 'unmarked' end end},
            ['ai-util'] = {abs_tick = function() return tick end, site_get = function() return saved or {} end,
                          site_put = function(_, v) saved = v; writes = writes + 1; return true end},
            ['ai-scenario-pr5-ground'] = {
                anchor = function() return {p = p, job = 41, worker = 9} end,
                pending_cut = function() return true end,
                sample = function(_, _, st) return {reload = st.load ~= copied and 1 or 0, cut_kept = 1, worker_home = 1} end,
            },
        }
        env.reqscript = function(name) return assert(modules[name], name) end
        assert(env.point({tile = '2.3.4'}, 'tile').z == p.z and env.point({tile = '2:3:4'}, 'tile').x == p.x)
        assert(env.point({tile = '12.3.4'}, 'tile') == nil)
        env.home = function() return p end
        env.egress = function() return true end
        assert(not env.stage({trial = 'cut_reload'}, false, 'test-run').ok and writes == 0)
        allowed = true
        assert(env.stage({trial = 'cut_reload'}, true, 'test-run').dry_run and writes == 0)
        assert(env.stage({trial = 'cut_reload'}, false, 'test-run').ok and writes == 1)
        assert(env.facts('other-run') == nil)
        state.cur_savegame.save_dir, tick = 'checkpoint', 30
        assert(env.facts('test-run').samples == 0, 'a reload is not game progress')
        tick = 60
        local facts = env.facts('test-run')
        assert(facts.load == 'checkpoint' and facts.worker == 9 and facts.job == 41 and facts.fps == 82)
        assert(facts.samples == 1 and facts.numbers.reload == 1 and facts.numbers.lost_egress == 0)
        env.egress = function() return nil end
        tick = 100
        assert(env.facts('test-run').read_error)
    """, source)


@test("a stale passing observation is void if the current route read fails")
def _():
    from scenario_probe_ground import SCENARIOS, judge

    rule = SCENARIOS["p5_repair"]["rule"]
    identity = {"run": "fake", "site": 7, "start": 1, "load": "copy"}
    row = {**identity, "trial": "repair", "samples": 1, "now": 30, "numbers": dict(rule["needs"])}
    track = SimpleNamespace(staged_reply={"identity": identity}, last={"probe_ground": row})
    assert judge(track, rule, True)[0] == "pass"
    row["read_error"] = "route read failed"
    assert judge(track, rule, True) == ("void", ["route read failed"])


@test("a bearing trial follows the chosen face, excludes bridges, and requires the same miner to return")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    source = (ROOT / "lua/ai-scenario-pr5-ground.lua").read_text(encoding="utf-8")
    LuaRuntime().execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ground', 't', env))()
        local tile, face, home = {x = 3, y = 3, z = 4}, {x = 2, y = 3, z = 4}, {x = 7, y = 7, z = 4}
        local chosen, unrelated, bridge, safe = 'WALL', 'WALL', false, 0
        env.df = {building_type = {Bridge = 1}}
        local R = {
            point = function(a, name) return a[name] end,
            gap = function(p, q) return math.max(math.abs(p.x-q.x), math.abs(p.y-q.y), math.abs(p.z-q.z)) end,
            building = function(p) if bridge and p.x == 2 then return {getType = function() return 1 end} end end,
            tile = function(p)
                local s = p.x == 2 and chosen or p.x == 4 and unrelated or p.y == 4 and 'WALL' or 'FLOOR'
                return {shape = s, material = 'STONE', hidden = false, liquid = false, aquifer = false, feature = false}
            end,
            worker = function(p, kinds)
                assert(p == face and kinds.Dig)
                return {pos = p, id = 9}, {id = 41}
            end,
            returned = function(id, destination) assert(id == 9 and destination == home); return safe end,
        }
        local args = {tile = tile, face = face}
        bridge = true
        assert(not env.anchor('bearing', args, home, R))
        bridge = false
        local a = assert(env.anchor('bearing', args, home, R))
        a.home = home
        unrelated = 'FLOOR'
        local n = env.sample('bearing', a, {}, R)
        assert(n.faces == 6 and n.bearing_changed == 0 and n.worker_home == 0)
        chosen, safe = 'FLOOR', 1
        n = env.sample('bearing', a, {}, R)
        assert(n.solid == 1 and n.bearing_changed == 1 and n.worker_home == 1)
    """, source)


@test("P5.14 follows the exact kit before confirmation and remembers a ready control weapon swap")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    source = (ROOT / "lua/ai-scenario-pr5-defence.lua").read_text(encoding="utf-8")
    LuaRuntime().execute(r"""
        local t, stock_on, done, changed, layered, proof = 100, false, nil, false, false, nil
        local u = {id = 1, military = {squad_id = 10}}
        local r = {id = 2, military = {squad_id = 20}}
        local weapon = 'ITEM_WEAPON_HAMMER_WAR'
        local speed = {z = 1, tile = 2, value = 1000}
        local K = {}
        function K.control() return {routine = 1, orders = 'unchanged'} end
        function K.witness(x)
            if x == r then
                return {ready = true, bolts = 0, ranged = false, job = 77,
                        worn = {['61'] = 3}, weapon = changed and {['64'] = weapon} or {['63'] = weapon}}
            end
            return {ready = stock_on, speed = speed, weapon = stock_on and {['51'] = weapon} or {},
                    body = {['52'] = {kind = 'ITEM_ARMOR_MAIL_SHIRT', part = 0},
                            ['53'] = {kind = layered and 'ITEM_ARMOR_BREASTPLATE' or 'ITEM_ARMOR_MAIL_SHIRT', part = 0}}}
        end
        function K.fitting_witness()
            if stock_on then
                return {weapon = weapon, at = 105, done_at = done, worn = true,
                        rows = {{unit = 1, weapon = 51, mail = 52, plate = 53}}}
            end
        end
        function K.dispatch_witness() return proof end
        local function yes() return true end
        local env = setmetatable({
            df = {unit = {find = function(id) return id == 1 and u or id == 2 and r or nil end}},
            dfhack = {units = {isActive = yes, isAlive = yes, isCitizen = yes, getCitizens = function() return {u, r} end}},
            reqscript = function(name) return name == 'ai-counter-kit' and K or {abs_tick = function() return t end} end,
        }, {__index = _G})
        assert(load(..., 'defence', 't', env))()
        local R = {point = function() return nil end}
        local a = assert(env.anchor('kit', {unit = 1, ready = 2, weapon = 'hammer'}, {}, R))
        local st = {start = t, run = 'r', numbers = {}}
        t, stock_on, changed = 110, true, true
        proof = {before = 110}
        local unrelated = assert(env.sample('kit', a, st, R))
        assert(unrelated.exact_weapon == 1 and unrelated.layered == 0 and unrelated.worn_first == 0 and unrelated.ready_lost == 1)
        t, layered, changed = 115, true, false
        st.checkpoint_pending = true
        proof.worn_after = 115
        local pending = assert(env.sample('kit', a, st, R))
        assert(pending.layered == 1 and pending.worn_first == 0 and pending.confirmed == 0)
        t, done, proof.first_eligible = 130, 120, 130
        local fitted = assert(env.sample('kit', a, st, R))
        assert(fitted.exact_weapon == 1 and fitted.layered == 1 and fitted.worn_first == 1 and fitted.confirmed == 1)
        assert(fitted.ready_lost == 1)
        local early = {start = 100, run = 'r', checkpoint_pending = true, numbers = {}}
        t, done, layered = 110, nil, false
        proof = {before = 109, early = true, first_eligible = 110}
        assert(env.sample('kit', a, early, R).early_ready == 1)
        t, done, layered = 130, 120, true
        proof.worn_after = 115
        local late = assert(env.sample('kit', a, early, R))
        assert(late.early_ready == 1 and late.worn_first == 0 and late.confirmed == 1)
        proof = nil
        local unknown = assert(env.sample('kit', a, {start = 100, run = 'r', checkpoint_pending = true}, R))
        assert(unknown.dispatch_before == 0 and unknown.dispatch_after == 0 and unknown.worn_first == 0 and unknown.confirmed == 0)
    """, source)


if __name__ == "__main__":
    finish()
