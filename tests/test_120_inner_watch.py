"""Exercise the inner bridge watch on a drawn Dwarf Fortress fort."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inner_world import FAR, HOME, ROOT, SITE, Inner  # noqa: E402
from harness import finish, test  # noqa: E402

from contextlib import contextmanager

DAY = 1200
RESPONSE = 100
BRIDGE_TILE = (SITE["x"], SITE["y"], SITE["z"])
WORKER = (59, 50, 100)
WORKROOM_FOE = (65, 50, 100)


def clean_watch(w):
    error = w.W.IW.LOOK_ERROR
    assert error is None, error


@contextmanager
def fort():
    w = Inner()
    try:
        yield w
    finally:
        clean_watch(w)


def commission(w):
    bridge_id = w.ready()
    w.pass_(w.W.IP.HOLD_DOWN)
    return bridge_id


def linked_bridge(w):
    bridge_id = w.ask()
    for _ in range(12):
        result = w.do("step", bridge_id)
        assert result["ok"], result
        w.W.work()
        if result["stage"] == "link":
            return bridge_id
    raise AssertionError(w.row(bridge_id))


def start_test(w, bridge_id):
    result = w.do("step", bridge_id)
    assert result.get("stage") == "test", result


def saved(w, bridge_id=1):
    return next(row for row in w.record()["list"] if row["id"] == bridge_id)


def point(at):
    x, y, z = at
    return {"x": x, "y": y, "z": z}


def raise_for_foe(w):
    pulls = w.W.pulls
    w.foe(*FAR)
    w.pass_(RESPONSE)
    assert w.up() is True
    assert w.W.pulls == pulls + 1


def passage_open(w):
    home_group = w.group(*HOME)
    return home_group != 0 and home_group == w.group(*FAR)


def check_move_limit(w, interval, positions):
    pulls = w.W.pulls
    moves = []
    for at in positions:
        start = w.W.tick
        w.foe(*at)
        w.pass_(interval)
        moves.extend(tick for tick in saved(w)["recent"] if tick > start)
    assert moves
    assert len(moves) == w.W.pulls - pulls, moves
    assert all(eighth - first >= DAY for first, eighth in zip(moves, moves[7:])), moves


def commission_court(w, hall_end=63):
    bridge_id = w.ready(who="court")
    w.pass_(w.W.IP.HOLD_DOWN)
    w.W.load("ai-receiving", (ROOT / "lua" / "ai-receiving.lua").read_text(encoding="utf-8"))
    w.lua.execute("""
        local W, id, hall_end = ...
        local B = {site_get = W.U.site_get}
        W.mods['ai-builder'] = B
        B.deep_depot_data = function()
            return {joined = 1, hall = {x1 = 53, x2 = hall_end, y1 = 45, y2 = 55, z = 100},
                    passage = {{x = 52, y = 50, z = 100}, {x = 49, y = 50, z = 100}},
                    gate = {x = 64, y = 50, z = 100}}
        end
        W.site['ai-overseer/receiving'] = {bridge = {id = id, x = 48, y = 50, z = 100}}
        W.outer_gate = {kind = 'Bridge', built = true, raised = false, moving = false}
        W.mods['ai-feat-depot'] = {look_at = function() return W.outer_gate end}
        W.G.visible_dangers = function()
            local rows = {}
            for _, pos in ipairs(W.dangers) do rows[#rows + 1] = {pos = pos} end
            return rows, W.court_unread or 0
        end
    """, w.W, bridge_id, hall_end)
    return bridge_id


@test("the court bridge waits when the broker in the hall is closer than the danger")
def _():
    with fort() as w:
        commission_court(w)
        w.W.dwarf(55, 50, 100)
        w.foe(58, 50, 100)
        w.pass_(RESPONSE)
        assert w.up() is False


@test("merchants and a broker farther from the court bridge than the danger do not hold it")
def _():
    with fort() as w:
        commission_court(w)
        w.W.dwarf(62, 50, 100)
        w.W.df["global"].world.units.active = w.lt([
            {"pos": point((52, 50, 100)), "flags1": {"merchant": True}},
        ])
        w.foe(57, 50, 100)
        w.pass_(RESPONSE)
        assert w.up() is True


@test("a shut outer gate lets the court bridge lower for a hauler even with danger outside")
def _():
    with fort() as w:
        commission_court(w)
        raise_for_foe(w)
        w.W.dwarf(59, 50, 100)
        w.foe(65, 50, 100)
        w.W.outer_gate.raised = True
        w.W.outer_gate.moving = True
        w.pass_(RESPONSE)
        assert w.up() is True
        w.W.outer_gate.moving = False
        w.W.court_unread = 1
        w.pass_(RESPONSE)
        assert w.up() is True
        w.W.court_unread = 0
        w.pass_(RESPONSE)
        assert w.up() is False


@test("a danger still in the hall holds the court bridge up with the outer gate shut")
def _():
    with fort() as w:
        w.W.set(66, 78, 49, 51, 100, "FLOOR")
        commission_court(w, hall_end=77)
        raise_for_foe(w)
        w.W.dwarf(53, 50, 100)
        w.foe(76, 50, 100)
        w.W.outer_gate.raised = True
        w.pass_(RESPONSE)
        assert w.up() is True


@test("the watch schedules no work before a bridge stands")
def _():
    with fort() as w:
        bridge_id = w.ask()
        w.foe(*FAR)
        w.do("watch_start")
        w.pass_(RESPONSE)
        assert w.W.IW.TIMER is None
        assert w.up() is None

        assert w.do("step", bridge_id).get("stage") == "site"
        assert w.do("step", bridge_id).get("what") == "bridge"
        bridge = w.W.at(*BRIDGE_TILE)
        assert bridge is not None and bridge.built is False
        w.do("watch_start")
        w.pass_(DAY)
        assert w.W.IW.TIMER is None
        assert len(w.W.timers) == 0
        assert w.W.pulls == 0


@test("the lever test waits for a quiet hour and finishes when the bridge is clear")
def _():
    with fort() as w:
        bridge_id = linked_bridge(w)
        w.W.strict = True
        w.foe(*FAR)
        start_test(w, bridge_id)
        w.pass_(RESPONSE)
        assert w.W.pulls == 0, "danger"
        assert w.up() is False

        w.W.halted = True
        w.foe()
        w.pass_(RESPONSE)
        assert w.W.pulls == 0, "halted"

        dwarf = w.W.dwarf(58, 50, 100)
        w.W.halted = False
        w.pass_(RESPONSE)
        assert w.W.pulls == 0, "dwarf in the far hall"

        w.W.move(dwarf, *HOME)
        w.W["items"] = 1
        w.pass_(RESPONSE)
        assert w.W.pulls == 0, "item on the bridge"

        w.W.move(dwarf, *BRIDGE_TILE)
        w.W["items"] = 0
        w.pass_(RESPONSE)
        pulls_while_occupied = w.W.pulls

        w.W.move(dwarf, *HOME)
        w.pass_(2 * RESPONSE)
        assert w.up() is False
        assert w.do("state", bridge_id) == "ready"
        assert pulls_while_occupied == 0, "dwarf on the bridge"
        assert w.W.pulls == 2


@test("reloading with the test bridge up brings it down and leaves it ready")
def _():
    with fort() as w:
        bridge_id = linked_bridge(w)
        start_test(w, bridge_id)
        for _ in range(RESPONSE):
            if w.up() is True:
                break
            w.pass_(1)
        assert w.up() is True
        assert w.do("state", bridge_id) == "testing"
        assert w.W.pulls == 1
        clean_watch(w)

        w.reload()
        w.pass_(2 * RESPONSE)
        assert w.up() is False
        assert w.do("state", bridge_id) == "ready"
        assert saved(w, bridge_id).get("test") is None
        assert w.W.pulls == 2


@test("reloading a saved test raise with the bridge still down retries the raise")
def _():
    with fort() as w:
        bridge_id = linked_bridge(w)
        w.W.halted = True
        start_test(w, bridge_id)
        assert w.up() is False
        assert w.W.pulls == 0
        record = w.record()
        record["list"][0]["test"] = {"p": "raise", "at": w.W.tick, "tries": 1}
        w.W.IG.save(w.lt(record))
        clean_watch(w)

        w.W.halted = False
        w.reload()
        w.pass_(DAY)
        assert w.up() is False
        assert w.do("state", bridge_id) == "ready"
        assert saved(w, bridge_id).get("test") is None
        assert w.W.pulls == 2


@test("a lever that fails the test three times is given up with the bridge down")
def _():
    with fort() as w:
        bridge_id = linked_bridge(w)
        w.W.stuck = True
        start_test(w, bridge_id)
        w.pass_(DAY + RESPONSE)
        assert w.up() is False
        assert w.W.pulls == 3
        assert w.do("state", bridge_id) == "given_up"
        assert saved(w, bridge_id).get("test") is None
        w.pass_(DAY)
        assert w.W.pulls == 3


@test("a far-side danger raises the bridge once within 100 ticks and it holds after the danger leaves")
def _():
    with fort() as w:
        bridge_id = commission(w)
        pulls = w.W.pulls
        raise_for_foe(w)
        raised_at = saved(w, bridge_id)["moved"]
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1

        w.foe()
        hold_until = raised_at + w.W.IP.HOLD_UP
        w.pass_(hold_until - w.W.tick - 1)
        assert w.up() is True
        assert w.W.pulls == pulls + 1
        w.pass_(RESPONSE + 1)
        assert w.up() is False
        assert w.W.pulls == pulls + 2
        assert saved(w, bridge_id)["moved"] >= hold_until


@test("a danger forty walking steps from the bridge leaves it down")
def _():
    with fort() as w:
        w.W.set(65, 65, 20, 44, 100, "FLOOR")
        commission(w)
        span = w.W.IP.span(w.lt(SITE))
        distance = w.W.IG.GAME.dist(span.tiles, 40, w.lt([]))
        tile = next(((65, y, 100) for y in range(20, 45) if distance[f"65,{y},100"] == 40), None)
        assert tile is not None
        pulls = w.W.pulls

        w.foe(*tile)
        w.pass_(DAY)
        assert w.up() is False
        assert w.W.pulls == pulls


@test("a danger in the home room lowers the bridge at once and never raises it")
def _():
    with fort() as w:
        commission(w)
        pulls = w.W.pulls
        w.foe(*HOME)
        w.pass_(RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls

        raise_for_foe(w)
        w.foe(*HOME)
        w.pass_(50)
        assert w.up() is False
        assert w.W.pulls == pulls + 2
        w.pass_(DAY)
        assert w.up() is False
        assert w.W.pulls == pulls + 2


@test("a danger outside the fort three levels above the bridge makes no pull")
def _():
    with fort() as w:
        commission(w)
        pulls = w.W.pulls
        outside = {**point((SITE["x"], SITE["y"], 103)), "inside": False}
        w.W.dangers = w.lt([outside])
        # Preserve the supplied outside flag at this height.
        w.W.IG.GAME.dangers = w.lua.eval("function(W) return function() return W.dangers end end")(w.W)
        w.pass_(DAY)
        assert w.up() is False
        assert w.W.pulls == pulls


@test("the bridge waits for a worker ahead of the danger to come home")
def _():
    with fort() as w:
        commission(w)
        dwarf = w.W.dwarf(*WORKER)
        pulls = w.W.pulls
        w.foe(*WORKROOM_FOE)
        w.pass_(2 * RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls

        w.W.move(dwarf, *HOME)
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1


@test("the bridge does not wait for a patient who must stay in the work room")
def _():
    with fort() as w:
        commission(w)
        dwarf = w.W.dwarf(*WORKER)
        w.W.folk[dwarf].stays = "patient"
        pulls = w.W.pulls
        w.foe(*WORKROOM_FOE)
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1


@test("the raised bridge lets a dwarf in when the danger is farther down the hall")
def _():
    with fort() as w:
        w.W.set(66, 80, 50, 50, 100, "FLOOR")
        commission(w)
        raise_for_foe(w)
        assert not passage_open(w)
        pulls = w.W.pulls
        dwarf = w.W.dwarf(*WORKER)
        w.foe(80, 50, 100)

        w.pass_(RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls + 1
        assert passage_open(w)
        w.W.move(dwarf, *HOME)
        w.pass_(w.W.IP.HOLD_DOWN + RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls + 1


@test("the watch makes no pull with a dwarf standing on the bridge")
def _():
    with fort() as w:
        commission(w)
        w.W.strict = True
        dwarf = w.W.dwarf(*BRIDGE_TILE)
        pulls = w.W.pulls
        w.foe(*FAR)
        w.pass_(RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls

        w.W.move(dwarf, *HOME)
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1


@test("a thirsty dwarf at home gets the bridge lowered while the danger is over ten steps away")
def _():
    with fort() as w:
        commission(w)
        raise_for_foe(w)
        pulls = w.W.pulls
        w.W.folk[1].thirst = 41000
        w.pass_(w.W.IP.HOLD_UP + RESPONSE)                 # (half a day at the most: it does not flap for him)
        assert w.up() is False
        assert w.W.pulls == pulls + 1
        w.pass_(w.W.IP.HOLD_DOWN + RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls + 1


@test("raise and lower orders move the bridge and a raise order waits for a returning worker")
def _():
    with fort() as w:
        bridge_id = commission(w)
        pulls = w.W.pulls
        result = w.do("raise", bridge_id, "close the hall")
        assert result["ok"], result
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1

        result = w.do("lower", bridge_id)
        assert result["ok"], result
        w.pass_(RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls + 2

        dwarf = w.W.dwarf(*WORKER)
        result = w.do("raise", bridge_id, "close after the worker returns")
        assert result.get("waiting") is True, result
        w.pass_(w.W.IP.HOLD_DOWN + RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls + 2
        assert w.row(bridge_id)["order"]["up"] is True

        w.W.move(dwarf, *HOME)
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 3


@test("an unfulfilled raise order expires after a day")
def _():
    with fort() as w:
        bridge_id = commission(w)
        dwarf = w.W.dwarf(*WORKER)
        pulls = w.W.pulls
        result = w.do("raise", bridge_id, "close after the worker returns")
        assert result.get("waiting") is True, result
        w.pass_(DAY - RESPONSE)
        assert w.row(bridge_id)["order"]["up"] is True
        assert w.up() is False
        w.pass_(2 * RESPONSE)
        assert w.row(bridge_id).get("order") is None

        w.W.move(dwarf, *HOME)
        w.pass_(2 * RESPONSE)
        assert w.up() is False
        assert w.W.pulls == pulls


@test("a new far-side cavern opening raises the bridge for three days and a known opening does not")
def _():
    with fort() as w:
        known = point((61, 50, 100))
        w.W.breaches = w.lt([known])
        bridge_id = commission(w)
        pulls = w.W.pulls
        w.pass_(DAY)
        assert w.up() is False
        assert w.W.pulls == pulls

        w.W.breaches = w.lt([known, point(FAR)])
        w.pass_(RESPONSE)
        assert w.up() is True
        assert w.W.pulls == pulls + 1
        seen_at = saved(w, bridge_id)["seen_breach"]["62,50,100"]
        w.pass_(seen_at + 3 * DAY - w.W.tick - 1)
        assert w.up() is True
        assert w.W.pulls == pulls + 1
        w.pass_(RESPONSE + 1)
        assert w.up() is False
        assert w.W.pulls == pulls + 2


@test("switching off raising or the whole watch lowers the bridge once and keeps it down")
def _():
    for switch in ("raise", "on"):
        with fort() as w:
            commission(w)
            raise_for_foe(w)
            pulls = w.W.pulls
            result = w.do("set_switches", {switch: False})
            assert result["ok"], result
            w.pass_(RESPONSE)
            assert w.up() is False, switch
            assert w.W.pulls == pulls + 1, switch
            w.foe(53, 50, 100)
            w.pass_(DAY)
            assert w.up() is False, switch
            assert w.W.pulls == pulls + 1, switch
            if switch == "on":
                assert w.W.IW.TIMER is None


@test("losing the link while raised takes the bridge down and reopens the hall")
def _():
    with fort() as w:
        bridge_id = commission(w)
        raise_for_foe(w)
        bridge = w.W.at(*BRIDGE_TILE)
        assert not passage_open(w)

        w.W.links = w.lt([])
        w.pass_(RESPONSE)
        assert bridge.gone is True
        assert w.up() is None
        assert w.row(bridge_id)["taken_down"] == 1
        assert passage_open(w)


@test("a raised bridge that will not lower is taken down after twenty pulls")
def _():
    with fort() as w:
        bridge_id = commission(w)
        raise_for_foe(w)
        bridge = w.W.at(*BRIDGE_TILE)
        pulls = w.W.pulls
        w.W.stuck = True
        w.foe(*HOME)

        w.pass_(DAY)
        assert w.W.pulls == pulls + 20
        assert bridge.gone is True
        assert w.up() is None
        assert w.row(bridge_id)["taken_down"] == 1
        assert passage_open(w)


@test("a raised bridge comes down after a day of unreadable dangers")
def _():
    with fort() as w:
        commission(w)
        raise_for_foe(w)
        pulls = w.W.pulls
        w.W.unread = True
        w.pass_(DAY - 1)
        assert w.up() is True
        assert w.W.pulls == pulls
        w.pass_(RESPONSE + 1)
        assert w.up() is False
        assert w.W.pulls == pulls + 1
        w.W.IW.LOOK_ERROR = None                           # (the error it was told of)


@test("a hall dug around a down bridge is reported and the bridge stays down")
def _():
    with fort() as w:
        bridge_id = commission(w)
        pulls = w.W.pulls
        w.W.set(46, 58, 54, 56, 100, "FLOOR")
        w.W.changed()
        w.foe(*FAR)

        w.pass_(DAY + RESPONSE)
        assert w.row(bridge_id)["round"] is True
        assert w.up() is False
        assert w.W.pulls == pulls


@test("a hall dug around a raised bridge is reported and let down: it closes nothing")
def _():
    with fort() as w:
        bridge_id = commission(w)
        raise_for_foe(w)
        pulls = w.W.pulls
        w.W.set(46, 58, 54, 56, 100, "FLOOR")
        w.W.changed()
        assert passage_open(w)

        w.pass_(DAY + RESPONSE)
        assert w.row(bridge_id)["round"] is True
        assert w.up() is False
        assert w.W.pulls == pulls + 1


@test("a danger pacing between the work room and hall causes at most seven moves in any day")
def _():
    with fort() as w:
        commission(w)
        positions = [FAR, (53, 50, 100)] * (2 * DAY // 200)
        check_move_limit(w, 100, positions)


@test("a danger appearing and leaving every 200 ticks respects the move limit and leaves the bridge down")
def _():
    with fort() as w:
        commission(w)
        interval = 200
        positions = [FAR, ()] * (2 * DAY // (2 * interval))
        positions += [()] * (DAY // interval - 1)
        check_move_limit(w, interval, positions)
        assert w.up() is False


@test("a reload keeps a threatened bridge up without another pull and lowers it if the danger is gone")
def _():
    with fort() as w:
        bridge_id = commission(w)
        raise_for_foe(w)
        pulls = w.W.pulls
        clean_watch(w)

        w.reload()
        w.pass_(DAY)
        assert w.up() is True
        assert w.W.pulls == pulls

        w.foe()
        clean_watch(w)
        w.reload()
        w.pass_(RESPONSE)
        assert w.up() is False
        assert w.do("state", bridge_id) == "ready"
        assert w.W.pulls == pulls + 1


@test("two bridges asked for as one set close parallel halls and rise and fall together")
def _():
    with fort() as w:
        w.W.set(46, 58, 54, 56, 100, "FLOOR")
        for site in (SITE, {**SITE, "y": 55}):
            span = w.W.IP.span(w.lt(site))
            assert w.W.IG.GAME.flood(span.near, span.tiles).has(*FAR)

        ids = (w.ask(set="s"), w.ask(set="s", who="second", x=48, y=55))
        for bridge_id in ids:
            result = w.do("step", bridge_id)
            assert result["ok"] and result["stage"] == "site", result

        for _ in range(16):
            if all(w.do("state", bridge_id) == "ready" for bridge_id in ids):
                break
            for bridge_id in ids:
                if w.do("state", bridge_id) != "ready":
                    result = w.do("step", bridge_id)
                    assert not result.get("refused"), (bridge_id, result)
                    w.W.work()
            w.pass_(300)
        assert all(w.do("state", bridge_id) == "ready" for bridge_id in ids), [w.row(bridge_id) for bridge_id in ids]
        w.pass_(w.W.IP.HOLD_DOWN)
        assert passage_open(w)
        pulls = w.W.pulls

        w.foe(*FAR)
        w.pass_(RESPONSE)
        assert all(w.row(bridge_id)["up"] is True for bridge_id in ids)
        assert w.W.pulls == pulls + 2
        assert saved(w, ids[0])["moved"] == saved(w, ids[1])["moved"]
        assert not passage_open(w)

        w.foe()
        w.pass_(w.W.IP.HOLD_UP + RESPONSE)
        assert all(w.row(bridge_id)["up"] is False for bridge_id in ids)
        assert w.W.pulls == pulls + 4
        assert saved(w, ids[0])["moved"] == saved(w, ids[1])["moved"]
        assert passage_open(w)


@test("a danger near one bridge of a set only: one of ours on his way to the other keeps both down, home they both rise")
def _():
    with fort() as w:
        w.W.set(46, 58, 54, 56, 100, "FLOOR")
        w.W.set(66, 75, 45, 55, 100, "FLOOR")
        w.W.changed()
        ids = [w.ask(set="s", x=57), w.ask(set="s", y=55)]
        for _ in range(12):
            for i in ids:
                w.do("step", i, {"gates": 0})
            w.W.work()
            w.pass_(300)
        assert [w.do("state", i) for i in ids] == ["ready", "ready"], w.do("report")
        w.pass_(w.W.IP.HOLD_DOWN)
        who = w.W.dwarf(49, 55, 100)            # (nearer to the first bridge is the danger; to the second, he)
        w.foe(74, 50, 100)
        pulls = w.W.pulls
        w.pass_(200)
        assert w.W.pulls == pulls and [w.do("state", i) for i in ids] == ["ready", "ready"]      # (not up for a moment either)
        w.W.move(who, 40, 47, 100)
        w.pass_(200)
        assert [w.do("state", i) for i in ids] == ["up", "up"], w.do("report")


if __name__ == "__main__":
    sys.exit(finish())
