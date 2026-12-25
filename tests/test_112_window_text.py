"""(0.112, 7.5) The window as the player sees it: sizes as DFHack 53.17 draws them, no word cut, each switch explained.

DFHack takes 2 off each side of a window (its frame, and widgets.Window's frame_inset = 1), prints a label's text in
label_width columns and cuts the rest, and wraps the tab bar when the tabs are wider than the window (library/lua/gui.lua
compute_frame_body, gui/widgets/labels/label.lua render_text, gui/widgets/tab_bar.lua at 53.17-r1).

    python tests/test_112_window_text.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import gui_behaviour as GB  # noqa: E402
import window_words  # noqa: E402

RULES = (ROOT / "lua/gui/ai-overseer-rules.lua").read_text(encoding="utf-8")


def inside(win):
    return int(win.frame.w) - 4, int(win.frame.h) - 4


def env():
    GB.window()
    return GB._S["env"]


@test("the ten tabs stand on one row and no page has a row below what is shown (at 122 x 42 the Rules tab lost its last two)")
def _():
    win = GB.window()
    w, h = inside(win)
    tabs = win.subviews[1]
    assert sum(len(x) + 4 for x in tabs.labels.values()) <= w, w
    rows = h - 3 - 9                                      # the pages: t = 3, b = 9
    for name in ("RulesPage", "MilitaryPage", "AIPage", "Temperament", "Construction", "Economy", "Society"):
        low = max(x.row for x in GB.widgets(GB.page(win, name)) if x.row is not None)
        assert low <= rows - 1, (name, low, rows)
    assert int(win.resize_min.w) >= int(win.frame.w) and int(win.resize_min.h) >= int(win.frame.h)
    assert int(win.frame.h) <= 46                         # the game's smallest screen is 46 rows high


@test("no label and no choice of the Rules, Army and AI tabs is cut, and nothing lies over another")
def _():
    win = GB.window()
    w, _h = inside(win)
    for name in ("RulesPage", "MilitaryPage", "AIPage"):
        pg = GB.page(win, name)
        for x in GB.widgets(pg):
            if x.kind in ("ToggleHotkeyLabel", "CycleHotkeyLabel"):
                assert len(x.label) <= (x.label_width or 99), (name, x.label)
                longest = max([len(str(n)) for n, _v in x.options] or [3])
                assert (x.label_width or len(x.label)) + 1 + longest <= x.w, (name, x.label, longest)
            if x.l is not None:
                assert x.l + GB.width(x) <= w, (name, x.label or x.text)
        assert not GB.overlaps(pg), GB.overlaps(pg)


@test("a selected slider's two ends fit its line")
def _():
    win = GB.window()
    w, _h = inside(win)
    for g in GB.settings_module().TRAIT_GROUPS.values():
        for t in g.traits.values():
            win.selected = t.id
            assert 2 + len(win.selected_ends(win)) <= w, t.id


@test("each switch of the Rules and Army tabs is explained in three lines at most, and no explanation is left over")
def _():
    e = env()
    said = {k: str(v) for k, v in e.SWITCH_HELP.items()}
    seen = set()
    for name in ("RulesPage", "MilitaryPage"):
        for x in GB.widgets(GB.page(GB.window(), name)):
            if x.view_id:
                seen.add(x.view_id)
                assert x.view_id in said, (name, x.view_id)
    assert set(said) == seen, set(said) ^ seen
    import textwrap
    for k, v in said.items():
        assert len(textwrap.wrap(v, 114)) <= 3, (k, len(v))
        assert not re.search(r"\b(?:0\.\d+|config|_on)\b", v), k


@test("the foot is the open tab's: a slider's on the sliders' tabs, the switch under the mouse on Rules, and there no Reset key")
def _():
    win = GB.window()
    assert win.on_sliders(win) is True and win.foot(win, 1) is None
    lua = GB._S["LUA"]
    lua.execute("if not string.wrap then function string:wrap() return {self} end end")
    pages = win.subviews.pages
    idx = [i for i in range(1, len(pages.subviews) + 1) if pages.subviews[i].subviews.fort_goal is not None][0]
    pages.setSelected(pages, idx)
    assert win.on_sliders(win) is False
    pg = GB.page(win, "RulesPage")
    for i in range(1, len(pg.subviews) + 1):
        v = pg.subviews[i]
        v.getMousePos = lua.eval("function(self) return self.view_id == 'level_jail' and 1 or nil end")
    assert win.foot(win, 1) == "Jail (cells for the sheriff)" and "Cells" in win.foot(win, 2)
    hidden = [v.label for v in win.subviews.values() if v.key in ("CUSTOM_SHIFT_R", "CUSTOM_SHIFT_X") and v.visible() is False]
    assert len(hidden) == 2, hidden


@test("no choice in the window that does what another does: tribute 'small' reads as refuse, prisoners 'release' as keep")
def _():
    for page, key, old, shown in (("RulesPage", "tribute", "small", "refuse"), ("MilitaryPage", "prisoners", "release", "keep")):
        pg = GB.page(GB.window(), page)
        assert old not in [v for _n, v in GB.find(pg, key).options]
        assert GB.refresh(pg, {key: old})[key] == shown


@test("the stair through a cavern layer, a setting without a switch till now, is on the Rules tab")
def _():
    w = GB.control("RulesPage", "deep_descent", kind="ToggleHotkeyLabel", values=[True, False], default=False)
    assert [n for n, _v in w.options] == ["On", "Deep mines"]


@test("the culture's words reach the page whole: directions, percent, names with accents; long lines end after a word")
def _():
    p = window_words.culture({"plan": ["the Stores of Iron: elevations 38 to 39, north/east/south, 5 levels", "; ".join(["crafts on 38, 37"] * 13)],
                              "effects": {"mining": "veins mined while bars < 65"}, "leanings": {}, "design": ["scale 96%"], "guide": "a " * 300,
                              "choices": [], "quirks": [], "eras": [{"year": 1, "title": "The Age of Ñesik"}]})
    assert p["plan"][0].endswith("north-east-south, 5 levels")
    assert len(p["plan"]) == 3 and all(len(x) <= 160 for x in p["plan"]) and "..." not in "".join(p["plan"])
    assert p["effects"]["mining"] == "veins mined while bars under 65" and p["design"] == ["scale 96 percent"]
    assert p["eras"][0]["title"] == "The Age of Nesik" and p["guide"].endswith("a...") and len(p["guide"]) <= 400
    src = (ROOT / "lua/ai-bridge-actions-lore.lua").read_text(encoding="utf-8")
    keep = src[src.index("    local function says(v, max)"):]
    kept = keep[keep.index("[^%w") + 4:keep.index("]'")].replace("\\'", "'").replace("%", "")
    for x in p["plan"] + p["design"]:                     # nothing left for the bridge to strike out
        assert all(c.isalnum() and c.isascii() or c in kept for c in x), x
    lv = window_words.learned({"verdicts": ["Kûbuk " * 60], "prefs": [], "tuned": []})["verdicts"][0]
    assert lv.startswith("Kubuk Kubuk") and lv.endswith("Kubuk...") and len(lv) <= 200


@test("the choices told are the ones built: the design language's halls stand there, not the ones it overruled")
def _():
    from culture import explain, profile_from
    rows = explain({"grandeur": -40}, None)
    prof = {**profile_from({"grandeur": -40}, None), "hall": "cruciform", "statues": 1}
    got = {c["area"]: c for c in window_words.built(rows, prof)}
    assert got["halls"]["choice"] == "Cross-shaped halls" and got["statues"]["choice"] == "1 statue per hall"
    assert got["halls"]["why"] == "the fort's design language" and all(c["later"] is None for c in got.values())
    same = {c["area"]: c["choice"] for c in rows}
    assert got["defence"]["choice"] == same["defence"]


@test("the overseer's words: a Needs you comes whole, a long one ends after a word and never inside a letter")
def _():
    lua = GB._S["LUA"]
    src = (ROOT / "lua/ai-status.lua").read_text(encoding="utf-8")
    clean = lua.execute(src[src.index("local function clean(v, max)"):src.index("local function clean_list")] + "\nreturn clean")
    assert clean("a well, " * 30, 400) == "a well, " * 30
    got = clean("Kûbuk needs glass, " * 12, 100)
    assert len(got.encode()) <= 100 and got.endswith("...") and got[:-3].split()[-1] in ("Kûbuk", "needs", "glass"), got
    for n in range(20, 60):
        clean("ûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûûû", n).encode()     # (a cut letter would not decode)
    assert "clean_list(t.todo, 10, 400)" in src


if __name__ == "__main__":
    sys.exit(finish())
