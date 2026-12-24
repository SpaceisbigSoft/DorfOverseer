r"""(0.109) A test slot: this code benched in a resting fort's game, with nothing of that fort changed.

    python brain\scenario_bench.py make-slot --from "C:\Users\you\Documents\DF-AI-D"

run once in a fresh checkout. It writes this folder's config.json (and logs\) and nothing else: the five
keys that name the game, out of the fort's folder, and "bench_slot": true. It refuses a folder that has a
config.json already, and one named DF-AI...: the score card and the watch page take those for forts.

A run in such a slot (scenario_bench.Slot) then
  - reads the game's dfhack-config\script-paths.txt, never writes it: the DF-AI folder it names is the
    fort's, and that folder's keeper.lock is held to the end of the run, so its keeper and the run never
    drive one game;
  - at the title screen of the game it started, points that game's DFHack at this folder's lua, in its
    memory only (SWAP). There is nothing to put back: a crash, a power cut or the game's end takes it
    along, and the game's next start reads the untouched file;
  - checks, before the save is loaded and again after, that DFHack finds this folder's ai-bridge.lua. The
    version alone does not tell: a branch may still carry the installed one's number.
"""

from __future__ import annotations

import json
from pathlib import Path

KEYS = ("dfhack_run", "dfhack_port", "df_launch", "df_save_dir", "timeout_s")      # no other key is copied (a secret, a token cap)
FLAG = "bench_slot"

# In the game (DFHack's `lua` command, 53.17: library/LuaApi.cpp internal_addScriptPath): the other folders
# with an ai-bridge.lua out of the script paths, the folder given in first. Without a folder: only looks.
# One line, no double quotes: it goes through a Windows command line.
SWAP = " ".join(r"""
local want = ...
local I, fs = dfhack.internal, dfhack.filesystem
local function n(p) p = tostring(p):gsub('\\', '/'):gsub('/+$', '') return p:lower() end
local gone = {}
if want then
  for _, p in ipairs(I.getScriptPaths()) do
    if n(p) ~= n(want) and fs.isfile(p .. '/ai-bridge.lua') and I.removeScriptPath(p) then table.insert(gone, p) end
  end
  I.addScriptPath(want, true)
end
print(require('json').encode({ok = true, found = dfhack.findScript('ai-bridge') or '', removed = gone}, {pretty = false}))
""".split())


def fort_folder(game) -> Path | None:
    """The DF-AI folder whose lua the game's script-paths.txt names first (None: none). Only read."""
    game = Path(game)
    try:
        text = (game / "dfhack-config" / "script-paths.txt").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    rows = [(ln[0], game / ln[1:].strip()) for ln in map(str.strip, text.splitlines()) if ln[:1] in ("+", "-")]
    for sign in "+-":                          # DFHack's order: every + before every -
        for s, p in rows:
            if s == sign and (p / "ai-bridge.lua").is_file():
                return p.resolve().parent
    return None


def is_slot(cfg: dict) -> bool:
    return cfg.get(FLAG) is True


def point(df, lua) -> str | None:
    """The game's DFHack pointed at the folder `lua` in its memory; why not, or None."""
    return _found(df.run_json("lua", SWAP, str(lua)), lua)


def check(df, lua) -> str | None:
    return _found(df.run_json("lua", SWAP), lua)


def _found(r: dict, lua) -> str | None:
    from util import same_path
    if r.get("ok") is True and same_path(r.get("found"), Path(lua) / "ai-bridge.lua"):
        return None
    return f"the game's DFHack finds {r.get('found') or 'no ai-bridge.lua'}, not {Path(lua) / 'ai-bridge.lua'}"


def make(fort, root) -> str | None:
    """`root` (a fresh checkout) made a test slot on the game of the fort folder `fort`; why not, or None."""
    from util import load_json, same_path
    fort, root = Path(fort).resolve(), Path(root).resolve()
    if root.name.lower().startswith("df-ai"):
        return f"{root} is named like a fort's folder: give the test slot another name (DFBench-0.109)"
    if (root / "config.json").exists():
        return f"{root / 'config.json'} is there already: nothing is overwritten"
    cfg = load_json(fort / "config.json", {})
    exe = cfg.get("df_launch")
    if not (isinstance(cfg.get("dfhack_port"), int) and isinstance(exe, str) and exe.lower().endswith(".exe")):
        return f"{fort / 'config.json'} names no game (df_launch, an .exe) and no dfhack_port"
    if is_slot(cfg):
        return f"{fort} is a test slot itself"
    game = Path(exe).parent
    if not (game / "prefs" / "portable.txt").is_file():
        return f"{game} is no portable copy (prefs/portable.txt): its saves may be another game's too"
    named = fort_folder(game)
    if named is None or not same_path(named, fort):
        return f"{game}'s script-paths.txt names {named or 'no DF-AI folder'}, not {fort}"
    with (root / "config.json").open("x", encoding="utf-8") as f:
        json.dump({**{k: cfg[k] for k in KEYS if k in cfg}, "ruler_mode": "off", FLAG: True}, f, indent=2)
    (root / "logs").mkdir(exist_ok=True)
    return None
