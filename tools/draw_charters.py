"""The same site under the six example charters, drawn (dev109).

    python tools/draw_charters.py --out <folder> [--state <report.json[.gz]>]

Each charter goes the game's road: ruler_charter.apply on the site's report, the design language of
planner_design, each level's style from planner_guided and floor grammar from masterplan_floors, and then
the real builder (lua/ai-builder and the floor modules) on the tests' fake fort of solid rock. The same
levels are asked for each time, the halls in the charter's order. What the real site's water, caverns and
old digging do to a plan is not in the picture, nor is what the dwarves get done.

Needs lupa and Pillow. The furniture's colour is the charter's stone tone (as an example: which stone it
really is depends on what the miners bring up).
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "brain" / "tools")]

import test_b16_floors_end_to_end as F  # noqa: E402  (the fake fort; its tests run on import, quietly)

HALLS = [{"kind": "temple", "size": "shrine"}, {"kind": "library", "bookcases": 8}, {"kind": "tavern", "tables": 8},
         {"kind": "dining", "tables": 12}, {"kind": "jail", "cells": 4}, {"kind": "barracks", "beds": 8}]
HOMES = [{"kind": "workshops", "shops": ["Still", "Kitchen", "Masons", "Carpenters"]},
         {"kind": "bedrooms", "rooms": 8, "room_size": 3}, {"kind": "bedrooms", "rooms": 8, "room_size": 3},
         {"kind": "workshops", "shops": ["Craftsdwarfs", "Loom"]}]
Z = {"halls": 63, "homes": 62}
TONE = {"dark": (70, 66, 112), "light": (232, 226, 210), "warm": (196, 104, 62), "cool": (72, 128, 176)}
ROCK, FLOOR, INLAY, STAIR = (38, 34, 32), (150, 140, 128), (206, 196, 180), (230, 200, 60)
PX = 7


def plan_for(charter: dict, state: dict):
    """[(level, action)] as the planner would send them, and the picture's words."""
    import culture
    import masterplan_floors
    import planner_design
    import planner_guided
    import ruler_charter as C
    from planner_core import PLANNER_CONFIG, Memory, Proposal
    m = Memory()
    m.culture = dict(culture.new_history(), seed="Hammerstirred")
    traits = state["settings"]["traits"]
    m.ext = {"ruler": {"charter": charter}} if charter else {}
    cfg = dict(PLANNER_CONFIG, ruler_mode="scripted" if charter else "off")
    planner_design.design_rule(state, traits, cfg, [], [], m)
    order = [C.LADDER.get(k, k).replace("great hall", "dining") for k in C.order(charter or {})]
    halls = sorted(HALLS, key=lambda a: order.index(a["kind"]) if a["kind"] in order else 99)
    out = []
    for where, levels in (("halls", halls), ("homes", HOMES)):
        for a in levels:
            profile = culture.profile_from(traits, m.culture)
            act = dict(copy.deepcopy(a), type="start_project", style=planner_guided.level_style(profile, m, a["kind"],
                                                                                              False, False))
            floor = masterplan_floors._grammar_keys(m, act, traits, cfg)
            act["floor"] = dict(floor, elevs=[Z[where]], tag=where)
            p = Proposal("build", act, "", 6)
            ctx = SimpleNamespace(memory=m, cfg=cfg, traits=traits, now=0)
            C.taboo_filter(state, ctx, [p], [])                    # its statues, when they are the taboo
            out.append((where, p.action))
    C.release(m)
    return out


def build(actions) -> list[str]:
    F._reset()
    missed = []
    for _where, a in actions:
        kw = {k: v for k, v in a.items() if k != "type"}
        r = F.start(True, **copy.deepcopy(kw))
        big = F.plain(r.floor_big) if r.floor_big is not None else None
        need = big.get("need") if isinstance(big, dict) else None
        if r.floor is None and need:                 # a longer hall next time, as masterplan_floors.note_result does
            kw["floor"] = dict(kw["floor"], run_max=need)
        r = F.start(**kw)
        if not r.ok or r.floor is None:
            missed.append(f"{a['kind']}: {str(r.not_on_floor)[:90]}")
    return missed


