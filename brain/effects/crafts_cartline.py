"""(0.118) What the stone line of the package 9.5 promises (read by the effect ledger)."""

from __future__ import annotations


def moved(r):
    w = r.get("cart_watch") if isinstance(r, dict) else None
    v = w.get("moved") if isinstance(w, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


PACKAGE = "9.5"
SWITCH = "cartline_on"
TITLE = "One cart line for deep stone"
EFFECTS = [{"action": "cart_told", "what": "a hundred stones brought up", "within_days": 2, "check": lambda b, n, a, r: None if moved(n) is None else moved(n) >= 100}]
MEASURES = [{"name": "stones brought up by the cart so far", "read": moved, "good": ">= 100", "over": "last"}]
DONE = "100 stones moved"
