"""(0.109 u3) The magma forge hall: what the brain asks for (lua/ai-waterworks-forge.lua plans it). Off by default.

The old rule asks for one shop over one pit, and passes over every pipe and volcano: the water survey calls them
"blocked", by the pipe's own rim. With `magma_forge_on` the bridge is asked for a hall instead: magma led through
one proven gate into a basin under several shops. No form is the standard. What the fort needs and what it is say:

  shops   the wanted one first, then each other kind the fort works with fuel now; a second smelter and forge for a
          big fort; as many as the fort is big (magma_forge_shops_max at most)
  forms   from the charter's (or the language's) hall shape; without one, from the fort's own seed
  place   by the magma for a small or a careful fort (a short channel), else by the fort (short ways for the haulers)

The bridge tries these against the rock and takes the first that fits.

Switched off: no hall is begun; one still being dug is called off (its designations taken back). One whose gate and lever
are placed is finished: half a gate over magma is what must never be left, and the magma is let to a proven gate only.
"""

from __future__ import annotations

import zlib

from digest import _d, _l
from planner_core import PLANNER_CONFIG, Proposal
from util import int_or_none as _int

__all__ = ["on", "choice", "wants", "switched_off", "spot", "spot_at", "only_spots", "stone_for"]

# (0.111) facts and materials, both ON: neither moves magma
CONFIG = {
    "magma_volume_on": True,       # magma of a few tiles is no magma to build on (off: any tile will do, as before)
    "magma_safe_stone_on": True,   # the gate and its mechanisms ordered of a stone magma does not melt, by name
}
for _k, _v in CONFIG.items():
    PLANNER_CONFIG.setdefault(_k, _v)
SPOT = 100                         # lua/ai-waterworks-forge.lua MAGMA_SPOT: 7 to a full tile

FORMS = ("row", "facing", "court")
SHAPE_FORMS = {"plain": ("row", "facing"), "rounded": ("row", "court"), "nave": ("facing", "row"),
               "pillared": ("facing", "court"), "cruciform": ("court", "facing"), "octagonal": ("court", "facing"),
               "round": ("court", "row")}
ROUND = ("rounded", "octagonal", "round")
PLAIN = {"MagmaForge": "MetalsmithsForge", "MagmaSmelter": "Smelter", "MagmaGlassFurnace": "GlassFurnace",
         "MagmaKiln": "Kiln"}
RANK = {"pipe": 0, "volcano": 0, "pool": 0, "surface": 1, "sea": 3}
STAIR_MAX = 60             # lua/ai-waterworks.lua MAGMA_STAIR_MAX


def on(cfg) -> bool:
    return _d(cfg).get("magma_forge_on") is True


def _volume_on(cfg) -> bool:
    return _d(cfg).get("magma_volume_on", True) is not False


def spot(b, cfg=None) -> bool:
    """A magma body too small for any work (fort B, 25 Dec: every one over the sea was a single tile in a cavern).
    No volume in the report: never called so."""
    v = _int(_d(b).get("volume"))
    return _volume_on(cfg) and v is not None and v < SPOT


def spot_at(w: dict, tile, cfg=None) -> bool:
    """The body that this tile (the near box's highest magma) belongs to is a spot."""
    t = _d(tile)
    at = (t.get("x"), t.get("y"), t.get("z"))
    for b in _l(_d(w).get("waters")):
        if isinstance(b, dict) and b.get("kind") == "magma" and None not in at:
            if any(at == (_d(b.get(k)).get("x"), _d(b.get(k)).get("y"), _d(b.get(k)).get("z")) for k in ("top", "nearest")):
                return spot(b, cfg)
    return False


def only_spots(s: dict, cfg=None) -> str:
    """Why no work is begun: all magma a stair reaches is single tiles. "" when that is not so."""
    w = _d(s.get("water"))
    low = _int(_d(w.get("middle")).get("z_low"))
    n = deep = 0
    for b in _l(w.get("waters")):
        if not isinstance(b, dict) or b.get("kind") != "magma":
            continue
        z = _int(_d(b.get("top")).get("z", _d(b.get("nearest")).get("z")))
        if low is not None and z is not None and low - (z + 1) > STAIR_MAX:
            deep = max(deep, low - (z + 1))
        elif spot(b, cfg):
            n += 1
        else:
            return ""
    if not n:
        return ""
    return (f"no magma workshop: the magma within a stair's reach is {n} place(s) of a few tiles, too little to stand 4/7 "
            "under a workshop" + (f"; the rest lies {deep} levels under the fort ({STAIR_MAX} at most)" if deep else ""))


