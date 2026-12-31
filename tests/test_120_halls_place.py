from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Exercise hall placement, saved floor geometry, and project release.
import json
from itertools import combinations, product

import habits
from lupa.lua53 import LuaRuntime


def load_modules():
    lua = LuaRuntime(unpack_returned_tuples=True)
    load = lua.eval("""
        function(source, name)
            local env = setmetatable({}, {__index = _G})
            assert(load(source, name, 't', env))()
            return env
        end
    """)
    names = ("ai-floorplan.lua", "ai-floorplace.lua", "ai-hallforms.lua")
    return lua, *(load((ROOT / "lua" / name).read_text(encoding="utf-8"), name) for name in names)


LUA, FP, PL, HF = load_modules()
SAME_TABLE = LUA.eval("rawequal")
PLAY_LEVEL = LUA.eval("""
    function(FP, PL, store, floor, G, dug, bad, req, pid)
        local function key(x, y) return x .. ',' .. y end
        local env = {
            seed = 0,
            late = function() return false end,
            blocked = function() return false end,
            probe = function() return true end,
        }
        function env.open(x, y)
            local at = key(x, y)
            local was = dug[at]
            if FP.is_step(floor, x, y) or bad[at] or was == 'r' then return 'bad' end
            return was and 'open' or 'rock'
        end

        local placement, why = PL.place(floor, req, G, env)
        if not placement then return nil, nil, why end
        local saved, problem = FP.commit(store, floor, placement, pid, pid)
        if not saved then return nil, nil, problem end

        for _, tile in ipairs(placement.hall) do dug[key(tile.x, tile.y)] = 'h' end
        for _, put in ipairs(placement.puts) do
            local T, unit = put.T, req.units[put.unit]
            local function dig(bx, by)
                local x = T.a * bx + T.b * by + T.tx
                local y = T.c * bx + T.d * by + T.ty
                dug[key(x, y)] = 'r'
            end
            for bx = unit.open[1], unit.open[2] do dig(bx, 0) end
            for by = 1, unit.d do
                for bx = 0, unit.w - 1 do dig(bx, by) end
            end
        end
        return saved, placement, nil
    end
""")

STAIR = (0, 0)
STEPS = ((-1, 0), STAIR, (1, 0))
CARDINALS = ((1, 0), (-1, 0), (0, 1), (0, -1))
PILLARS = set(product((-2, 2), repeat=2))


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def snapshot(value):
    if hasattr(value, "items"):
        return {key: snapshot(item) for key, item in value.items()}
    return value


def habit(trait, **overrides):
    result = habits.of(trait, "fort", ["east"])
    result["lead"] = 1
    result.update(overrides)
    return result


def square(x, y, radius):
    return set(product(range(x - radius, x + radius + 1), range(y - radius, y + radius + 1)))


def rect_tiles(rect):
    return set(product(range(rect.x1, rect.x2 + 1), range(rect.y1, rect.y2 + 1)))


def tile(run, u, v):
    return run.ox + u * run.dx - v * run.dy, run.oy + u * run.dy + v * run.dx


def along(run, x, y):
    return (x - run.ox) * run.dx + (y - run.oy) * run.dy


def across(run, x, y):
    return (y - run.oy) * run.dx - (x - run.ox) * run.dy


def first_column(run):
    return 3 if run.node == 5 else 2


def end_column(run):
    return first_column(run) + run.len - 1


def hall_half(run):
    return run.half if run.half in (0, 2) else 1


def run_tiles(run, *, core_only=False):
    start = first_column(run)
    half = min(hall_half(run), 1) if core_only else hall_half(run)
    tiles = set()
    for u in range(start, end_column(run) + 1):
        width = 0 if run.neck and u == start else half
        tiles.update(tile(run, u, v) for v in range(-width, width + 1))
    return tiles


