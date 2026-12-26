"""(0.110, 7.1 and 2.10) Six forts founded, one peaceful one first (tools/six_forts.py), end to end on made-up folders:
the configs written, the launcher's reading of the presets, the overseer's first cycle, the check, the comparison.

    python tests/test_110_story_sixforts.py
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import dfhack  # noqa: E402
import fort_differences as FD  # noqa: E402
import overseer  # noqa: E402,F401
import overseer_world  # noqa: E402
import ruler_charter  # noqa: E402
import scorecard  # noqa: E402
import six_forts as F  # noqa: E402
import tokens  # noqa: E402
from planner_core import Memory  # noqa: E402

KEY = "Usnuspbuzong#1430"
LUA = whole_src("ai-overseer-settings.lua")


def pc(tmp) -> Path:
    docs = Path(tmp)
    for i, d in enumerate(F.FORTS.values()):
        (docs / d / "brain").mkdir(parents=True)
        (docs / d / "brain/fort_seed.py").write_text("")
        (docs / d / "config.json").write_text(json.dumps({"dfhack_port": 5000 + i, "df_save_dir": f"D:\\{d}", "df_launch": f"D:\\{d}\\df.exe",
                                                          "fort_seed": 0, "ruler_mode": "off"}), encoding="utf-8")
    return docs


def cfg(docs, letter):
    return json.loads((docs / F.FORTS[letter] / "config.json").read_text(encoding="utf-8"))


def run(docs, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = F.main(["--docs", str(docs), *args])
    return code, out.getvalue()


def preset(name) -> dict:
    body = re.search(rf"\['{name}'\] = \{{(.*?)\}}", LUA[LUA.index("BUILTIN_PRESETS = {"):], re.S)[1]
    return {k: int(v) for k, v in re.findall(r"(\w+) = (-?\d+)", re.sub(r"--.*", "", body))}


def launcher(docs, letter) -> str:
    """The preset the keeper is started with, by the launcher's own pattern."""
    common = (ROOT / "tools/launch/keepers-common.ps1").read_text(encoding="utf-8")
    rx = re.search(r"\$line -match '([^']+)' -and", common)[1]
    f = docs / "DF-AI/logs" / F.PRESETS
    for line in f.read_text(encoding="utf-8").splitlines() if f.is_file() else []:
        m = re.match(rx, line)
        if m and m[1].upper() == letter:
            return m[2]
    return "War-hold"


def play(docs, letter, year=250) -> dict:
    """The keeper starts, the preset goes on, the overseer's culture and ruler see the fort, a season's report is kept."""
    folder, c, name = docs / F.FORTS[letter], cfg(docs, letter), launcher(docs, letter)
    s = {"fort": {"save_dir": "region4", "site_id": 1430, "world": "Usnuspbuzong"}, "settings": {"traits": preset(name), "preset": name, "taverns": "open" if name == "Monastery" else "private"},
         "date": {"year": year, "tick": 201600, "season": "autumn", "month": "Limestone", "day": 1}, "dwarves": {"total": 20, "adults": 18}}
    m = Memory()
    m.fort_run = "202612251900-44ae"
    with patch.object(tokens, "FORT_LABEL", F.FORTS[letter]), patch.object(dfhack, "configured_port", lambda: c["dfhack_port"]), \
            patch.object(dfhack, "read_config", lambda *_a: c), patch.object(overseer_world, "say", lambda *_a: None), \
            patch.object(overseer_world, "journal", lambda *_a: None):
        overseer_world.culture_update(copy.deepcopy(s), m, [], KEY)
        ch = ruler_charter.EXAMPLES[c["ruler_charter"]] if c.get("ruler_mode") == "scripted" else None
    logs = folder / "logs"
    d = logs / "forts/region4-1430"
    (d / "states").mkdir(parents=True, exist_ok=True)
    (logs / "keeper-preset.json").write_text(json.dumps({KEY: {"name": name, "at": "2026-12-25T19:00:00"}}), encoding="utf-8")
    (d / "states" / f"{year}-autumn.json").write_text(json.dumps(s), encoding="utf-8")
    (d / "journal.jsonl").write_text("", encoding="utf-8")
    if ch:
        (d / "ruler-log.jsonl").write_text(json.dumps({"event": "founded", "charter": ch}) + "\n", encoding="utf-8")
    (d / "memory.json").write_text(json.dumps({"kinds": {"culture": json.dumps({"data": {"culture": m.culture}})}}), encoding="utf-8")
    return m.culture


