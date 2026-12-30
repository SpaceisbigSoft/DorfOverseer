"""(0.120, package 1) A new level's reason sent along with it, for the works' book (lua/ai-stages-book.lua).

Apart from features/f_stages.py, which keeps the reasons (memory.ext["stages"]["why"]): overseer_cycle imports
this before the feature files are there.
"""

from __future__ import annotations

from digest import _d


def with_why(action, memory):
    try:
        if action.get("type") == "start_project" and "why" not in action:
            kind = action.get("kind")
            if isinstance(kind, str):
                ext = _d(getattr(memory, "ext", None))
                why = _d(_d(ext.get("stages")).get("why")).get(kind)
                if isinstance(why, str):
                    return {**action, "why": why}
    except Exception:
        return action
    return action
