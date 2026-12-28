"""(0.118) The step of a real fort from 0.109.3: its memory is never another world's, never written over because it could
not be read once.

    python tests/test_118f_up_memory.py
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import memstore as ms  # noqa: E402
from bridge import Bridge  # noqa: E402
from planner import Memory  # noqa: E402
from tokens import TokenBank  # noqa: E402

test = make_test()
KEY = "Usnuspbuzong#1430"


def fresh():
    ms.FORTS_DIR = Path(tempfile.mkdtemp(prefix="up-"))
    ms.LEGACY_FILE = ms.FORTS_DIR / "none.json"
    ms.ALIASES.clear()


def texts(tick, key=KEY):
    m = Memory()
    m.last_fired["x"] = tick
    m.learning = {"mark": tick}
    return ms.texts_of(m, TokenBank(), key)


def logs(folder, key, tick):
    d = ms.FORTS_DIR / folder
    d.mkdir(parents=True)
    (d / "memory.json").write_text(json.dumps({"fort": key, "kinds": texts(tick, key)}))
    return d


class Save:
    """The save's side: what load_memory answers, and what is written into it."""
    version = {"bridge_version": "0.118.0"}

    def __init__(self, data):
        self.data, self.wrote = data, {}

    def load_memory(self):
        return self.data

    def save_memory(self, p):
        self.wrote.update(p["kinds"])
        return True


def kinds(tick, **other):
    return {**{k: {"fort": KEY, "text": t} for k, t in texts(tick).items()}, **other}


@test("an autosave with no index takes no other world's folder, and keeps its own from then on")
def _():
    fresh()
    d = logs("region4-1430", "Otherworld#1430", 7)
    f = ms.note_world(KEY, "Usnuspbuzong", save_dir="autosave 2")
    assert f == "Usnuspbuzong-1430", f
    m, _b = ms.load(KEY, Save(None))
    assert m._texts["source"] == "new" and not m.last_fired, m._texts["source"]
    m.last_fired["mine"] = 1
    ms.save(KEY, m, TokenBank(), Save(None))
    assert json.loads((d / "memory.json").read_text())["fort"] == "Otherworld#1430"
    ms.ALIASES.clear()                                  # (the next start)
    assert ms.note_world(KEY, "Usnuspbuzong", save_dir="autosave 3") == f
    assert "mine" in ms.load(KEY, Save(None))[0].last_fired


@test("a new world's fort under an old one's save folder name begins its own logs")
def _():
    fresh()
    logs("region4-1430", "Otherworld#1430", 7)
    assert ms.note_world(KEY, "Usnuspbuzong", save_dir="region4") == "Usnuspbuzong-1430"
    assert ms.load(KEY, Save(None))[0]._texts["source"] == "new"


@test("the six real forts keep their folder: with an index, without one, under an old key, from any autosave")
def _():
    for logged, index in ((KEY, True), (KEY, False), ("region4#1430", True), ("region4#1430", False), ("autosave 1#1430", False)):
        fresh()
        logs("region4-1430", logged, 7)
        if index:
            (ms.FORTS_DIR / "index.json").write_text(json.dumps({KEY: "region4-1430"}))
        for save in ("autosave 2", "region4", "autosave 3"):
            ms.ALIASES.clear()
            assert ms.note_world(KEY, "Usnuspbuzong", save_dir=save) == "region4-1430", (logged, index, save)
            assert ms.load(KEY, Save(None))[0].last_fired == {"x": 7}, (logged, index, save)


@test("a part of the memory that did not come across is not written over")
def _():
    for broken in ({"unread": True}, {"fort": KEY}, "?"):
        fresh()
        s = Save({"kinds": kinds(5, knowledge=broken)})
        m, b = ms.load(KEY, s)
        assert m.last_fired == {"x": 5} and not m.learning, broken
        m.learning, m.last_fired["y"] = {"new": 1}, 6
        ms.save(KEY, m, b, s)
        assert "knowledge" not in s.wrote and "working" in s.wrote, (broken, list(s.wrote))


@test("an answer that makes no sense is no empty save; a plain empty one is")
def _():
    for data in ({"kinds": "?"}, {"kinds": {k: {"unread": True} for k in ms.KINDS}}):
        fresh()
        s = Save(data)
        m, b = ms.load(KEY, s)
        assert m._texts["save_unread"] and m._texts["save_unread_why"], data
        ms.save(KEY, m, b, s)
        assert not s.wrote, data
    for data in (None, {}, {"kinds": []}, {"kinds": {}}):
        fresh()
        s = Save(data)
        m, b = ms.load(KEY, s)
        assert not m._texts["save_unread"], data
        ms.save(KEY, m, b, s)
        assert set(s.wrote) == set(ms.KINDS), data


@test("the bridge: a part whose file is torn is said, after a second asking")
def _():
    d = Path(tempfile.mkdtemp(prefix="up-"))
    (d / "w.json").write_text('{"fort": "a#1", "te')
    (d / "all.json").write_text(json.dumps({"kinds": {"working": {"raw": str(d / "w.json")}, "atlas": {"fort": "a#1", "file": str(d / "no.txt")},
                                                      "timeline": {"fort": "a#1", "text": "{}"}}}))
    asked = []

    def bridge(*replies):
        b = Bridge.__new__(Bridge)
        b._call = lambda *a, **k: asked.append(a) or replies[min(len(asked), len(replies)) - 1]
        return b
    got = bridge({"ok": True, "present": True, "file": str(d / "all.json")}).load_memory()["kinds"]
    assert got["working"] == {"unread": True} == got["atlas"] and got["timeline"]["text"] == "{}" and len(asked) == 2, (got, asked)
    asked.clear()
    assert bridge({"ok": True, "present": False}).load_memory() is None and len(asked) == 1


@test("Lua: a part the save holds and that can't be decoded is named, an empty save stays empty")
def _():
    import subprocess
    lua = shutil.which("texlua") or shutil.which("lua")
    if not lua:
        return print("      (no Lua here)")
    src = (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    body = src[src.index("local function cmd_memory(args)"):]
    body = body[:body.index("\nend\n") + 5]
    f = Path(tempfile.mkdtemp(prefix="up-")) / "memory.lua"       # (texlua knows no -e: it printed the script, "fine" and all, as a file not found)
    f.write_text("""
        in_fort = function() return true end; MEMORY_KINDS = {'working', 'atlas'}; MEMORY_KIND_PREFIX = 'k/'; MEMORY_KEY = 'old'
        OUT_DIR, MEMORY_FROM_SAVE = '/nowhere', 'f'
        local S, said = {}, nil
        dfhack = {filesystem = {mkdir_recursive = function() end}, persistent = {getSiteDataString = function(k) return S[k] end,
            getSiteData = function(k) if S[k] == '{"fort":"a#1","text":"t"}' then return {fort = 'a#1', text = 't'} end if S[k] then error('bad') end end}}
        json = {encode_file = function(o) said = o end}
        """ + body + """
        assert(cmd_memory({'raw'}).present == false)
        S['k/working'] = '{"fort":"a#1","text":"t"}'
        assert(cmd_memory({'raw'}).present and said.kinds.working.text == 't' and said.kinds.atlas == nil)
        S['k/atlas'] = '{"fort":"a#1","te'
        assert(cmd_memory({'raw'}).present and said.kinds.atlas.unread == true)
        print('fine')""", encoding="utf-8")
    out = subprocess.run([lua, str(f)], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "fine", out.stdout + out.stderr


finish()
