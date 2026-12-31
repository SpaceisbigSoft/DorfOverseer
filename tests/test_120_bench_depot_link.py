"""Run the real depot link action on a placed depot on Volcano1."""
from __future__ import annotations

import gzip
import json
import sys

from harness import ROOT, finish, need_lua, test

sys.path.append(str(ROOT / "tools"))
import ground_years as G  # noqa: E402

LAND = str(ROOT / "tests" / "fixtures" / "f120" / "volcano1.embark.json.gz")


def placed_depot():
    need_lua()
    with gzip.open(G.FIRST, "rt", encoding="utf-8") as source:
        fort = G.Fort(json.load(source), LAND)
    e = fort.E
    z = 175
    depot = {"x": 152, "y": 139, "z": z}
    gate = {"x": 149, "y": 139, "z": z}
    lever = {"x": 143, "y": 139, "z": z}
    for p in (depot, gate, lever):
        assert e.W.group(p["x"], p["y"], z) == e.W.home()
    e.W.building("TradeDepot", 150, 137, 154, 141, z, e.table({"accessible": True}))
    bridge = e.W.building("Bridge", 149, 138, 149, 140, z, e.table({"text_": "ga(1x3)"}))
    trigger = e.W.building("Trap", 143, 139, 143, 139, z, e.table({"trap_type": e.g.df.trap_type.Lever}))
    b = e.mod("ai-builder")
    b.site_put(b.DEEP_DEPOT_KEY, e.table({
        "stage": "placed", "inside": True, "depot": depot, "gate": gate, "lever": lever,
        "start": gate, "dir": [1, 0], "levels": 1, "tiles": [],
        "hall": {"x1": 148, "x2": 156, "y1": 135, "y2": 143, "z": z},
    }), True)
    return fort, bridge, trigger


@test("Volcano1 depot waits for mechanisms, reserves two, and recognizes the finished link")
def _():
    fort, bridge, trigger = placed_depot()
    e = fort.E
    sections = e.mod("ai-bridge").SECTIONS

    def section(name):
        got = e.call(sections[name], {"tier": "daily"})
        return got[0] if isinstance(got, tuple) else got

    parts = e.g.df["global"].world["items"].other.TRAPPARTS
    gates = e.mod("ai-gates")
    assert section("inner_depot")["step"] == "link"
    assert section("receiving")["why"] == "the depot is still being joined"
    before = e.act("inner_depot")
    assert not before["ok"] and before["free_mechanisms"] == 0 and trigger.jobs.n_ == 0, before

    fort.rock = True
    fort.w["orders"] = [{"recipe": "mechanisms", "amount_total": 3, "_asked": fort.day - 6}]
    fort._stores(7)
    assert fort.w["stocks"]["mechanisms_free"] == 3
    assert parts.n_ == 3
    fort._stores(7)
    preview = e.act("inner_depot", dry_run=True)
    assert preview["ok"] and parts.n_ == 3 and trigger.jobs.n_ == 0, preview
    assert gates.mechanism_counts().usable == 3

    asked = e.act("inner_depot")
    ids = set(asked.get("mechanism_ids") or [])
    assert asked["ok"] and len(ids) == 2, asked
    assert trigger.jobs.n_ == 1 and trigger.jobs[0].id == asked["job_id"]
    assert section("inner_depot")["waiting"] is True
    counts = gates.mechanism_counts()
    assert (counts.usable, counts.reserved) == (1, 2)
    assert {parts[i].id for i in range(parts.n_) if parts[i].flags.in_job} == ids

    # The next bench answer sees the pending job, then its work pass completes it.
    again = fort.answer({"type": "inner_depot"}, None)
    assert again["step"] == "link" and not again["ok"], again
    assert trigger.jobs.n_ == 0 and parts.n_ == 3
    assert fort.w["stocks"]["mechanisms"] == fort.w["stocks"]["mechanisms_free"] == 1
    fort._stores(7)
    installed = bridge.contained_items[0].item, trigger.contained_items[0].item
    assert {item.id for item in installed} == ids
    assert all(item.flags.in_building and not item.flags.in_job for item in installed)
    assert trigger.linked_mechanisms.n_ == 1 and parts.n_ == 3
    assert section("inner_depot")["step"] == "raise"
    duplicate = e.call(gates.link_lever, trigger.id, bridge.id, False)
    assert not duplicate["ok"] and duplicate["error"] == "that lever is already linked to it", duplicate
    assert section("receiving")["why"] == "the depot is still being joined"
    assert fort.w["stocks"]["mechanisms"] == fort.w["stocks"]["mechanisms_free"] == 1
    assert fort.w["entrances"]["free_mechanisms"] == 1
    assert not e.errors, e.errors

    fort.did({"type": "place_traps", "count": 1}, {"ok": True})
    fort._stores(7)
    assert gates.mechanism_counts().usable == fort.w["stocks"]["mechanisms_free"] == 0

    # A later safety scan can mark the depot joined. The court switch still governs admission.
    assert e.act("receiving_switch", court=False)["ok"]
    b = e.mod("ai-builder")
    record = b.deep_depot_data()
    record.joined = b.now_tick()
    b.site_put(b.DEEP_DEPOT_KEY, record, True)
    court = e.call(e.mod("ai-receiving").report, {"want": True})
    assert court["stage"] == "none" and court["why"] == "the receiving court is switched off", court