def stone_for(row: dict, n: int, cfg=None):
    """The stone a magma work's gate or mechanisms are ordered of: a token, "" none known (as before), None: the fort
    has no such stone lying free."""
    have = _d(row).get("magma_stones")
    if _d(cfg).get("magma_safe_stone_on", True) is False or not isinstance(have, (list, dict)):
        return ""
    rows = [x for x in _l(have) if isinstance(x, dict) and x.get("token") and (_int(x.get("n")) or 0) > 0]
    if not rows:
        return None
    return max(rows, key=lambda x: (min(_int(x["n"]), n), _int(x["n"])))["token"]


def switched_off(row: dict, cfg, proposals: list) -> bool:
    """A hall behind its rock while the switch is off: called off (True)."""
    if on(cfg) or row.get("style") != "hall" or row.get("stage") not in ("planned", "digging"):
        return False
    act = {"type": "water_work", "kind": "magma", "retire": True, "why": "switched off"}
    if row.get("shop"):
        act["shop"] = row["shop"]
    proposals.append(Proposal("waterworks_shut", act, "the magma forge hall is switched off: its digging taken back", 1))
    return True


def choice(s: dict, cfg=None) -> str:
    """The kind of magma a hall can be led from ("" none): never a cavern's, the sea only where a stair reaches it.
    The survey's "blocked" is not asked (the bridge walks the real way)."""
    w = _d(s.get("water"))
    low = _int(_d(w.get("middle")).get("z_low"))
    best = None
    for b in _l(w.get("waters")):
        if not isinstance(b, dict) or b.get("kind") != "magma" or b.get("magma") not in RANK \
                or spot(b, cfg):
            continue
        near = _d(b.get("nearest"))
        z = _int(near.get("z"))
        if z is None or (low is not None and low - z > STAIR_MAX):
            continue
        row = (RANK[b["magma"]], _int(near.get("d")) or _int(b.get("d")) or 0, b["magma"])
        best = row if best is None or row < best else best
    return best[2] if best else ""


def _shape(memory) -> str:
    try:
        from design import current
        lang = _d(current(_d(getattr(memory, "culture", None))))
        hall = lang.get("hall")
        shape = hall if isinstance(hall, str) else _d(hall).get("shape")
        if shape in SHAPE_FORMS:
            return shape
    except Exception:  # noqa: BLE001
        pass
    shape = _d(_d(getattr(memory, "culture", None)).get("charter")).get("shape")
    return shape if shape in SHAPE_FORMS else ""


def wants(s: dict, memory, cfg: dict, shop: str) -> dict:
    """The action's `forge` part: {shops, forms, place, cut}."""
    b = _d(s.get("buildings"))
    have = {**_d(b.get("workshops")), **_d(b.get("furnaces"))}
    people = _int(_d(s.get("dwarves")).get("total")) or 0
    shops = [shop] + [m for m, plain in PLAIN.items() if m != shop and have.get(plain) and not have.get(m)]
    if people >= 80:
        shops.append("MagmaSmelter")
    if people >= 120:
        shops.append("MagmaForge")
    most = int(cfg.get("magma_forge_shops_max", 6))
    shops = shops[:max(1, min(most, 2 if people < 40 else 4 if people < 120 else most))]
    shape = _shape(memory)
    if shape:
        forms = list(SHAPE_FORMS[shape])
    else:
        seed = _d(getattr(memory, "culture", None)).get("seed") or _d(_d(s.get("water")).get("middle"))
        k = zlib.crc32(str(seed).encode("utf-8")) % len(FORMS)
        forms = list(FORMS[k:] + FORMS[:k])
    caution = _int(_d(_d(s.get("settings")).get("traits")).get("caution")) or 0
    return {"shops": shops, "forms": forms, "place": "source" if people < 60 or caution >= 50 else "fort",
            "cut": shape in ROUND}
