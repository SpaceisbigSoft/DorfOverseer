"""(0.108.1) Before a night alone: what a blue screen leaves behind (23 Dec 2026, 03:42: five of six
memory.json were zeros from end to end), the switches that must be off, and the version marks.

    python tests/test_109_v1-preflight.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
TMP = Path(tempfile.mkdtemp(prefix="dfai-v1-"))
os.environ["DFAI_LOG_DIR"] = str(TMP / "logs")
os.environ.pop("APPDATA", None)
from harness import finish, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import backup  # noqa: E402
import dfhack  # noqa: E402
import memstore  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Memory  # noqa: E402


def _swaps(fn):
    """(name written, was it synced before its swap) for each write_atomic in fn()."""
    synced, out = [], []
    real_sync, real_replace = os.fsync, Path.replace

    def sync(fd):
        synced.append(os.fstat(fd).st_ino)
        return real_sync(fd)

    def replace(self, target):
        out.append((Path(target).name, self.stat().st_ino in synced))
        return real_replace(self, target)
    os.fsync, Path.replace = sync, replace
    try:
        fn()
    finally:
        os.fsync, Path.replace = real_sync, real_replace
    return dict(out)


@test("the files a restart needs are on the disk before they are swapped in; a page's file isn't waited for")
def _():
    m = memstore
    got = _swaps(lambda: (revive.write_last_fort("D:/DF-B", "autosave 2", "Usnuspbuzong#1430", "Usnuspbuzong"),
                          m.save("Usnuspbuzong#1430", Memory(), m.TokenBank()),
                          pin.take(0.0), dfhack.write_atomic(TMP / "page.html", "x")))
    assert got == {"last-fort.json": True, "memory.json": True, "keeper-pin.json": True, "page.html": False}, got
    pin.clear()


@test("last-fort.json left as zeros by a blue screen: the fort of the newest backup's mark is loaded, in this folder's own game")
def _():
    game = TMP / "DF-B"
    for name, t in (("region4", 100), ("autosave 2", 200), ("autosave 3", 300), ("AI Run study 1", 900)):
        d = game / "save" / name
        d.mkdir(parents=True)
        (d / "world.sav").write_bytes(b"\1" * 4096)
        os.utime(d / "world.sav", (t, t))
    import save_check
    import util
    old = backup.BACKUP_DIR, dfhack.CONFIG_PATH, save_check.damage
    backup.BACKUP_DIR, dfhack.CONFIG_PATH = TMP / "backups", TMP / "config.json"
    save_check.damage = lambda p: None
    (TMP / "backups" / "autosave 1").mkdir(parents=True)
    dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": str(game / "Dwarf Fortress.exe")}))
    try:
        assert util.own_df_folder()
        revive.LAST_FORT.write_bytes(b"\0" * 180)
        assert revive.load_candidates() == ([], None), "no mark: nothing to go by"
        (TMP / "backups" / "autosave 1" / "2026-12-23 0248.fort.json").write_text(json.dumps(
            {"world": "Usnuspbuzong", "site": "1430", "save_dir": "autosave 1", "save_mtime": 150.0}))
        (TMP / "backups" / "autosave 1" / "2026-11-02 0100.fort.json").write_text(json.dumps(
            {"world": "Another", "site": "7", "save_dir": "region1", "save_mtime": 50.0}))
        assert revive.load_candidates() == (["autosave 3", "autosave 2"], "Usnuspbuzong")
        revive.LAST_FORT.unlink()                       # never written: a new folder guesses nothing
        assert revive.load_candidates() == ([], None)
    finally:
        backup.BACKUP_DIR, dfhack.CONFIG_PATH, save_check.damage = old


@test("a night alone: the bait is on (passed 28 Dec 2026), the Drop is off, no speed cap in the example config, no tokens without --ai")
def _():
    import keeper
    assert PLANNER_CONFIG["bait_on"] is True and PLANNER_CONFIG["drop_on"] is False
    cfg = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    assert "game_speed_cap" not in cfg and "rule_writer_tokens" not in cfg
    assert "--ai" not in keeper.command(False, "War-hold")
    lua = whole_src("ai-overseer-settings.lua")
    assert "d.invite_siege = false" in lua and "d.invite_beast = false" in lua


@test("every Lua part's mark is the version Python expects (one missed in a release stops every plan)")
def _():
    from expected_bridge import EXPECTED_BRIDGE_VERSION as want
    bad = {}
    for p in sorted((ROOT / "lua").rglob("*.lua")):
        for v in re.findall(r"^\s*(?:PART_VERSION|BRIDGE_VERSION)\s*=\s*['\"]([^'\"]+)", p.read_text(encoding="utf-8"), re.M):
            if v != want:
                bad[p.name] = v
    assert not bad, bad
    assert all("PART_VERSION" in p.read_text(encoding="utf-8") for p in (ROOT / "lua").glob("ai-feat-*.lua"))


@test("the night's steps are this version's, and no doc runs a tool from a fort's folder (a delivery brings no tools/ there)")
def _():
    from expected_bridge import EXPECTED_BRIDGE_VERSION as want
    text = (ROOT / "docs" / "overnight.md").read_text(encoding="utf-8")
    assert text.startswith(f"# The night run on {want} "), text[:60]
    assert set(re.findall(r"\$Want = '([^']+)'", text)) == {want}
    assert set(re.findall(r"Connected: bridge ([0-9.]+[0-9])", text)) == {want}
    for p in sorted((ROOT / "docs").glob("*.md")):
        bad = re.findall(r"DF-AI(?:-[B-F])?\\tools\\.*", p.read_text(encoding="utf-8"))
        assert not bad, (p.name, bad)


@test("the way back: its version, commit and file list agree; every act it names is one of the bridge's; the bench's doc is this version's and no pass is claimed")
def _():
    import json
    import subprocess
    from expected_bridge import EXPECTED_BRIDGE_VERSION as want
    text = (ROOT / "docs" / "overnight.md").read_text(encoding="utf-8")
    assert f"docs/bench-{want}.md" in text and (ROOT / "docs" / f"bench-{want}.md").is_file()
    assert "has passed its bench" not in text
    old = re.search(r"^## Back to (\d[\d.]+)$", text, re.M).group(1)
    part = text[text.index(f"## Back to {old}"):]
    assert old != want and f"$Back = '{old}'; $Commit = '" in part and f"files-of-{want}" in part
    commit = re.search(r"\$Commit = '(\w+)'", part).group(1)
    assert f"head = `{commit}`" in part
    acts = [json.loads(re.sub(r"<\w+>", "1", a)) for a in re.findall(r'`(\{"type".*?\})`', part)]
    lua = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "lua").glob("ai-*.lua"))
    assert len(acts) >= 6 and not [a for a in acts if not re.search(rf"\b{a['type']} = ", lua)], acts

    def git(*a):
        r = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8")
        return r.stdout if r.returncode == 0 else None
    then = git("show", f"{commit}:brain/expected_bridge.py")      # (a fort's folder has no git: the rest is enough there)
    if then:
        assert f'"{old}"' in then, (commit, old)
        new = (git("diff", "--name-only", "--no-renames", "--diff-filter=A", commit, "--", "lua", "brain") or "").split()
        assert new and not [p for p in new if p.split("/", 1)[1] not in part], new


@test("a tool run from a checkout outside Documents finds the forts there; one beside them, or none anywhere, stays as it was")
def _():
    import scorecard
    from unittest import mock
    home = TMP / "home"
    clone, slot = home / "Documents" / "Logs" / "Work" / "DorfOverseer", home / "Documents" / "DFBench-0.109"
    with mock.patch.object(Path, "home", staticmethod(lambda: home)):
        assert scorecard.docs_folder(clone) == clone.parent
        (home / "Documents" / "DF-AI").mkdir(parents=True)
        assert scorecard.docs_folder(clone) == scorecard.docs_folder(slot) == home / "Documents"


if __name__ == "__main__":
    finish()