@test("The report-only bench still makes mechanisms and debits traps")
def _():
    with gzip.open(G.FIRST, "rt", encoding="utf-8") as source:
        legacy = G.FY.Fort(json.load(source))
    legacy.w["orders"] = [{"recipe": "mechanisms", "amount_total": 3, "_asked": legacy.day - 6}]
    legacy._stores(7)
    assert legacy.w["stocks"]["mechanisms_free"] == legacy.w["entrances"]["free_mechanisms"] == 3
    legacy.did({"type": "place_traps", "count": 2}, {"ok": True})
    assert legacy.w["stocks"]["mechanisms_free"] == legacy.w["entrances"]["free_mechanisms"] == 1


@test("Volcano1 depot leaves raise only when its bridge blocks the walking map")
def _():
    fort, bridge, trigger = placed_depot()
    e = fort.E
    e.W.people(140, 139, bridge.z)
    e.W.add_mechanisms(2)
    assert e.act("inner_depot")["ok"]
    e.work()
    b = e.mod("ai-builder")
    # Seed a passage already planned behind the hall, with its rock still in place.
    record = b.deep_depot_data()
    record.passage = e.table([{"x": x, "y": 139, "z": bridge.z} for x in range(157, 160)])
    for p in record.passage.values():
        e.W.set(p.x, p.y, p.z, "WALL", e.table({"mat": "STONE", "hidden": False}))
    b.site_put(b.DEEP_DEPOT_KEY, record, True)
    sections = e.mod("ai-bridge").SECTIONS
    gates = e.mod("ai-gates")
    walk_group = e.g.dfhack.maps.getWalkableGroup

    def depot():
        return e.call(sections.inner_depot, {"tier": "daily"})[0]

    def gate_groups():
        return [walk_group(e.g.xyz2pos(bridge.x1, y, bridge.z)) for y in range(bridge.y1, bridge.y2 + 1)]

    assert depot()["step"] == "raise"
    assert gate_groups() == [e.W.home()] * 3
    e.W.people(bridge.centerx, bridge.centery, bridge.z)
    assert e.call(gates.pull_instant, trigger.id) == (False, "own on it")
    assert not depot().get("gate_up")
    e.W.people(140, 139, bridge.z)
    pulled = e.act("inner_depot")
    assert pulled["ok"] and pulled["step"] == "raise", pulled
    raised = depot()
    assert raised["step"] == "passage" and raised["gate_up"], raised
    assert e.g.df["global"].world.reindex_pathfinding is True
    blocked = e.g.df.tile_building_occ.Impassable
    assert all(e.W.peek(bridge.x1, y, bridge.z).bocc == blocked for y in range(bridge.y1, bridge.y2 + 1))
    assert gate_groups() == [0] * 3
    assert e.call(gates.bridge_steps, e.W.units[1], bridge) is None
    receiving = e.call(sections.receiving, {"tier": "daily"})[0]
    assert receiving["why"] == "the depot is still being joined", receiving

    assert e.call(gates.pull_instant, trigger.id) is True
    assert not depot().get("gate_up") and gate_groups() == [e.W.home()] * 3
    assert not e.errors, e.errors


if __name__ == "__main__":
    sys.exit(finish())
