"""Run the real water safety check on offline maps.

    python tools/water_safe_dry.py [--part A|B|both] [--maps brook,hill,volcano,cavern,region4]
        [--f120 brook1,goblins1,oldb,region4,volcano1] [--works reserve,cistern,irrigation,moat,pump,mist] [--json FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for directory in (ROOT / "tools", ROOT / "tests"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from embark_world import Embark
from works_dry import MAPS, Bed, words as plan_words

WORKS = ("reserve", "cistern", "irrigation", "moat", "pump", "mist")
F120 = ("brook1", "goblins1", "oldb", "region4", "volcano1")
PACKED_WORKS = ("reserve", "cistern")

CHECK = r"""
function(safety, kind, plan)
    local why, extra = safety.ask(kind, plan, {dry_run = true})
    if extra and extra.broken then return 'broken', extra.broken, nil end
    if why then return 'refused', why, nil end

    local result = extra and extra.result
    if not result then return 'none', 'the water check returned no verdict', nil end
    if not result.ok then return 'refused', result.why or 'unsafe water', nil end

    local parts, notes = extra.parts or {}, {}
    if not parts.break_ then notes[#notes + 1] = 'no pressure break' end
    if not parts.overflow then notes[#notes + 1] = 'no overflow' end
    if not parts.drain then notes[#notes + 1] = 'no drain' end
    if not extra.lever or not extra.lever.ok then notes[#notes + 1] = 'lever not reached' end
    return 'ok', nil, #notes > 0 and table.concat(notes, '; ') or nil
end
"""

BED_CHECK = r"""
local core_src, sim_src, works_src, check = ...
local function module(src, name, game)
    local env = setmetatable({GAME = game}, {__index = _G})
    assert(load(src, '@' .. name .. '.lua', 't', env))()
    return env
end

local core = module(core_src, 'ai-water-safe')
local sim = module(sim_src, 'ai-watersim')
return function(B, W, kind, plan)
    local T, saved = B.tile_info, {}
    local game = {
        B = function() return B end,
        T = T,
        size = function() return W.size[1], W.size[2], W.size[3] end,
        now = function() return 1 end,
        homes = function() return {[1] = true} end,
        building = function() return nil end,
        load = function() return saved end,
        save = function(data) saved = data end,
        log = function() end,
        core = function() return core end,
        sim = function() return sim end,
    }
    function game.group(x, y, z)
        local tile = T(x, y, z)
        if not tile then return 0 end
        local group, shape = tile.walk_group, tile.shape
        if (group and group ~= 0) or shape == 'FLOOR' or shape == 'RAMP' or (shape and shape:match('^STAIR_')) then
            return 1
        end
        return 0
    end
    return check(module(works_src, 'ai-water-safe-works', game), kind, plan)
end
"""

KEEP_PLAN = r"""
function(out, planner, ...)
    local plan, why = planner(...)
    out.plan = plan
    return why
end
"""


def make_bed(name):
    if name not in MAPS:
        raise ValueError(f"unknown Part A map {name!r}")
    return Bed(name)


def part_a(maps, works):
    check_bed = None

    def check(bed, work, plan):
        nonlocal check_bed
        if check_bed is None:
            scripts = ("ai-water-safe.lua", "ai-watersim.lua", "ai-water-safe-works.lua")
            sources = [(ROOT / "lua" / script).read_text(encoding="utf-8") for script in scripts]
            check_bed = bed.lua.execute(BED_CHECK, *sources, bed.lua.eval(CHECK))
        return check_bed(bed.B, bed.W, work, plan)

    yield from scan(maps, works, make_bed, Bed.run, check)


def make_embark(name):
    path = ROOT / "tests" / "fixtures" / "f120" / f"{name}.embark.json.gz"
    embark = Embark(path)
    founded = embark.act("found_fort", wide=True)
    if not founded or not founded.get("ok"):
        raise RuntimeError(f"found_fort failed: {founded}")
    embark.work()
    return embark


def packed_plan(embark, work):
    if work == "cistern":
        planner = embark.mod("ai-builder").plan_cistern
        args = (1, 16, {"tunnel": 70, "seconds": 100})
    else:
        planner = embark.mod("ai-lake-cistern").find_place
        args = ()

    if planner is None:
        return {"plan": None, "why": f"{work} planner unavailable"}

    # Keep the original Lua plan across the bounded calls.
    out = embark.lua.table()
    why = embark.call(embark.lua.eval(KEEP_PLAN), out, planner, *args, seconds=120)
    return {"plan": out.plan, "why": why}


def packed_check(embark, work, plan):
    safety = embark.mod("ai-water-safe-works")
    return embark.call(embark.lua.eval(CHECK), safety, work, plan, seconds=120)


def elapsed_ms(start):
    return round((time.perf_counter() - start) * 1000)


def error_text(exc):
    return f"error: {str(exc) or type(exc).__name__}"


def row(name, work, ms, plan=None, check="none", why=None, words=None):
    return {
        "map": name,
        "work": work,
        "plan": plan if plan is not None else why,
        "check": check,
        "why": why,
        "words": words,
        "ms": ms,
    }


def probe(name, site, work, planner, checker):
    start = time.perf_counter()
    try:
        planned = planner(site, work)
        plan = planned["plan"]
        if plan is None or plan is False:
            why = str(planned["why"] or "planner returned no plan")
            return row(name, work, elapsed_ms(start), why=why)
    except Exception as exc:
        return row(name, work, elapsed_ms(start), why=error_text(exc))

    reasons = []
    try:
        label = plan_words(work, planned)
    except Exception as exc:
        label = "PLAN"
        reasons.append(error_text(exc))

    check, words = "none", None
    try:
        check, why, words = checker(site, work, plan)
        if why:
            reasons.append(why)
    except Exception as exc:
        reasons.append(error_text(exc))

    return row(name, work, elapsed_ms(start), label, check, " | ".join(reasons) or None, words)


def scan(maps, works, setup, planner, checker):
    if not works:
        return
    for name in maps:
        start = time.perf_counter()
        try:
            site = setup(name)
        except Exception as exc:
            ms, why = elapsed_ms(start), error_text(exc)
            for work in works:
                yield row(name, work, ms, why=why)
            continue

        for work in works:
            yield probe(name, site, work, planner, checker)


def csv(value):
    return tuple(dict.fromkeys(name.strip() for name in value.split(",") if name.strip()))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--part", choices=("A", "B", "both"), default="both")
    parser.add_argument("--maps", type=csv, default=MAPS)
    parser.add_argument("--f120", type=csv, default=F120)
    parser.add_argument("--works", type=csv, default=WORKS)
    parser.add_argument("--json", type=Path, metavar="FILE")
    args = parser.parse_args(argv)

    suites = []
    if args.part in ("A", "both"):
        works = tuple(work for work in args.works if work in WORKS)
        suites.append(("A", part_a(args.maps, works)))
    if args.part in ("B", "both"):
        works = tuple(work for work in args.works if work in PACKED_WORKS)
        suites.append(("B", scan(args.f120, works, make_embark, packed_plan, packed_check)))

    rows = []
    for part, results in suites:
        for result in results:
            rows.append(result)
            prefix = f"{part} {result['map']:8} {result['work']:11} {result['ms']:7} ms {result['check']:7}"
            fields = [prefix, result["plan"]]
            if result["why"] and result["why"] != result["plan"]:
                fields.append(result["why"])
            if result["words"]:
                fields.append(result["words"])
            print(" ".join("  ".join(fields).splitlines()), flush=True)

    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
