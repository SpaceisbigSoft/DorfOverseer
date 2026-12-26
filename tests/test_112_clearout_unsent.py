"""0.112 clear-out: no bridge action that nothing sends, no rule in the waiting table that no planner asks.

An action the bridge offers is named by the brain (a rule, the loop, the ruler), a tool, or is on BY_HAND with
its reason. The tables that only describe actions (words, classes, dry runs) don't count as a sender.

    python tests/test_112_clearout_unsent.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

BY_HAND = {"cavern_garden_plan": "a dry look at a cavern garden's place (docs/study-site.md)"}
TABLES = {"overseer_words.py", "hold_classes.py", "selftest_dry.py", "suggest_inbox.py"}


def feature_actions() -> set:
    """The keys of each feature file's `actions = {...}` (the hub alone does not load them)."""
    out = set()
    for p in (ROOT / "lua").glob("ai-feat-*.lua"):
        src = re.sub(r"--[^\n]*", "", p.read_text(encoding="utf-8"))
        src = re.sub(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", "''", src)
        for m in re.finditer(r"\bactions\s*=\s*\{", src):
            brace, block, before = 1, 0, "{"
            toks = re.findall(r"\w+|[^\s\w]", src[m.end():])
            for t, after in zip(toks, [*toks[1:], ""]):
                if brace == 1 and not block and before in "{," and after == "=" and t.isidentifier():
                    out.add(t)
                block += {"function": 1, "if": 1, "do": 1, "end": -1}.get(t, 0)
                brace += {"{": 1, "}": -1}.get(t, 0)
                before = t
                if not brace:
                    break
    return out


@test("every action of the bridge has a sender in the brain or a tool, or is one used by hand")
def _():
    need_lua()
    import bridge_behaviour as BB
    acts = {str(k) for k in BB.hub().ACTIONS.keys()}
    feats = feature_actions()
    assert len(acts) > 200 and {"show_artifact", "cavern_garden_plan", "orders_first"} <= feats, (len(acts), len(feats))
    acts |= feats
    src = "\n".join(p.read_text(encoding="utf-8") for d in ("brain", "tools") for p in (ROOT / d).rglob("*.py")
                    if p.name not in TABLES and p.parent.name != "effects")
    src = re.sub(r"#[^\n]*", "", src)
    named = set(re.findall(r"""["'](\w+)["']""", src))
    unsent = acts - named
    assert unsent == set(BY_HAND), f"sent by nothing: {sorted(unsent - set(BY_HAND))}; sent after all: {sorted(set(BY_HAND) - unsent)}"
    gone = {"clear_webs", "reset_cage_traps", "display_artifact"}
    assert not gone & acts


@test("a rule on the waiting list, or seen to act since, is still asked by some planner; one taken out is not")
def _():
    import planner_waits as WA
    tables = TABLES | {"planner_waits.py", "planner_slot_order.py", "planner_refusal_streak.py", "planner_calm_slots.py", "planner_core_fort.py"}
    src = "\n".join(re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8")) for p in (ROOT / "brain").rglob("*.py")
                    if p.name not in tables and p.parent.name != "effects")
    named = set(re.findall(r"""["'](\w+)["']""", src)) | {f"cleanup_{k}" for k in ("dead", "items", "spatter", "units")}
    named |= {f"{k}_dry" for k in named if k.startswith("cleanup_")}         # (planner_cleanup builds these names)
    named |= {f"crafts_{k}" for k in named}                                  # (planner_crafts too)
    assert not (set(WA.WAITS) | set(WA.ACTED)) - named, (set(WA.WAITS) | set(WA.ACTED)) - named
    asked = set(re.findall(r"""Proposal\(\s*["'](\w+)["']""", src))
    assert not WA.GONE & asked, WA.GONE & asked


if __name__ == "__main__":
    finish()
