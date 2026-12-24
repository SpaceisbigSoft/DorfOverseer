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
from planner_core import Proposal
from util import int_or_none as _int

__all__ = ["on", "choice", "wants", "switched_off"]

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


def switched_off(row: dict, cfg, proposals: list) -> bool:
    """A hall behind its rock while the switch is off: called off (True)."""
    if on(cfg) or row.get("style") != "hall" or row.get("stage") not in ("planned", "digging"):
        return False
    act = {"type": "water_work", "kind": "magma", "retire": True, "why": "switched off"}
    if row.get("shop"):
        act["shop"] = row["shop"]
    proposals.append(Proposal("waterworks_shut", act, "the magma forge hall is switched off: its digging taken back", 1))
    return True


def choice(s: dict) -> str:
    """The kind of magma a hall can be led from ("" none): never a cavern's, the sea only where a stair reaches it.
    The survey's "blocked" is not asked (the bridge walks the real way)."""
    w = _d(s.get("water"))
    low = _int(_d(w.get("middle")).get("z_low"))
    best = None
    for b in _l(w.get("waters")):
        if not isinstance(b, dict) or b.get("kind") != "magma" or b.get("magma") not in RANK:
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
