"""(0.111) One minecart line for deep stone: brain/planner_cartline.py, lua/ai-feat-cartline.lua."""

from __future__ import annotations

import planner_cartline as _c

FEATURE = {
    "name": "cartline",
    "config": dict(_c.CONFIG, cartline_cooldown_ticks=1200, cartline_cart_cooldown_ticks=7 * 1200, cartline_stop_cooldown_ticks=1200),
    "rules": [("late", _c.rule)],
    "classes": {k: "expansion" for k in ("cartline", "cartline_cart", "cartline_stop", "cart_step", "cart_stop")},
    "sections": {"cart_watch": {}},
    "words": {"cart_step": "the next step of the stone line", "cart_stop": "the stone line stops"},
    "themes": {k: "stone from the deep" for k in ("cartline", "cartline_cart", "cartline_stop")},
    "record": _c.record,
    "off": _c.off_rule,
}
