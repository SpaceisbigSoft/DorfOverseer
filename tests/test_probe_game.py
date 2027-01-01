"""The numbered probe queue, with every game process replaced by a fixture."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import probe_game as P  # noqa: E402


@test("the two path-free lists partition the numbered catalog in order")
def list_groups():
    def listed(group):
        out = StringIO()
        with redirect_stdout(out), patch.object(P, "check_paths", side_effect=AssertionError("read game paths")):
            assert P.main(["--list", "--group", group]) == 0
        return [line.split()[0] for line in out.getvalue().splitlines() if line.startswith("P")]

    all_codes = [code for code, _ in P.job_list(P.bench.SCENARIOS)]
    easy, special = listed("needs-nothing"), listed("special-fort")
    assert {"P3.10", "P5.1"} <= set(easy)
    assert {"P2.1", "P3.2", "P4.2", "P5.5", "P5.17", "P6.1"} <= set(special)
    assert not set(easy) & set(special)
    assert [code for code in all_codes if code in easy] == easy
    assert [code for code in all_codes if code in special] == special
    assert len(all_codes) == len(easy) + len(special) == 65


@test("P4.1 belongs in special-fort because it needs a wagon-eligible checkpoint")
def wagon_group():
    assert P.group_of("p4_wagon") == "special-fort"


@test("P1.7 belongs in special-fort because the first-night driver lacks the ruler rewind")
def ruler_group():
    assert P.group_of("p1_ruler") == "special-fort"


@test("check reads paths and reports all jobs, and start writes one verdict per trial in order")
def check_and_run():
    scenarios = {f"probe_{i}": {"probe_code": f"P{i}.1"} for i in reversed(range(1, 8))}
    scenarios["p1_recovery"] = scenarios.pop("probe_1")
    calls = []

    class Done:
        def wait(self, timeout):
            return 0

    def fixture(cmd):
        if cmd[3] == "gauntlet":
            name = cmd[cmd.index("--dangers") + 1]
            assert name == "p1_recovery" and "--no-repeat" in cmd
        else:
            name = cmd[cmd.index("--scenario") + 1]
        if name == "probe_3":
            assert json.loads(cmd[cmd.index("--args") + 1]) == {"tile": "90.80.125"}
        else:
            assert "--args" not in cmd
        calls.append((name, cmd[cmd.index("--save") + 1]))
        i = len(calls)
        out = Path(cmd[cmd.index("--out") + 1])
        result = {"scenario": name, "outcome": "pass", "copy": f"copy-{i}",
                  "probe_line": f"P{i}.1 SHOWN: reads=2"}
        if i == 1:
            result["parts"] = [{"name": name, "outcome": "pass", "checkpoint": "copied checkpoint", "rewound": True,
                                "probe_line": result.pop("probe_line")}]
        if i == 2:
            raise OSError("the second trial cannot start")
        if i == 3:
            result["dry_run"] = True
        if i == 4:
            result.update(outcome="void", probe_line="P4.1 VOID: reads=0. No caravan on this checkpoint.")
        if i == 5:
            result.pop("copy")
        if i == 6:
            result["probe_line"] = "P7.1 SHOWN: reads=2"
        out.write_text(json.dumps(result), encoding="utf-8")
        return Done()

    with TemporaryDirectory(dir=ROOT / "tests") as folder, patch.dict(P.bench.SCENARIOS, scenarios, clear=True):
        home = Path(folder)
        slot, game, results = home / "slot", home / "game", home / "results"
        save = game / "save" / "fort-b"
        for path in (slot / "brain", game / "prefs", save):
            path.mkdir(parents=True)
        exe = game / "Dwarf Fortress.exe"
        for path in (slot / "brain" / "scenario_bench.py", game / "prefs" / "portable.txt", exe, save / "world.sav"):
            path.touch()
        (slot / "config.json").write_text(json.dumps({"df_launch": str(exe), "dfhack_port": 5000}), encoding="utf-8")
        setup = home / "trials.json"
        setup.write_text(json.dumps({"P3.1": {"tile": "90.80.125"}}), encoding="utf-8")
        argv = ["--slot-dir", str(slot), "--game-dir", str(game), "--save", save.name, "--out-dir", str(results),
                "--trial-args", str(setup)]
        assert P.main(argv, popen=fixture) == 0
        assert not calls and not results.exists()
        assert P.main([*argv, "--start"], popen=fixture) == 2
        assert calls == [(name, str(save)) for name in ["p1_recovery", *(f"probe_{i}" for i in range(2, 8))]]
        page, = results.glob("probes-*/runs/probes.txt")
        lines = page.read_text(encoding="utf-8").splitlines()
        assert lines == [
            "P1.1 SHOWN: reads=2",
            "P2.1 VOID: readings=0. no result was written (FileNotFoundError)",
            "P3.1 VOID: readings=0. offline fixture",
            "P4.1 VOID: reads=0. No caravan on this checkpoint.",
            "P5.1 VOID: readings=0. no native save-copy evidence",
            "P6.1 VOID: readings=0. missing numbered native verdict",
            "P7.1 SHOWN: reads=2",
        ], lines


@test("selected trials run in order with auto-survey only where an override is absent")
def selected_runs():
    calls = []

    class Done:
        def wait(self, timeout):
            return 0

    def launch(cmd):
        name = cmd[cmd.index("--scenario") + 1]
        args = json.loads(cmd[cmd.index("--args") + 1]) if "--args" in cmd else None
        code = P.bench.SCENARIOS[name]["probe_code"]
        calls.append((code, args))
        result = {"scenario": name, "outcome": "pass", "copy": f"copy-{code}",
                  "probe_line": f"{code} SHOWN: reads=1"}
        if code == "P5.1":
            result.update(outcome="void", probe_line=f"{code} VOID: samples=0. automatic survey found no valid native starting witness")
        Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps(result), encoding="utf-8")
        return Done()

    with TemporaryDirectory() as folder, patch.object(P, "check_paths") as paths, redirect_stdout(StringIO()):
        root = Path(folder)
        setup = root / "trials.json"
        setup.write_text(json.dumps({"P5.2": {"tile": "10.15.8"}, "P5.3": {}}), encoding="utf-8")
        argv = ["--game-dir", str(root / "game"), "--save", str(root / "game/save/Fort"), "--out-dir", str(root / "results"),
                "--trial-args", str(setup), "--group", "needs-nothing"]
        wanted = ["--trial", "P5.3", "--trial", "P5.2", "--trial", "P3.10", "--trial", "P5.1"]
        assert P.main([*argv, *wanted, "--start"], popen=launch) == 2
        pages = list((root / "results").glob("probes-*/runs/probes.txt"))
        assert len(pages) == 1
        lines = pages[0].read_text(encoding="utf-8").splitlines()
        assert [line.split()[0] for line in lines] == ["P3.10", "P5.1", "P5.2", "P5.3"]
        assert "P5.1 VOID" in lines[1] and "no valid native starting witness" in lines[1]
        assert calls == [("P3.10", None), ("P5.1", {"auto_survey": True}), ("P5.2", {"tile": "10.15.8"}), ("P5.3", None)]
        assert paths.call_count == 1
        error = StringIO()
        with redirect_stderr(error):
            assert P.main([*argv, "--trial", "P5.17", "--start"], popen=launch) == 3
        assert "P5.17 belongs to special-fort" in error.getvalue()
        assert len(calls) == 4 and paths.call_count == 1


def run_survey(case):
    need_lua()
    from lupa.lua53 import LuaRuntime

    files = ("ai-scenario-pr5", "ai-scenario-pr5-ground", "ai-scenario-pr7-read")
    sources = [(ROOT / f"lua/{name}.lua").read_text(encoding="utf-8") for name in files]
    LuaRuntime().execute(r"""
        local main_src, ground_src, plots_src, case = ...
        local function module(src, name)
            local env = setmetatable({}, {__index = _G})
            assert(load(src, name, 't', env))()
            return env
        end
        local stage, ground, plots = module(main_src, 'p5'), module(ground_src, 'ground'), module(plots_src, 'plots')
        local home, saved, writes, allowed, tick = {x = 16, y = 16, z = 4}, nil, 0, false, 20
        local digs, scans, elapsed, catalog_reads, cut_done = true, 0, 0, 0, false
        ground.os = {clock = function() return elapsed end}
        local plot = {x1 = 13, x2 = 14, y1 = 3, y2 = 3, z = 4}
        local function piece(kind)
            return {getType = function() return kind end, getSubtype = function() return 'Floor' end}
        end
        plot.getBuildStage, plot.getMaxBuildStage = function() return 1 end, function() return 1 end
        local function job_at(id, kind, x, y, z)
            local p = {x = x, y = y, z = z}
            return {pos = p, id = id, job_type = kind, worker = {id = id * 10, pos = p}}
        end
        local jobs = {
            ['22,3,4'] = job_at(1, 'Dig', 22, 3, 4), -- An earlier dig with no two bearings.
            ['2,3,4'] = job_at(2, 'Dig', 2, 3, 4),
            ['7,5,4'] = job_at(3, 'DigChannel', 7, 5, 4),
            ['10,10,5'] = job_at(4, 'ConstructBuilding', 10, 10, 5),
        }
        jobs['2,3,4'].worker.pos = {x = 3, y = 3, z = 4}
        jobs['10,10,5'].worker.pos = {x = 11, y = 10, z = 5}
        local world = {cur_savegame = {save_dir = 'marked copy'}, status = {reports = {}},
            jobs = {list = {}}, buildings = {other = {FARM_PLOT = {plot}}}}
        local tail = world.jobs.list
        for _, key in ipairs({'22,3,4', '2,3,4', '7,5,4', '10,10,5'}) do
            tail.next = {item = jobs[key]}
            tail = tail.next
        end
        stage.df = {global = {plotinfo = {site_id = 7}, world = world, pause_state = true, enabler = {}}, job_type = {}}
        ground.df = {global = stage.df.global, job_type = stage.df.job_type,
            building_type = {Construction = 'Construction', FarmPlot = 'FarmPlot'},
            construction_type = {Floor = 'Floor'}}
        for _, job in pairs(jobs) do stage.df.job_type[job.job_type] = job.job_type end
        stage.dfhack = {maps = {getTileSize = function() return 32, 32, 16 end}, timeout = function() return 1 end,
            job = {getWorker = function(job) if digs or job.job_type ~= 'Dig' then return job.worker end end},
            units = {isCitizen = function() return true end, isAlive = function() return true end}}
        ground.dfhack = {maps = {getTileFlags = function(x) return {outside = false, light = x == 14} end}}
        plots.dfhack = {buildings = {containsTile = function(b, x, y) return b == plot and x >= b.x1 and x <= b.x2 and y == b.y1 end}}
        local function catalog_read()
            catalog_reads = catalog_reads + 1
            if catalog_reads == 1 then elapsed = 0.5 end
        end
        local mods = {
            ['ai-scenario-pr5-ground'] = ground, ['ai-scenario-pr7-read'] = plots,
            ['ai-feat-scenario'] = {unmarked = function(run) if not allowed or run ~= 'run-id' then return 'unmarked copy' end end},
            ['ai-util'] = {abs_tick = function() return tick end, site_get = function() return saved or {} end,
                          site_put = function(_, value) saved = value; writes = writes + 1; return true end},
            ['ai-builder'] = {
                job_tiles = function(fresh)
                    if fresh then scans = scans + 1 end
                    if case == 'job_deadline' then for _ = 1, 3 do catalog_read() end end
                    return jobs
                end,
                farm_plot_buildings = function()
                    if case == 'plot_deadline' then for _ = 1, 3 do catalog_read() end end
                    return {plot}
                end,
            },
        }
        stage.reqscript = function(name) return assert(mods[name], name) end
        ground.reqscript = stage.reqscript
        stage.home = function() return home end
        stage.egress = function() return true end
        stage.group = function(p)
            if case == 'bearing_group' and p.x == 3 or case == 'cut_group' and p.x == 7
                or case == 'roof_group' and p.x == 11 then return 2 end
            return p.x == 10 and 0 or 1
        end
        stage.returned = function(id) return id == 30 and 1 or 0 end
        stage.tile = function(p)
            local wall = p.z == 4 and (p.y == 3 and (p.x == 2 or p.x == 4) or p.y == 5 and p.x == 6)
            local empty = p.x == 10 and p.y == 10 and p.z == 5
                or (cut_done or case == 'cut_finished' and tick >= 30) and p.x == 7 and p.y == 5 and p.z == 4
            return {shape = wall and 'WALL' or empty and 'EMPTY' or 'FLOOR', material = 'STONE',
                    hidden = false, liquid = false, aquifer = false, feature = false}
        end
        stage.building = function(p)
            if p.x == 10 and p.y == 10 and p.z == 5 then return piece('Construction') end
            if plots.contains(plot, p) then return piece('FarmPlot') end
        end
        local function survey(trial, dry)
            return stage.stage({trial = trial, auto_survey = true}, dry, 'run-id')
        end
        assert(survey('bearing', false).error == 'unmarked copy' and writes == 0 and scans == 0)
        allowed = true
        if case == 'job_deadline' then
            local first = world.jobs.list.next
            world.jobs.list.next = setmetatable({}, {__index = function(_, k)
                if k == 'item' then catalog_read(); return first.item end
                return setmetatable({}, {__index = function() catalog_read() end})
            end})
            local answer = survey('bearing', true)
            assert(answer.error:find('ran out of time') and catalog_reads == 1, 'job reads: ' .. catalog_reads)
            return
        end
        if case == 'plot_deadline' then
            world.buildings.other.FARM_PLOT = setmetatable({}, {__index = function(_, i)
                catalog_read()
                if i <= 3 then return plot end
            end})
            local answer = survey('sunny_yard', true)
            assert(answer.error:find('ran out of time') and catalog_reads == 1, 'plot reads: ' .. catalog_reads)
            return
        end
        if case == 'late_witness' then
            local tile = stage.tile
            stage.tile = function(p)
                if p.x == 3 and p.y == 3 then elapsed = 0.5 end
                return tile(p)
            end
            assert(not survey('bearing', true).ok, 'survey credited a witness after expiry')
            return
        end
        if case:find('_group$') then
            local trials = {bearing_group = 'bearing', cut_group = 'cut_reload', roof_group = 'rim_roof'}
            local tiles = {bearing_group = '3.3.4', cut_group = '7.5.4', roof_group = '10.10.5'}
            local trial = trials[case]
            assert(not survey(trial, true).ok, 'automatic survey accepted a disconnected job')
            local explicit = {trial = trial, auto_survey = true, tile = tiles[case], face = '2.3.4'}
            assert(stage.stage(explicit, true, 'run-id').ok, 'explicit override was refused')
            return
        end
        if case ~= 'marked_copy' then
            assert(survey('cut_reload', false).ok)
            stage.df.global.world.cur_savegame.save_dir, tick = 'cut checkpoint', 30
            local cut = world.jobs.list.next.next.next
            if case == 'cut_finished' then
                jobs['7,5,4'], cut.item = nil, nil
            elseif case == 'cut_reassigned' then
                cut.item.worker.id = 31
            elseif case == 'cut_other_job' then
                cut.item.id = 5
            elseif case == 'cut_moved' then
                cut.item.pos = {x = 9, y = 5, z = 4}
            else
                stage.df.global.pause_state = false
            end
            local on_load = stage.facts('run-id')
            tick, stage.df.global.pause_state = 55, false
            local later = stage.facts('run-id')
            assert(on_load.void and later.void,
                'unchecked checkpoint cut_kept=' .. tostring(later.numbers and later.numbers.cut_kept))
            return
        end
        local bearing = survey('bearing', true)
        assert(bearing.ok and bearing.dry_run and bearing.survey.tile == '3:3:4' and bearing.survey.face == '2:3:4')
        assert(writes == 0)
        local explicit = stage.stage({trial = 'bearing', auto_survey = true, tile = '3.3.4', face = '2.3.4'}, true, 'run-id')
        assert(explicit.ok and explicit.survey == nil)
        digs = false
        assert(survey('bearing', false).error:find('no valid native starting witness') and writes == 0)
        local tile = stage.tile
        stage.tile = function() error('unreadable fixture tile') end
        local failed = survey('bearing', false)
        assert(failed.never and failed.error:find('unreadable fixture tile') and writes == 0)
        stage.tile = tile
        assert(survey('rim_roof', true).survey.tile == '10:10:5')
        assert(survey('sunny_yard', true).survey.tile == '14:3:4')
        local cut = survey('cut_reload', false)
        assert(cut.ok and cut.survey.tile == '7:5:4' and saved.anchor.worker == 30 and cut.job == 3 and writes == 1)
        stage.df.global.world.cur_savegame.save_dir, tick = 'cut checkpoint', 30
        local reload = stage.facts('run-id')
        assert(reload.samples == 0)
        assert(reload.checkpoint_pending == true)
        jobs['7,5,4'], world.jobs.list.next.next.next.item = nil, nil
        tick, cut_done, stage.df.global.pause_state = 55, true, false
        local read = stage.facts('run-id')
        assert(read.target.x == cut.target.x and read.job == 3 and read.numbers.reload == 1 and read.numbers.cut_kept == 1)
    """, *sources, case)


@test("marked P5 copy surveys real jobs and farm tiles, and keeps its surveyed pending cut through reload")
def survey_marked_copy():
    run_survey("marked_copy")


for case, description in (
    ("job_deadline", "the survey deadline stops traversal during the native job catalog read"),
    ("plot_deadline", "the survey deadline stops traversal during the native plot catalog read"),
    ("late_witness", "the survey discards a witness found after its deadline"),
    ("bearing_group", "automatic bearing checks the home walk group and preserves explicit targets"),
    ("cut_group", "automatic pending cut checks the miner's walk group and preserves explicit targets"),
    ("roof_group", "automatic roof checks the roofer's walk group and preserves explicit targets"),
    ("cut_finished", "a cut completed before the checkpoint cannot count as reload evidence"),
    ("cut_reassigned", "a different worker cannot stand in for the staged miner after reload"),
    ("cut_other_job", "a replacement cut at the same tile cannot stand in for the staged job"),
    ("cut_moved", "the staged job cannot stand in for a pending cut at another tile"),
    ("cut_unpaused", "the first checkpoint read requires a paused game"),
):
    test(description)(lambda case=case: run_survey(case))


finish()
