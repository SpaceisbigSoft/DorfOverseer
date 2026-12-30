"""Exercise inner bridge placement and refusal in a dug fort."""
from __future__ import annotations

import sys
from functools import cache

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def first(value):
    return value[0] if isinstance(value, tuple) else value


def fort(neck: bool = False) -> EW.Embark:
    E = EW.Embark("flat")
    result = first(E.act("found_fort", wide=True))
    assert result["ok"], result
    E.work()
    E.inside(4)

    projects = (
        ("workshops", "shops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("bedrooms", "beds", {"rooms": 12, "room_size": 3}),
    )
    for kind, tag, options in projects:
        for _ in range(300):
            result = first(E.act("start_project", kind=kind, floor={"run_max": 30, "neck": neck, "tag": tag}, **options))
            if not any(result.get(key) for key in ("searching", "looking", "again")):
                break
            E.W.tick(30)
        else:
            raise AssertionError(f"{kind} search did not finish: {result}")
        assert result["ok"], result
        E.finish()
        E.work()
        E.inside(4)
        E.finish()
    return E


def report(E):
    return first(E.call(E.mod("ai-bridge").SECTIONS["inner_bridges"], {"tier": "daily"}))


def search(ask):
    for _ in range(24):
        result = first(ask())
        if not result.get("searching"):
            return result
    raise AssertionError(f"inner bridge search did not finish: {result}")


def join(E):
    E.lua.globals().GG = E.mod("ai-inner-game")
    E.lua.execute("GG.GAME.count = function() return {beds = 1, food = 1, drink = 1, folk = 1} end")
    result = first(E.act("inner_bridge_switch", switches={"on": True, "raise": True}))
    assert result["ok"], result
    site = search(lambda: E.act("inner_bridge", op="search"))
    assert site["ok"] and site.get("stage") == "site", site

    placed = 0
    for _ in range(8):
        result = first(E.act("inner_bridge", op="step", gates=0))
        if result.get("waiting"):
            break
        assert result["ok"], result
        if result.get("placed"):
            assert result.get("what") == "bridge", result
            placed += result["placed"]
        E.work()
        E.W.tick(300)
    else:
        raise AssertionError(f"the lever did not wait: {result}")
    assert placed == 1, placed
    assert result.get("stage") == "build" and result.get("mechanisms") == 3, result

    bridge, = E.placed("Bridge")
    assert not E.placed("Trap")
    status, = report(E)["bridges"]
    assert status["id"] == site["id"], status
    assert status["mechanisms"] == 3 and status["wants"] == "lever", status

    game = E.mod("ai-inner-game")
    work, = first(E.call(game.load))["list"]
    piece = first(E.call(game.layout, work))["pieces"][0]
    assert bridge["text"] == piece["text"] and bridge["text"][0] == "g" and bridge["text"][2:] in ("(3x1)", "(1x3)"), bridge
    return piece


def span(piece):
    x, y, z, w, h = (piece[key] for key in ("x", "y", "z", "w", "h"))
    assert (w, h) in ((3, 1), (1, 3)), piece
    dx, dy = int(w == 3), int(h == 3)
    tiles = [(x + i * dx, y + i * dy, z) for i in range(3)]
    ends = [(x + i * dx, y + i * dy, z) for i in (-1, 3)]
    return tiles, ends


@cache
def bridge_distance(neck: bool) -> int:
    E = fort(neck)
    piece = join(E)
    tiles, ends = span(piece)
    for tile in tiles:
        assert E.W.peek(*tile).shape == "FLOOR", tile
    for end in ends:
        assert E.W.peek(*end).shape == "WALL", end

    floors = first(E.call(E.mod("ai-inner-game").GAME.floors))
    floor, = (floor for floor in floors if floor["z"] == piece["z"])
    axis = "x" if piece["w"] == 1 else "y"
    distance = abs(piece[axis] - floor["stair"][axis])
    assert not E.errors, E.errors
    return distance


@test("Inner bridges start switched off")
def _():
    E = fort()
    game = E.mod("ai-inner-game").GAME
    placed = E.placed()
    assert first(E.call(game.load)) == {}
    status = report(E)
    assert not status["bridges"], status
    assert status["switches"] == {"on": False, "raise": False}, status
    step = first(E.act("inner_bridge", op="step"))
    assert step["ok"] is False and step.get("rejected"), step
    search(lambda: E.call(E.mod("ai-inner-bridge").search, True))
    assert E.placed() == placed
    assert first(E.call(game.load)) == {}
    assert not E.errors, E.errors


@test("A three-tile hall bridge is placed once and its lever waits")
def _():
    assert bridge_distance(False) > 0


@test("A neck moves the bridge one column farther from the stair")
def _():
    assert bridge_distance(True) == bridge_distance(False) + 1


@test("Both bridge end walls are protected from digging")
def _():
    E = fort()
    tiles, ends = span(join(E))
    forbidden = E.mod("ai-util").dig_forbidden
    for end in ends:
        assert first(E.call(forbidden, *end)), end

    beyond = [(x + 6 * (x - tx), y + 6 * (y - ty), z) for (x, y, z), (tx, ty, _) in zip(ends, (tiles[0], tiles[-1]))]
    rock = next((point for point in beyond if E.W.peek(*point).shape == "WALL"), None)
    assert rock is not None, beyond
    assert first(E.call(forbidden, *rock)) is None, rock
    assert not E.errors, E.errors


@test("A fort without supplies is refused again immediately on the same day")
def _():
    E = fort()
    result = first(E.act("inner_bridge_switch", switches={"on": True, "raise": True}))
    assert result["ok"], result
    refused = search(lambda: E.act("inner_bridge", op="search"))
    assert refused["ok"] is False and refused.get("refused"), refused
    assert any(x in refused["error"] for x in ("part the beds from the food", "no beds, food and drink")), refused

    load = E.mod("ai-inner-game").GAME.load
    record = first(E.call(load))["no"]["neck"]
    retry = first(E.act("inner_bridge", op="search"))
    assert retry["ok"] is False and retry.get("refused") and not retry.get("searching"), retry
    assert retry["error"] == refused["error"], retry
    assert first(E.call(load))["no"]["neck"] == record
    assert not E.placed("Bridge")
    assert not E.errors, E.errors


@test("a link the fort's own hall_link orders: read back from the save, its bridge goes where the link said, three wide, rock at both ends")
def _():
    import test_120_links_join as LJ
    E, B = LJ.founded()
    floor = LJ.level(E, B)
    store = LJ.first(B.load_floors())
    store.floors[len(store.floors)].runs[3].parent = 0            # (two halls of their own by the stair)
    store.floors[len(store.floors)].runs[2].tag = "other"
    LJ.first(B.save_floors(store))
    said = LJ.start(E, "hall_link", guard=True)
    assert said["ok"] and said["bridge"] is True, said
    saved = LJ.saved_floor(E, B, floor)
    link, = saved["links"]
    assert link["bridge"] is True and "bridge_at" not in link, link
    P = E.mod("ai-inner-plan")
    site = LJ.call(E, P.link_site, saved, link)
    span = LJ.call(E, P.span, site)
    at = said["bridge_at"]
    assert (at["x"], at["y"], at["z"]) in {(t["x"], t["y"], t["z"]) for t in span["tiles"]} and len(span["tiles"]) == link["wide"], (said, span)
    along = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[said["bridge_dir"]]
    assert along in ((site["dx"], site["dy"]), (-site["dx"], -site["dy"])), (said, site)
    assert all(E.W.peek(t["x"], t["y"], t["z"]).shape == "WALL" for t in span["ends"]), span


if __name__ == "__main__":
    sys.exit(finish())
