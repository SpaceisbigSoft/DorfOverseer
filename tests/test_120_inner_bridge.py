"""Build, test, and repair an inner raising bridge on the drawn fort."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inner_world import FAR, HOME, ROOT, SITE, Inner  # noqa: E402
from harness import finish, test  # noqa: E402


def standing(w, name):
    return [b for b in w.W.bld.values() if b.n == name and not b.gone]


def step(w, id, stage, **opts):
    answer = w.do("step", id, opts)
    assert answer.get("stage") == stage, answer
    return answer


def place(w, id, name):
    answer = step(w, id, "build")
    assert answer["ok"] and answer["what"] == name and answer["placed"] == 1, answer
    building, = standing(w, name)
    assert building.built is False
    w.W.work()
    assert building.built is True
    return building


def bridge_first(w):
    id = w.ask()
    assert step(w, id, "site")["ok"]
    place(w, id, "bridge")
    return id


def build_pair(w):
    id = bridge_first(w)
    place(w, id, "lever")
    return id


def link_job(w):
    bridge, = standing(w, "bridge")
    lever, = standing(w, "lever")
    job = w.W.linking
    assert job is not None and (job[1], job[2]) == (lever.id, bridge.id)


def link_pair(w, id):
    assert step(w, id, "link")["ok"]
    link_job(w)
    w.W.work()
    bridge, = standing(w, "bridge")
    lever, = standing(w, "lever")
    assert w.W.linking is None
    assert list(w.W.links[bridge.id].values()) == [lever.id]


def waiting(answer):
    assert answer.get("waiting") and not answer["ok"], answer
    return answer["error"]


def refused(answer, words):
    assert not answer["ok"] and answer.get("refused"), answer
    assert words in answer["error"], answer


def watch_clear(w):
    assert w.W.IW.LOOK_ERROR is None, w.W.IW.LOOK_ERROR


def set_run(w, stair_x, *, neck=False):
    run = {"id": 1, "ox": 0, "oy": 0, "dx": 1, "dy": 0, "len": 17, "half": 1, "pid": 7}
    if neck:
        run["neck"] = True
    w.W.floors = w.lt([{"id": 1, "z": 100, "stair": {"x": stair_x, "y": 50}, "runs": [run]}])


@test("pending ownership survives reload and only the same owner and set can get the same bridge ID")
def _():
    w = Inner()
    request = {**SITE, "who": "neck", "set": "hall:1:1"}
    bridge = w.do("ask", request)["id"]
    before = w.record()
    w.reload()
    for dry in (True, False):
        same = w.do("ask", request, dry)
        assert same["ok"] and same["had"] and same["id"] == bridge, same
        for other in ({**request, "who": "mine"}, {**request, "set": "hall:1:2"}):
            denied = w.do("ask", other, dry)
            assert not denied["ok"] and "another bridge" in denied["error"], denied
        assert w.record() == before and w.W.pulls == 0


@test("inner bridge supply counts a finished well reached from beside its shaft")
def _():
    w = Inner()
    game = w.W.load("ai-inner-game", (ROOT / "lua" / "ai-inner-game.lua").read_text(encoding="utf-8"))
    side = w.lua.eval("""
    function(W)
        local function well(x, y, z, stage)
            return {x1 = x, x2 = x, y1 = y, y2 = y, z = z,
                    getBuildStage = function() return stage end, getMaxBuildStage = function() return 2 end}
        end
        local world = W.df.global.world
        world.buildings.other.WELL = {well(44, 51, 100, 2), well(43, 51, 100, 1),
                                      well(62, 50, 100, 2), well(42, 51, 99, 2)}
        world.items.other.DRINK = {{x = 42, y = 50, z = 100, flags = {}, stack_size = 7}}
        W.dfh.items = {getPosition = function(it) return it.x, it.y, it.z end}
        return {has = function(x, y, z) return z == 100 and y == 50 and x >= 40 and x <= 43 end}
    end
    """)(w.W)
    assert game.GAME.count(side).drink == 27
    core = w.W.load("ai-core", (ROOT / "lua" / "ai-core.lua").read_text(encoding="utf-8"))
    counts = core.GAME.count(side)
    assert (counts.drink, counts.wells) == (7, 1)


@test("the bridge is ready only after it raises and lowers once")
def _():
    w = Inner()
    id = w.ask()
    assert w.do("state", id) == "asked"
    assert step(w, id, "site")["ok"]
    assert not list(w.W.bld.values())
    assert w.row(id)["home"] == "near"

    bridge = place(w, id, "bridge")
    assert (bridge.x, bridge.y, bridge.z, bridge.w, bridge.h) == (48, 49, 100, 1, 3)
    assert not standing(w, "lever")
    lever = place(w, id, "lever")
    assert (31 <= lever.x <= 45) and (43 <= lever.y <= 57) and lever.z == 100
    assert w.do("state", id) == "building"
    link_pair(w, id)

    w.foe(*FAR)
    waiting(step(w, id, "test"))
    assert w.do("state", id) == "testing"
    assert w.up() is False and w.W.pulls == 0

    w.foe()
    w.pass_(50)
    assert w.up() is True and w.W.pulls == 1
    assert w.do("state", id) == "testing"
    w.pass_(25)
    assert w.up() is False and w.W.pulls == 2
    w.pass_(25)
    assert w.do("state", id) == "ready"
    answer = step(w, id, "done")
    assert answer.get("nothing_to_do"), answer
    assert len(standing(w, "bridge")) == len(standing(w, "lever")) == 1
    assert w.W.pulls == 2
    watch_clear(w)


@test("reloading after every step leaves one bridge, one lever, and one link job")
def _():
    w = Inner()
    id = w.ready(reload_each=True, most=10)
    w.reload()
    assert w.do("list") == [id]
    assert w.do("state", id) == "ready"
    bridge, = standing(w, "bridge")
    lever, = standing(w, "lever")
    assert list(w.W.links.keys()) == [bridge.id]
    assert list(w.W.links[bridge.id].values()) == [lever.id]
    assert w.W.linking is None
    assert w.record()["list"][0]["link_jobs"] == 1
    assert w.up() is False and w.W.pulls == 2
    watch_clear(w)


@test("with two free mechanisms the bridge stands and the lever waits for one more")
def _():
    w = Inner()
    w.W.mech = 2
    id = bridge_first(w)
    answer = step(w, id, "build")
    assert "2 free" in waiting(answer)
    assert answer["mechanisms"] == 1
    assert not standing(w, "lever") and w.W.linking is None
    w.W.mech = 3
    place(w, id, "lever")
    assert w.ready(most=10) == id
    assert w.up() is False
    watch_clear(w)


@test("five free mechanisms do not place a lever when four are reserved for gates")
def _():
    w = Inner()
    w.W.mech = 5
    id = bridge_first(w)
    answer = step(w, id, "build", gates=4)
    assert "5 free" in waiting(answer)
    assert answer["mechanisms"] == 2
    assert not standing(w, "lever") and w.W.linking is None
    assert w.W.mech == 5 and w.up() is False
    watch_clear(w)


@test("a waiting link lets the court bridge advance and answers first when both wait")
def _():
    w = Inner()
    first = build_pair(w)
    w.W.mech = 1
    court = w.ask(who="court", x=54)
    answer = step(w, first, "link")
    assert "1 free" in waiting(answer)

    assert step(w, None, "site")["ok"]
    assert w.row(court)["stage"] == "build"
    assert len(standing(w, "bridge")) == 1
    built = step(w, None, "build")
    assert built["ok"] and built["what"] == "bridge", built
    assert len(standing(w, "bridge")) == 2
    w.W.work()

    assert "1 free" in waiting(step(w, court, "build"))
    assert step(w, None, "link") == answer
    assert w.W.linking is None and len(standing(w, "lever")) == 1
    watch_clear(w)


@test("one free mechanism never starts a link job")
def _():
    w = Inner()
    id = build_pair(w)
    w.W.mech = 1
    for _ in range(2):
        answer = step(w, id, "link")
        assert "1 free" in waiting(answer)
        assert answer["mechanisms"] == 1
        assert w.W.linking is None
        w.W.work()
    assert not list(w.W.links.keys())
    assert w.record()["list"][0]["link_jobs"] == 0
    assert w.up() is False
    watch_clear(w)


@test("a cancelled link is requested again until more than twelve jobs have been cancelled")
def _():
    w = Inner()
    id = build_pair(w)
    for cancelled in range(13):
        w.W.mech = 9
        answer = step(w, id, "link")
        assert answer["ok"], (cancelled, answer)
        link_job(w)
        w.W.linking = None
        w.W.work()
        assert not list(w.W.links.keys())
        assert w.up() is False

    w.W.mech = 9
    refused(w.do("step", id), "cancel")
    assert w.do("state", id) == "given_up"
    assert w.W.linking is None and w.up() is False and w.W.pulls == 0
    watch_clear(w)


def replace_piece(name):
    w = Inner()
    id = w.ready(most=10)
    old_bridge, = standing(w, "bridge")
    old_lever, = standing(w, "lever")
    old = old_bridge if name == "bridge" else old_lever
    old.gone = True
    w.W.links = w.lt({})
    w.W.changed()
    w.pass_(50)
    assert w.do("state", id) == "building"
    assert w.up() is (None if name == "bridge" else False)

    new = place(w, id, name)
    assert new.id != old.id
    untouched = old_lever if name == "bridge" else old_bridge
    other, = standing(w, untouched.n)
    assert other.id == untouched.id
    assert w.up() is False
    link_pair(w, id)
    assert w.up() is False and w.W.pulls == 2

    waiting(step(w, id, "test"))
    assert w.do("state", id) == "testing"
    w.pass_(300)
    assert w.do("state", id) == "ready"
    assert w.up() is False and w.W.pulls == 4
    assert w.record()["list"][0]["link_jobs"] == 2
    watch_clear(w)


@test("a removed lever is replaced, linked, and tested with the bridge down before the test")
def _():
    replace_piece("lever")


@test("a removed bridge is replaced, linked, and tested again")
def _():
    replace_piece("bridge")


@test("four refusals to place the lever leave the way open")
def _():
    w = Inner()
    id = bridge_first(w)
    w.W.refuse["lever"] = True
    for attempt in range(4):
        answer = step(w, id, "build")
        assert not answer["ok"] and "lever" in answer["error"], answer
        assert w.do("state", id) == ("given_up" if attempt == 3 else "building")
    refused(w.do("step", id), "lever")
    assert not standing(w, "lever") and w.W.linking is None
    assert w.up() is False and w.W.pulls == 0
    assert w.group(*HOME) == w.group(*FAR) != 0
    watch_clear(w)


@test("a second way round rules out the site and an immediate repeat request")
def _():
    w = Inner()
    w.W.set(46, 58, 46, 46, 100, "FLOOR")
    w.W.changed()
    id = w.ask()
    refused(w.do("step", id), "another way round")
    assert not list(w.W.bld.values())
    assert not w.do("list")
    assert w.do("report")["refused"][SITE["who"]]["retry_days"] > 0
    refused(w.do("ask", SITE), "another way round")
    assert not w.do("list")
    watch_clear(w)


@test("a bridge must not cut the beds in the work room off from food")
def _():
    w = Inner()
    w.W.home.beds = 0
    w.W.far.beds = 9
    id = w.ask()
    refused(w.do("step", id), "part the beds from the food")
    assert not list(w.W.bld.values()) and not w.do("list")
    watch_clear(w)


@test("two requests by the same owner at the same place get one id")
def _():
    w = Inner()
    id = w.ask()
    next_id = w.record()["next"]
    answer = w.do("ask", SITE)
    assert answer["ok"] and answer.get("had") and answer["id"] == id, answer
    assert w.do("list") == [id] and w.record()["next"] == next_id
    watch_clear(w)


@test("a request can be cancelled only before a piece stands")
def _():
    w = Inner()
    id = w.ask()
    assert step(w, id, "site")["ok"]
    assert w.do("cancel", id)["ok"]
    assert not w.do("list")
    assert w.W.kept is None

    id = bridge_first(w)
    answer = w.do("cancel", id)
    assert not answer["ok"] and answer["error"] == "it stands", answer
    assert w.do("list") == [id]
    assert w.up() is False
    watch_clear(w)


@test("a link that wants a bridge closes with the hall it joins: one set, up together; alone, or not dug yet, it is not asked for")
def _():
    w = Inner()
    w.W.set(55, 56, 52, 56, 100, "FLOOR")                 # (the link: two wide, from the hall to a second hall)
    w.W.set(46, 58, 57, 59, 100, "FLOOR")
    w.W.set(42, 46, 57, 59, 100, "FLOOR")                 # (the second hall opens on the room by the stair)
    w.W.changed()
    runs = [{"id": 1, "parent": 0, "ox": 0, "oy": 0, "dx": 1, "dy": 0, "len": 12}, {"id": 2, "parent": 0, "ox": 0, "oy": 8, "dx": 1, "dy": 0, "len": 12}]
    link = {"id": 3, "a": 1, "b": 2, "wide": 2, "bridge": True, "state": "marked", "tiles": [[x, y] for y in range(2, 7) for x in (10, 11)]}
    floor = {"id": 1, "z": 100, "stair": {"x": 45, "y": 50}, "runs": runs, "links": [link]}
    w.W.floors = w.lt([floor])
    assert w.do("ask_links").get("nothing_to_do") and w.do("report")["links"] == 0
    link["state"] = "open"
    w.W.floors = w.lt([floor])
    assert w.do("ask_links").get("nothing_to_do"), "no bridge stands at a hall of its yet"
    for y in range(52, 57):                               # (its rows spoilt: the hall is not begun alone)
        w.W.raw(57, y, 100).shape = "FORTIFICATION"
    for _ in range(9):
        r = w.do("search", True)
        if not r.get("searching"):
            break
    assert r.get("refused") and "a link of the hall has no place" in r["error"], r
    for y in range(52, 57):
        w.W.raw(57, y, 100).shape = "WALL"
    link_site = dict(w.W.IP.hall_links(w.lt(floor), 1)[1].site)
    mine = w.do("ask", {**link_site, "who": "mine"})["id"]
    for _ in range(9):
        r = w.do("search", True)
        if not r.get("searching"):
            break
    assert r.get("refused") and "another bridge" in r["error"], r
    assert w.do("list") == [mine]
    assert w.do("cancel", mine)["ok"]
    for _ in range(9):
        r = w.do("search")
        if not r.get("searching"):
            break
    assert r["ok"], r
    rows = {i: w.row(i) for i in w.do("list")}
    assert sorted(x["who"] for x in rows.values()) == ["link:1:3", "neck"] and len({x["set"] for x in rows.values()}) == 1, rows
    assert next(x for x in rows.values() if x["who"] != "neck")["wide"] == 2
    w.reload()
    for _ in range(14):
        for i in rows:
            r = w.do("step", i, {"gates": 0})
            assert not r.get("refused"), (i, r)
        w.W.work()
        w.pass_(300)
    assert [w.do("state", i) for i in rows] == ["ready", "ready"], w.do("report")
    neck = next(x for x in rows.values() if x["who"] == "neck")
    beyond = (62, neck["y"], 100)
    w.foe(*beyond)
    w.pass_(400)
    assert [w.do("state", i) for i in rows] == ["up", "up"] and w.group(*beyond) != w.group(36, 46, 100), w.do("report")
    watch_clear(w)


@test("floor search reports a wide room and finds a span in the hall")
def _():
    w = Inner()
    set_run(w, 40)
    refused(w.do("search", True), "its ends are no wall")
    assert not w.do("list")

    set_run(w, 45)
    answer = w.do("search")
    assert answer["ok"] and answer["stage"] == "site", answer
    work, = w.record()["list"]
    site = work["site"]
    assert work["id"] == answer["id"] and work["who"] == "neck"
    assert (site["floor"], site["run"], site["pid"]) == (1, 1, 7)
    assert 2 <= site["u"] <= 5
    assert (site["x"], site["y"], site["z"], site["home"]) == (45 + site["u"], 50, 100, "near")
    watch_clear(w)


@test("an undug hall is refused and rests even if the hall is dug right afterward")
def _():
    w = Inner()
    w.W.set(46, 58, 49, 51, 100, "WALL")
    w.W.changed()
    id = w.ask(who="neck")
    refused(w.do("step", id), "no plain floor")
    assert not w.do("list") and not list(w.W.bld.values())
    assert w.do("report")["refused"]["neck"]["retry_days"] == 84

    w.W.set(46, 58, 49, 51, 100, "FLOOR")
    w.W.changed()
    set_run(w, 45)
    refused(w.do("search"), "no plain floor")
    assert not w.do("list") and not list(w.W.bld.values())
    watch_clear(w)


def install_door_hooks(w):
    w.lua.execute("""
        local W = ...
        local g = W.IG.GAME
        local function door(p)
            local b = W.at(p.x, p.y, p.z)
            if b and b.kind == 'Door' then return b end
        end
        g.door_at = function(p) return door(p) ~= nil end
        g.take_door = function(p)
            local b = door(p)
            return b and W.dfh.buildings.deconstruct(b)
        end
        g.neck_open = function(w)
            local s = w.site
            W.floors[s.floor].runs[s.run].neck = false
            return true
        end
    """, w.W)


def neck_fort():
    w = Inner()
    set_run(w, 45, neck=True)
    for y in (49, 51):
        w.W.set(46, 46, y, y, 100, "WALL")
    w.W.nb += 1
    door = w.lt({"id": w.W.nb, "kind": "Door", "x": 46, "y": 50, "z": 100, "w": 1, "h": 1, "built": True})
    w.W.bld[door.id] = door
    w.W.changed()
    install_door_hooks(w)

    answer = w.do("search")
    assert answer["ok"] and answer["stage"] == "site", answer
    work, = w.record()["list"]
    id = w.ready(most=10, who=work["who"], **work["site"])
    assert id == answer["id"] and w.up() is False
    return w, id, door


@test("the neck is dug before the door is taken, including across a reload")
def _():
    for reload_after_dig in (False, True):
        w, id, door = neck_fort()
        assert step(w, id, "neck")["ok"]
        for y in (49, 51):
            tile = w.W.raw(46, y, 100)
            assert tile.shape == "WALL" and tile.designated
        assert not door.gone

        w.W.work()
        assert all(w.W.raw(46, y, 100).shape == "FLOOR" for y in (49, 51))
        assert not door.gone
        assert w.record()["list"][0].get("neck_done") is None
        if reload_after_dig:
            watch_clear(w)
            w.reload()
            install_door_hooks(w)

        assert "door" in waiting(step(w, id, "neck"))
        assert door.gone
        assert step(w, id, "neck")["ok"]
        assert w.record()["list"][0]["neck_done"] is True
        assert w.W.floors[1].runs[1].neck is False
        assert step(w, id, "done").get("nothing_to_do")
        watch_clear(w)


@test("a ready bridge leaves the neck alone while its project is open")
def _():
    w, id, door = neck_fort()
    w.W.project = True
    assert "project is still open" in waiting(step(w, id, "neck"))
    for y in (49, 51):
        tile = w.W.raw(46, y, 100)
        assert tile.shape == "WALL" and not tile.designated
    assert not list(w.W.orders.values())
    assert not door.gone and w.record()["list"][0].get("neck_done") is None

    w.W.project = False
    assert step(w, id, "neck")["ok"]
    assert all(w.W.raw(46, y, 100).designated for y in (49, 51))
    assert not door.gone
    watch_clear(w)


@test("switching inner bridges off stops a pending step")
def _():
    w = Inner()
    id = w.ask()
    assert w.do("set_switches", {"on": False})["ok"]
    answer = w.do("step", id)
    assert not answer["ok"] and answer.get("rejected") and "switched off" in answer["error"], answer
    assert w.do("state", id) == "asked" and not list(w.W.bld.values())
    assert w.record()["list"][0].get("judged") is None
    watch_clear(w)


@test("a newer saved record is never written")
def _():
    w = Inner(on=False)
    raw = {"v": 2, "next": 42, "switches": {"on": True}, "future": {"keep": [3, 5]}}
    w.W.site[w.W.IG.KEY] = w.lt(raw)
    w.W.IG.GAME.save = w.lua.eval("function() error('attempted to save a newer record') end")
    for action, args in (
        ("ask", (SITE,)),
        ("step", (42,)),
        ("cancel", (42,)),
        ("search", ()),
        ("ask_links", ()),
        ("set_switches", ({"on": False},)),
        ("keep_ground", ()),
        ("raise", (42,)),
        ("lower", (42,)),
    ):
        answer = w.do(action, *args)
        assert answer == {"ok": False, "error": "a newer record"}, (action, answer)
        assert w.record() == raw


@test("keep_ground reserves the two wall tiles at the ends of the bridge")
def _():
    w = Inner()
    w.ask()
    w.W.kept = None
    w.do("keep_ground")
    assert w.W.kept is not None
    assert dict(w.W.kept.items()) == {"48,48,100": True, "48,52,100": True}
    watch_clear(w)


@test("the report describes a ready bridge and its completed test")
def _():
    w = Inner()
    id = w.ready(most=10, who="orders", set="workroom")
    work, = w.record()["list"]
    now = w.W.tick
    assert w.row(id) == {
        "id": id,
        "who": "orders",
        "set": "workroom",
        "x": 48,
        "y": 50,
        "z": 100,
        "level": 100,
        "half": 1,
        "wide": 3,
        "home": "near",
        "state": "ready",
        "stage": "done",
        "mechanisms": 0,
        "up": False,
        "linked": True,
        "tested": (now - work["tested"]) // 1200,
        "moves": 2,
        "taken_down": 0,
        "days": (now - work["since"]) // 1200,
    }
    report = w.do("report")
    assert report["switches"] == {"on": True, "raise": True}
    assert report["bridges"] == [w.row(id)] and report["links"] == 0
    assert report["last"]["id"] == id and report["last"]["up"] is False
    assert report.get("look_error") is None
    watch_clear(w)


if __name__ == "__main__":
    sys.exit(finish())