def picture(z: int, tone: str):
    from PIL import Image, ImageDraw
    half = 58
    im = Image.new("RGB", ((2 * half + 1) * PX,) * 2, ROCK)
    d = ImageDraw.Draw(im)

    def put(x, y, colour, inset=0):
        x, y = (x - F.SX + half) * PX, (y - F.SY + half) * PX
        d.rectangle([x + inset, y + inset, x + PX - 1 - inset, y + PX - 1 - inset], fill=colour)
    for x, y, _z in F.designated(z):
        put(x, y, FLOOR)
    for p in F.projects():                                          # the motif, engraved (or smoothed) in the floor
        if p.z == z and p.summary.inlay:
            dug = F.proj_tiles(p)
            for c in F.lua_list(p.cells.engrave):
                if (p.anchor.x + c.x, p.anchor.y + c.y) in dug:
                    put(p.anchor.x + c.x, p.anchor.y + c.y, INLAY)
    for p in F.projects():
        if p.z != z:
            continue
        for c in F.lua_list(p.cells.build):
            for x, y in F.cell_tiles(c.text, p.anchor.x + c.x, p.anchor.y + c.y):
                if str(c.text) == "s":
                    put(x, y, (250, 214, 90))                       # a statue
                    put(x, y, TONE[tone], 2)
                elif str(c.text) == "b":
                    put(x, y, (134, 94, 52), 1)                     # a bed: always wood
                elif str(c.text).startswith("w"):                   # a workshop, 3 x 3
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            put(x + dx, y + dy, (112, 92, 64))
                else:
                    put(x, y, TONE[tone])
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            put(F.SX + dx, F.SY + dy, FLOOR)
    put(F.SX, F.SY, STAIR)
    r = 40 * PX                                      # cut to the plan, at least 40 tiles each way
    from PIL import ImageChops
    x1, y1, x2, y2 = ImageChops.difference(im, Image.new("RGB", im.size, ROCK)).getbbox()
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    r = max(r, (x2 - x1) // 2 + 2 * PX, (y2 - y1) // 2 + 2 * PX)
    out = Image.new("RGB", (2 * r, 2 * r), ROCK)
    out.paste(im, (r - cx, r - cy))
    return out.resize((640, 640), Image.LANCZOS)


def main(argv=None) -> int:
    from PIL import Image, ImageDraw, ImageFont
    import ruler_charter as C
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--state", default=str(ROOT / "tests/fixtures/f106/states/e-y250-spring.json.gz"))
    ap.add_argument("--sheet", default="all-six.png")
    a = ap.parse_args(argv)
    raw = Path(a.state).read_bytes()
    state = json.loads(gzip.decompress(raw) if a.state.endswith(".gz") else raw)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        font, small = ImageFont.truetype("DejaVuSans-Bold.ttf", 24), ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = small = ImageFont.load_default()
    sheet, tiles = [], {}
    for name, charter in [("No charter", None), *C.EXAMPLES.items()]:
        acts = plan_for(charter, copy.deepcopy(state))
        missed = build(acts)
        g = (charter or {}).get("grammar") or {}
        tiles[name] = {w: {(x, y) for x, y, _z in F.designated(z)} for w, z in Z.items()}
        panels = [picture(z, g.get("stone", "dark")) for z in Z.values()]
        w, h = panels[0].size
        im = Image.new("RGB", (2 * w + 30, h + 92), (246, 243, 236))
        d = ImageDraw.Draw(im)
        words = " · ".join(f"{k} {g[k]}" for k in ("shape", "stone", "motif", "spacing") if k in g) \
            or "the rules' own language (War-hold)"
        d.text((12, 8), name, font=font, fill=(30, 26, 22))
        rooms = next((x["style"].get("rooms") for _w, x in acts if x["kind"] == "bedrooms"), None)
        d.text((12, 40), words + (f" · rooms {rooms or 'in rows'}" if charter else "") + (f" · danger {charter['danger']} · {charter['taboo']}" if charter else ""),
               font=small, fill=(70, 62, 54))
        d.text((12, 62), "Halls: " + ", ".join(x["kind"] for w_, x in acts if w_ == "halls")
               + ("  (not on this floor: " + ", ".join(missed) + ")" if missed else ""), font=small, fill=(70, 62, 54))
        im.paste(panels[0], (10, 86))
        im.paste(panels[1], (w + 20, 86))
        im.save(out / (name.lower().replace(" ", "-") + ".png"))
        sheet.append(im)
        dug = len(tiles[name]["halls"]) + len(tiles[name]["homes"])
        print(f"{name}: {dug} tiles; missed {missed}; hall style "
              f"{next(x['style'] for w_, x in acts if x['kind'] == 'dining')}")
    w, h = sheet[1].size
    big = Image.new("RGB", (w * 2 + 20, h * 3 + 20), (246, 243, 236))
    for i, im in enumerate(sheet[1:]):
        big.paste(im, ((i % 2) * (w + 20), (i // 2) * (h + 10)))
    big.resize((big.width // 2, big.height // 2), Image.LANCZOS).save(out / a.sheet)
    names = list(tiles)
    print("shared dug tiles, halls floor / homes floor (100% = the same plan):")
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            both = [100 * len(tiles[x][k] & tiles[y][k]) // max(1, len(tiles[x][k] | tiles[y][k])) for k in Z]
            print(f"  {x} / {y}: {both[0]}% / {both[1]}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