@test("the peaceful fort alone: D becomes the Monastery, every other file and line stays; founded, played, checked")
def _():
    with tempfile.TemporaryDirectory() as t:
        docs = pc(t)
        before = {x: cfg(docs, x) for x in F.FORTS}
        f = docs / "DF-AI/logs" / F.PRESETS
        f.parent.mkdir(parents=True)
        f.write_text("# by hand\nC = Merchant city\nD = War-hold\n", encoding="utf-8")
        code, text = run(docs, "--only", "D", "--as", "B")
        assert code == 0 and "Monastery, The Abbot" in text and {x: cfg(docs, x) for x in F.FORTS} == before, text
        code, text = run(docs, "--only", "d", "--as", "B", "--check")
        assert code == 1 and "WRONG config.json not as wanted" in text, text
        assert run(docs, "--only", "D", "--as", "B", "--apply")[0] == 0
        assert {x for x in F.FORTS if cfg(docs, x) != before[x]} == {"D"} and "fort_seed" not in cfg(docs, "D")
        assert cfg(docs, "D")["ruler_charter"] == "The Abbot" and [launcher(docs, x) for x in "ACD"] == ["War-hold", "Merchant city", "Monastery"]
        code, text = run(docs, "--only", "D", "--as", "B", "--check")
        assert code == 0 and "none yet" in text and "WRONG" not in text, text
        culture = play(docs, "D")
        assert "DF-AI-D.5003~" in culture["seed"], culture["seed"]
        code, text = run(docs, "--only", "D", "--as", "B", "--check")
        assert code == 0 and text.count("ok   ") == 6 and "The Abbot" in text, text
        assert run(docs, "--only", "D", "--as", "B", "--apply")[1].count("was right already") == 1
        log = docs / "DF-AI-D/logs/forts/region4-1430/ruler-log.jsonl"
        kept = log.read_text(encoding="utf-8")
        log.write_text(json.dumps({"event": "founded", "charter": ruler_charter.EXAMPLES["The Hidden"]}) + "\n", encoding="utf-8")
        assert "WRONG its ruler's charter" in run(docs, "--only", "D", "--as", "B", "--check")[1]
        log.write_text(kept, encoding="utf-8")
        code, text = run(docs, "--only", "D", "--check")
        assert code == 1 and "Hermit hold" in text, "asked for the Hermit hold, it is none"


@test("(25 Dec) its doors: the preset brings them open, the check reads them from the newest report; no other preset does")
def _():
    rules = LUA[LUA.index("BUILTIN_PRESET_RULES = {"):]
    rules = rules[:rules.index("\n}\n")]
    assert rules.count("taverns = ") == 1 and "taverns = 'open'" in rules[rules.index("['Monastery']"):rules.index("['Merchant city']")]
    with tempfile.TemporaryDirectory() as t:
        docs = pc(t)
        assert run(docs, "--only", "D", "--as", "B", "--apply")[0] == 0
        play(docs, "D")
        p = docs / "DF-AI-D/logs/forts/region4-1430/states/250-autumn.json"
        for line, word in (("open", "ok"), ("private", "WRONG"), (None, "...")):
            s = json.loads(p.read_text(encoding="utf-8"))
            s["settings"].pop("taverns", None)
            if line:
                s["settings"]["taverns"] = line
            p.write_text(json.dumps(s), encoding="utf-8")
            code, text = run(docs, "--only", "D", "--as", "B", "--check")
            row = next(x for x in text.splitlines() if "its doors" in x)
            assert row.strip().startswith(word) and code == (1 if word == "WRONG" else 0), text


@test("it is a peaceful, welcoming fort by the game's own preset: guests in, few soldiers, no attack")
def _():
    p = preset("Monastery")
    assert p["outsiders"] > 0 and p["welfare"] > 0 and p["militarism"] < 0, p
    rules = LUA[LUA.index("BUILTIN_PRESET_RULES = {"):]
    assert "attack_policy = 'never'" in rules[rules.index("['Monastery']"):].split("},")[0]
    assert "shut_to_visitors = true" not in rules[rules.index("['Monastery']"):].split("['Merchant city']")[0]


@test("all six: founded and played, six presets, seeds, charters; the comparison finds nothing alike")
def _():
    with tempfile.TemporaryDirectory() as t:
        docs = pc(t)
        assert run(docs, "--apply")[0] == 0
        seeds = {play(docs, x)["seed"] for x in F.FORTS}
        assert len(seeds) == 6
        code, text = run(docs, "--check")
        assert code == 0 and "..." not in text and "WRONG" not in text, text
        rows, how = FD.report([scorecard.Fort(x, docs / F.FORTS[x]) for x in F.FORTS])
        assert len({r["preset"] for r in rows}) == len({r["seed"] for r in rows}) == 6
        assert not [x for x in FD.alike(rows) if "preset" in x or "seed" in x or "charter" in x], FD.alike(rows)


@test("a fort founded with the twins' seed or the wrong preset is found out; a folder that isn't asked about is no hindrance")
def _():
    with tempfile.TemporaryDirectory() as t:
        docs = pc(t)
        (docs / "DF-AI-E/config.json").write_text("{broken")
        assert run(docs, "--only", "D", "--as", "B", "--apply")[0] == 0 and run(docs, "--apply")[0] == 1
        c = cfg(docs, "D")
        (docs / "DF-AI-D/config.json").write_text(json.dumps({**c, "fort_seed": 0}), encoding="utf-8")
        play(docs, "D")
        (docs / "DF-AI-D/config.json").write_text(json.dumps(c), encoding="utf-8")
        code, text = run(docs, "--only", "D", "--as", "B", "--check")
        assert code == 1 and "WRONG its seed" in text, text
        (docs / "DF-AI-B/config.json").write_text(json.dumps({**cfg(docs, "B"), "dfhack_port": 5003}), encoding="utf-8")
        assert run(docs, "--only", "D", "--as", "B", "--apply")[0] == 1, "it would play B's game"
        for bad in (["--only", "G"], ["--as", "B"], ["--check", "--apply"], ["--only", "D", "--twins"]):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    F.main(["--docs", t, *bad])
            except SystemExit:
                continue
            raise AssertionError(bad)


if __name__ == "__main__":
    finish()