def slot_box(run, slot):
    if slot.axial:
        if slot.rect is not None:
            return rect_tiles(slot.rect)
        v0 = -(slot.w // 2)
        return {tile(run, u, v) for u in range(slot.u, slot.u + slot.d + 1) for v in range(v0, v0 + slot.w)}
    wall = hall_half(run) + 1
    return {
        tile(run, u, v * slot.side)
        for u in range(slot.u, slot.u + slot.w)
        for v in range(wall, wall + slot.d + 1)
    }


def room_tiles(run, slot, box):
    if slot.axial:
        return {(x, y) for x, y in box if along(run, x, y) != slot.u}
    wall = (hall_half(run) + 1) * slot.side
    return {(x, y) for x, y in box if across(run, x, y) != wall}


def tiles_of(rows):
    return {(row.x, row.y) for row in rows.values()}


def claimed_tiles(floor):
    return {(x, y) for x, column in FP.claims(floor).items() for y, held in column.items() if held}


def reachable(dug):
    seen = {STAIR}
    todo = [STAIR]
    while todo:
        x, y = todo.pop()
        for dx, dy in CARDINALS:
            neighbor = (x + dx, y + dy)
            if neighbor in dug and neighbor not in seen:
                seen.add(neighbor)
                todo.append(neighbor)
    return seen


def check_floor(player):
    runs = player.runs()
    halls = {run_id: run_tiles(run) for run_id, run in runs.items()}
    hub = square(0, 0, player.hub_radius)
    nodes = {
        run.id: square(run.ox, run.oy, 3 if run.court == 7 else run.node // 2)
        for run in runs.values() if run.parent
    }
    claimed_hall = hub.union(*halls.values(), *nodes.values())
    # Only the larger turn nodes are independent clearance obstacles.
    fixed = hub.union(*(nodes[run.id] for run in runs.values() if run.parent and run.node == 5))
    reached = reachable(player.dug_tiles() | player.steps)
    occupied = set()
    for slot in player.floor.slots.values():
        run = runs[slot.run]
        box = slot_box(run, slot)
        where = (slot.pid, slot.run, slot.side, slot.u)
        assert box.isdisjoint(occupied), ("overlapping slots", where, box & occupied)
        assert box.isdisjoint(claimed_hall), ("slot in a hall claim", where, box & claimed_hall)
        occupied.update(box)

        foreign = fixed.union(*(tiles for run_id, tiles in halls.items() if run_id != run.id))
        foreign -= square(run.ox, run.oy, 1)
        padded = {(x + dx, y + dy) for x, y in box for dx, dy in product((-1, 0, 1), repeat=2)}
        assert padded.isdisjoint(foreign), ("missing rock buffer", where, padded & foreign)
        if not slot.dead:
            room = room_tiles(run, slot, box)
            assert room <= reached, ("room unreachable from the stair", where, room - reached)


class Player:
    def __init__(self, hint, wide=False, *, forms=True, bad=(), store=None):
        self.store = FP.new_store() if store is None else store
        if store is None:
            self.floor = FP.new_floor(self.store, 10, 20, 30, 0, to_lua(STEPS) if wide else None)
        else:
            self.floor = self.store.floors[1]
        self.steps = {STAIR}
        if self.floor.steps is not None:
            self.steps.update((step[1], step[2]) for step in self.floor.steps.values())
        self.hub_radius = 2 if self.steps != {STAIR} else 1
        self.grammar = FP.grammar(to_lua(hint))
        self.grammar.spill = True
        if forms:
            self.grammar.forms = HF.rules(to_lua(hint["form"]), self.grammar.run_max)
            assert self.grammar.forms is not None
            self.grammar.forms.strips = HF.strips
        self.dug = LUA.table()
        self.bad = to_lua({f"{x},{y}": True for x, y in bad})
        self.pid = max((slot.pid for slot in self.floor.slots.values()), default=0)

    def runs(self):
        return {run.id: run for run in self.floor.runs.values()}

    def slots(self, run_id):
        return [slot for slot in self.floor.slots.values() if slot.run == run_id]

    def boxes(self):
        runs = self.runs()
        return set().union(*(slot_box(runs[slot.run], slot) for slot in self.floor.slots.values()))

    def dug_tiles(self, role=None):
        return {
            tuple(map(int, key.split(",")))
            for key, value in self.dug.items() if role is None or value == role
        }

    def dig(self, tiles, role):
        for x, y in tiles:
            self.dug[f"{x},{y}"] = role

    def play(self, count=1, *, kind="bedrooms", w=3, d=3, tag="homes"):
        door = (w - 1) // 2
        req = to_lua({
            "kind": kind, "tag": tag, "zone": "any",
            "units": [{"w": w, "d": d, "open": (door, door)} for _ in range(count)],
        })
        self.pid += 1
        first_slot = len(self.floor.slots) + 1
        floor, placement, why = PLAY_LEVEL(
            FP, PL, self.store, self.floor, self.grammar, self.dug, self.bad, req, self.pid,
        )
        assert placement is not None, (kind, count, w, d, self.pid, why)
        self.floor = floor
        assert len(placement.puts) == count
        assert len(floor.slots) == first_slot + count - 1
        runs = self.runs()
        for index, put in placement.puts.items():
            saved = floor.slots[first_slot + index - 1]
            assert rect_tiles(put.rect) == slot_box(runs[saved.run], saved)
        check_floor(self)
        return placement

    def widen_all(self):
        seen = set()
        options = to_lua({"most": 3})
        while (work := HF.work(self.floor, options)) is not None:
            piece = (work.run, work.what, work["from"], work.to)
            assert piece not in seen, ("widening repeated a piece", piece)
            seen.add(piece)
            assert HF.widened(self.floor, work) is True
            self.dig(tiles_of(work.tiles), "h")


@test("extending a populated street reuses its fixed ground checks within the plan")
def _():
    player = Player(habit("trade"), forms=False)
    player.play(2)
    request = to_lua({"kind": "bedrooms", "tag": "homes", "zone": "any",
                      "units": [{"w": 3, "d": 3, "open": (1, 1)} for _ in range(6)]})
    run = next(run for run in player.runs().values() if (run.dx, run.dy) == (1, 0))
    place = LUA.eval("""
        function(PL, floor, req, grammar, dug, last)
            local reads = {}
            local function open(x, y)
                if x == 0 and y == 0 then return 'bad' end
                return dug[x .. ',' .. y] and 'open' or 'rock'
            end
            local function blocked(x1, y1, x2, y2)
                if x1 == x2 and x1 > last and y1 == -1 and y2 == 1 then
                    reads[x1] = (reads[x1] or 0) + 1
                end
                return false
            end
            local env = {open = open, blocked = blocked, late = function() return false end,
                         probe = function() return true end}
            local result, why = PL.place(floor, req, grammar, env)
            return result, why, reads
        end
    """)
    result, why, reads = place(PL, player.floor, request, player.grammar, player.dug, end_column(run))
    assert result is not None and len(result.puts) == 6, why
    assert len(reads) > 0 and max(reads.values()) == 1, dict(reads.items())


@test("All six habits retain the old three-wide placement without form rules")
def legacy_placements():
    for trait, wide in product(habits.TRAITS, (False, True)):
        player = Player(habit(trait), wide, forms=False)
        for count in (2, 1):
            placement = player.play(count)
            assert placement.landing is None and placement.gave is None
            assert player.floor.landing is None
            for run in [*placement.runs.values(), *player.runs().values()]:
                assert run.half is None and run.shoulder is None and run.court is None
            assert all(put.gate is None for put in placement.puts.values())
            assert all(slot.gate is None for slot in player.floor.slots.values())
            allowed = square(0, 0, player.hub_radius)
            for run in player.runs().values():
                allowed.update(run_tiles(run, core_only=True))
                allowed.update(square(run.ox, run.oy, run.node // 2))
            assert player.dug_tiles("h") <= allowed


@test("Every hall form keeps slots clear and rooms reachable on both hubs after each level")
def all_forms():
    for trait, wide in product(habits.TRAITS, (False, True)):
        player = Player(habit(trait), wide)
        player.play(2)
        player.play()


@test("A street digs its core and door notches, and saves pillars at a wide landing")
def street_shoulders_and_landing():
    for wide in (False, True):
        player = Player(habit("trade"), wide)
        placement = player.play(3)
        runs = player.runs()
        for run in [*placement.runs.values(), *runs.values()]:
            assert run.half == 2 and run.shoulder is True
        notches = set()
        for index, put in placement.puts.items():
            run = runs[put.run]
            door = put.u + 1
            assert put.gate is not None and (put.gate[1], put.gate[2]) == (door, door)
            gate = player.floor.slots[index].gate
            assert gate is not None and (gate[1], gate[2]) == (door, door)
            wall = {across(run, put.T.tx + put.T.a * bx, put.T.ty + put.T.c * bx) for bx in range(put.w)}
            assert wall == {3 * put.side}
            notches.add(tile(run, door, 2 * put.side))
        assert len(notches) == len(placement.puts)
        hub = square(0, 0, player.hub_radius) - player.steps
        if wide:
            hub -= PILLARS
            assert placement.landing == "pillars"
            assert player.floor.landing == "pillars"
        else:
            assert placement.landing is None and player.floor.landing is None
        core = set().union(*(run_tiles(run, core_only=True) for run in runs.values()))
        hall = tiles_of(placement.hall)
        assert hall == hub | core | notches
        assert hall & square(0, 0, player.hub_radius) == hub


@test("Blocked shoulder columns make a street fall back to three wide")
def street_size_fallback():
    horizontal = set(product((-21, -20, 20, 21), (-2, 2)))
    bad = horizontal | {(y, x) for x, y in horizontal}
    for wide in (False, True):
        player = Player(habit("trade", run_min=30), wide, bad=bad)
        assert player.grammar.run_min == 30
        placement = player.play(2)
        assert len(placement.runs) == 1
        assert placement.runs[1].half is None and player.floor.runs[1].half is None
        assert placement.gave is not None and isinstance(placement.gave.size, str)
        assert tiles_of(placement.hall).isdisjoint(bad)


def play_bends(wide, spur):
    hint = habit("solitude", run_max=26, sides="one", ahead=3, dirs=["east"])
    hint["form"]["spur"] = spur
    player = Player(hint, wide)
    for count in (5, 1, 4):
        player.play(count)
    return player


@test("Bends reserve one-wide dead-end spurs for at most four bedrooms")
def bends_spurs():
    for wide in (False, True):
        player = play_bends(wide, spur=1)
        assert any(run.half == 0 for run in player.runs().values())
        dining = player.play(kind="dining")
        assert all(player.runs()[put.run].half != 0 for put in dining.puts.values())
        player.play(4)
        runs = player.runs()
        assert player.floor.runs[1].half != 0
        counts = []
        for spur in (run for run in runs.values() if run.half == 0):
            assert spur.parent in runs
            assert all(run.parent != spur.id for run in runs.values())
            assert any(run.id != spur.id and run.parent == spur.parent and run.half != 0 for run in runs.values())
            slots = player.slots(spur.id)
            assert 1 <= len(slots) <= 4
            assert all(slot.kind == "bedrooms" for slot in slots)
            counts.append(len(slots))
        assert 4 in counts


@test("Bends configured with spur three never create a one-wide run")
def bends_without_spurs():
    for wide in (False, True):
        player = play_bends(wide, spur=3)
        runs = player.runs()
        assert any(run.parent for run in runs.values())
        assert all(run.half != 0 for run in runs.values())


def check_sight(player, placement):
    assert placement.gave is None or placement.gave.form is None
    cap = player.grammar.run_max
    assert player.floor.runs[1].len <= cap
    for a, b in combinations(player.runs().values(), 2):
        if (a.ox, a.oy) == (b.ox, b.oy) and (a.dx, a.dy) == (-b.dx, -b.dy):
            assert a.len + b.len <= cap


@test("Guarded crosses cap opposite arms and keep the cap when turning off the first arm")
def guarded_cross_sight():
    for wide in (False, True):
        hint = habit("war", run_max=18, run_min=4, arms_max=2, sides="one", turns="both", dirs=["east", "west"])
        player = Player(hint, wide)
        check_sight(player, player.play(2, tag="east"))
        check_sight(player, player.play(2, tag="west"))
        first, opposite = player.floor.runs[1], player.floor.runs[2]
        assert first.parent == opposite.parent == 0
        assert (first.dx, first.dy) == (1, 0) and (opposite.dx, opposite.dy) == (-1, 0)
        assert first.len + opposite.len == player.grammar.run_max
        check_sight(player, player.play(tag="east"))
        assert any(run.parent == first.id for run in player.runs().values())

        hint.update(run_max=13, arms_max=1)
        player = Player(hint, wide)
        check_sight(player, player.play(3))
        assert player.floor.runs[1].len == player.grammar.run_max
        check_sight(player, player.play())
        assert any(run.parent == player.floor.runs[1].id for run in player.runs().values())


@test("Courts claim seven by seven at a turn and dig the five-by-five node")
def court_node_and_rim():
    for wide in (False, True):
        hint = habit("life", run_max=18, sides="one", ahead=3, turns="right", dirs=["east"])
        player = Player(hint, wide)
        player.play(3)
        before = player.dug_tiles("h")
        placement = player.play()
        runs = player.runs()
        turns = [run for run in placement.runs.values() if run.new and run.parent]
        assert turns
        cores = set().union(*(run_tiles(run, core_only=True) for run in runs.values()))
        hall = tiles_of(placement.hall)
        for turn in turns:
            run = runs[turn.id]
            assert turn.node == run.node == 5 and turn.court == run.court == 7
            court = square(run.ox, run.oy, 3)
            node = square(run.ox, run.oy, 2)
            assert court.isdisjoint(player.boxes())
            assert hall & court == (node | (cores & court)) - before
            assert node <= player.dug_tiles("h")
            assert any((r.x, r.y, r.w, r.h) == (run.ox - 2, run.oy - 2, 5, 5) for r in placement.hall_rects.values())


@test("A wide-hub cloister keeps its ring gap clear through two more levels")
def cloister_ring_gap():
    player = Player(habit("prayer", run_max=18, dirs=["east"]), wide=True)
    for count in (4, 4, 4, 1):
        player.play(count)
    assert player.floor.landing == "walk"

    initial = {(gap.a, gap.b): tiles_of(gap.tiles) for gap in HF.ring_gaps(player.floor).values()}
    assert initial and all(initial.values())
    reserved = set().union(*initial.values())
    assert reserved.isdisjoint(player.boxes())
    for _ in range(2):
        player.play(w=2)
        current = {(gap.a, gap.b): tiles_of(gap.tiles) for gap in HF.ring_gaps(player.floor).values()}
        assert initial.keys() <= current.keys()
        assert reserved.union(*current.values()).isdisjoint(player.boxes())


@test("Cancelling the only level releases its street and the next commit reopens it wide")
def release_and_reopen_street():
    player = Player(habit("trade", sides="one"), wide=True)
    player.play(2)
    run_id = player.floor.runs[1].id
    assert FP.release(player.store, 1, 10) == 2
    run = player.runs()[run_id]
    assert run.closed == "released" and run.len == run.walked == 0 and run.half == 2
    assert all(slot.dead is True for slot in player.slots(run_id))
    check_floor(player)

    placement = player.play()
    assert len(player.runs()) == 1 and placement.puts[1].run == run_id
    assert placement.puts[1].gate is not None
    run = player.runs()[run_id]
    assert run.closed is None and run.len > 0 and run.half == 2
    assert all(slot.dead is True for slot in player.slots(run_id) if slot.pid == 1)
    assert not player.slots(run_id)[-1].dead


@test("Growing a widened street restores bare shoulders and releasing the growth preserves its old claim")
def release_street_growth():
    for widen_growth in (False, True):
        player = Player(habit("trade", sides="one"), wide=True)
        player.play(2)
        run = player.floor.runs[1]
        old_len, old_end = run.len, end_column(run)
        player.widen_all()
        assert run.shoulder is None and run.wide_to == old_end

        placement = player.play()
        assert placement.puts[1].run == run.id and run.len > old_len
        assert run.shoulder is True and run.wide_to == old_end
        if widen_growth:
            player.widen_all()
            assert run.wide_to == end_column(run) > old_end
        assert FP.release(player.store, 2, 10) == 1
        assert run.len == old_len and run.wide_to <= end_column(run)
        assert run.half == 2 and run.closed is None
        assert all(not slot.dead for slot in player.slots(run.id) if slot.pid == 1)
        assert player.slots(run.id)[-1].dead is True
        assert run_tiles(run) <= claimed_tiles(player.floor)
        check_floor(player)


OLD_STORE = """
{
  "v": 1, "next": 2, "fallbacks": 0,
  "floors": [{
    "id": 1, "z": 10, "stair": {"x": 20, "y": 30}, "hub": "dug", "full": {},
    "runs": [{"id": 1, "parent": 0, "ox": 0, "oy": 0, "dx": 1, "dy": 0,
              "len": 12, "walked": 0, "tag": "homes", "node": 3}],
    "slots": [
      {"run": 1, "side": -1, "u": 3, "w": 3, "d": 3, "pid": 1, "kind": "bedrooms", "tag": "homes"},
      {"run": 1, "side": 1, "u": 3, "w": 3, "d": 3, "pid": 1, "kind": "bedrooms", "tag": "homes"}
    ]
  }]
}
"""


@test("An old JSON floor migrates unchanged and still claims, reports, and places three wide")
def migrate_old_floor():
    original = to_lua(json.loads(OLD_STORE))
    before = snapshot(original)
    store, changed, why = FP.migrate(original)
    assert changed is False and why is None
    assert SAME_TABLE(original, store) and snapshot(store) == before

    player = Player(habit("trade"), forms=False, store=store)
    hall = (square(0, 0, 1) - {STAIR}) | set(product(range(2, 14), (-1, 0, 1)))
    boxes = set(product(range(3, 6), (-5, -4, -3, -2, 2, 3, 4, 5)))
    assert claimed_tiles(player.floor) == hall | boxes
    row = FP.summary(store)[1]
    assert row.width == 3 and row.rooms == 2 and row.hall == 36

    player.dig(hall, "h")
    player.dig(set(product(range(3, 6), (-5, -4, -3, 3, 4, 5))) | {(4, -2), (4, 2)}, "r")
    placement = player.play()
    put = placement.puts[1]
    assert put.run == 1 and put.gate is None
    run = player.runs()[1]
    assert run.half is None and across(run, put.T.tx, put.T.ty) == 2 * put.side
    assert FP.summary(store)[1].width == 3


@test("Migration repairs numeric form fields and clears invalid widths and shoulders")
def migrate_form_fields():
    data = json.loads(OLD_STORE)
    runs = data["floors"][0]["runs"]
    runs.append({**runs[0], "id": 2, "parent": 1, "ox": 12, "dx": 0, "dy": 1, "node": 5, "half": 7, "court": "7"})
    runs[0].update(half="2", shoulder="yes")
    store, changed, why = FP.migrate(to_lua(data))
    assert changed is True and why == "repaired"
    first, second = store.floors[1].runs[1], store.floors[1].runs[2]
    assert first.half == 2 and first.shoulder is None
    assert second.half is None and second.court == 7
    _, changed, _ = FP.migrate(store)
    assert changed is False


@test("Migration and commit preserve marked links and their tile claims")
def preserve_links():
    player = Player(habit("trade"), forms=False)
    linked = {(5, 5), (6, 5)}
    assert linked.isdisjoint(claimed_tiles(player.floor))
    links = to_lua([{"id": 1, "a": 1, "b": 0, "tiles": [[5, 5], [6, 5]], "wide": 1, "state": "marked"}])
    before = snapshot(links)
    player.floor.links = links
    player.store.floors[1] = player.floor
    player.store.next = 2
    player.store, changed, _ = FP.migrate(player.store)
    assert changed is False
    player.floor = player.store.floors[1]
    assert SAME_TABLE(player.floor.links, links) and snapshot(player.floor.links) == before
    assert linked <= claimed_tiles(player.floor)

    player.play()
    assert linked.isdisjoint(player.boxes() | player.dug_tiles("h"))
    assert SAME_TABLE(player.floor.links, links) and snapshot(player.floor.links) == before
    assert linked <= claimed_tiles(player.floor)


@test("long streets keep a common four-column gap and room to link at a blind end")
def _():
    style = {"run_min": 26, "run_max": 55, "arms_max": 1, "dirs": ["east"], "sides": "balance"}
    player = Player(style, forms=False)
    player.grammar.gaps = HF.GAPS or LUA.table()
    player.play(16)
    run, = player.runs().values()
    slots = player.slots(run.id)
    assert {slot.side for slot in slots} == {-1, 1}
    occupied = {u for slot in slots for u in range(slot.u, slot.u + slot.w)}
    assert occupied.isdisjoint(range(20, 24)), sorted(occupied)
    assert min(occupied) < 20 and max(occupied) >= 24
    assert run.len + 1 - max(occupied) >= 4
    assert len(slots) == 16


@test("a room placed just inside an existing blind end leaves all four columns free")
def _():
    style = {"run_min": 26, "run_max": 40, "arms_max": 1, "dirs": ["east"], "sides": "one"}
    player = Player(style, forms=False)
    player.play(1, w=18)
    run, = player.runs().values()
    run.len = 26
    player.dig(run_tiles(run) - player.dug_tiles(), "h")
    player.grammar.gaps = HF.GAPS
    player.play(1, w=2)
    run, = player.runs().values()
    last = max(s.u + s.w - 1 for s in player.slots(run.id))
    assert run.len + 1 - last >= 4, (run.len, last)


@test("a long room keeps its original place if a link gap would displace it")
def _():
    style = {"run_min": 26, "run_max": 30, "arms_max": 1, "dirs": ["east"], "sides": "one", "grow": []}
    plain, with_gaps = Player(style, forms=False), Player(style, forms=False)
    with_gaps.grammar.gaps = HF.GAPS or LUA.table()
    assert snapshot(with_gaps.play(1, w=23)) == snapshot(plain.play(1, w=23))


if __name__ == "__main__":
    sys.exit(finish())
