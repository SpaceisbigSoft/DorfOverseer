"""(0.109.2) The entrance the siege workshop goes by.

place_siege_shop searches free floor by one entrance first (lua/ai-siege.lua
shop_spot, 15 tiles), then outward from it; its parts and arrows are carried to
the engines. The rule named the report's first entrance. Since 0.105.148 the
scan lists them in map order (z, y, x), so the first is the lowest: in the night's
four forts (24 Dec) a stair at z165 or z168 with no fortification at all, while
the great gate at z170 with its fortifications (2 or 3 posts) stood second or
third. Now: where an engine stands, else where one can stand, else the
most shooting posts, then fortifications; the first of equals.
"""

from __future__ import annotations

__all__ = ["shop_entrance", "nearest_entrance"]


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def shop_entrance(ents: list) -> dict | None:
    def worth(e: dict) -> tuple:
        return (min(1, _n(e.get("engines_near"))), isinstance(e.get("engine_spot"), dict),
                _n(e.get("posts")), _n(e.get("fortifications")), e.get("kind") == "surface")
    return max(ents, key=worth, default=None)       # (max keeps the first of equals)


def nearest_entrance(ents: list, o: dict) -> dict | None:
    """The one nearest to the opening `o` (planner_lure's shooting post)."""
    return min(ents, key=lambda e: max(abs(_n(e.get("x")) - _n(o.get("x"))), abs(_n(e.get("y")) - _n(o.get("y")))),
               default=None)
