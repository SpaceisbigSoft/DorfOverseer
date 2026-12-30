"""(0.110, 1.1) tools/merge_up.py and tools/release_prep.py on a copy of this repository after a made-up merge: it renews the pins so
that their tests pass again, says what changed, fills the docs' lists, and names what a merge broke.

    python tests/test_110_machine_merge.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="dfai-mergeup-"))
COPY = TMP / "repo"


def run(*a, cwd=COPY):
    r = subprocess.run([str(x) for x in a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=900)
    return r.returncode, r.stdout + r.stderr


def text(p):
    return (COPY / p).read_text(encoding="utf-8")


def put(p, s):
    (COPY / p).parent.mkdir(parents=True, exist_ok=True)
    (COPY / p).write_bytes(s.encode("utf-8"))


def swap(p, a, b):
    s = text(p)
    assert a in s, (p, a)
    put(p, s.replace(a, b, 1))


def commit(words):
    run("git", "add", "-A")
    c, out = run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-qm", words)
    assert c == 0, out


def lua_names():
    m = re.search(r"^FEATURE_NAMES = \{([^}]*)\}", text("lua/ai-bridge-features.lua"), re.M)
    return re.findall(r"'([\w-]+)'", re.sub(r"--.*", "", m.group(1)))


HAVE_GIT = shutil.which("git") and subprocess.run(["git", "-C", str(ROOT), "rev-parse"], capture_output=True).returncode == 0
if not HAVE_GIT:                       # a fort's folder: no git, nothing merged there
    print("SKIPPED: no git here")
    finish()
    sys.exit(0)

c, out = run("git", "clone", "-q", "--shared", "--config", "core.autocrlf=false", "--config", "core.eol=lf", ROOT, COPY, cwd=TMP)
assert c == 0, out
run("git", "config", "user.name", "t")
run("git", "config", "user.email", "t@t")
for f in ("tools/merge_up.py", "tools/release_prep.py", "brain/expected_bridge.py", "tests/test_bridge_memory.py"):       # as they stand here, committed or not
    shutil.copy(ROOT / f, COPY / f)
commit("the tool as it stands")
c, out = run(sys.executable, "tools/merge_up.py", "--no-tests")
assert c == 0, out
commit("lists")
WANT = re.search(r'VERSION = "([^"]+)"', text("brain/expected_bridge.py")).group(1)


@test("nothing merged: nothing is due")
def _():
    c, out = run(sys.executable, "tools/merge_up.py", "--check")
    assert c == 0 and "0 files due; 0 broken" in out, out


@test("a good merge: settings, statements and names are shown and pinned, the lists filled, the marks set; the pin tests pass")
def _():
    swap("brain/planner_config_rounds.py", "PART = {", 'PART = {\n    "zz_new_on": True,')
    swap("brain/planner_military.py", "\ndef _military_rules(", "\nZZ_CONST = 7\n\n\ndef _military_rules(")
    swap("brain/planner_gates.py", "from __future__ import annotations\n", "from __future__ import annotations\nfrom util import as_dict as zz_dict\n")
    s = text("brain/planner_config_works.py")
    m = re.search(r'^    "(\w+)": 3,', s, re.M)
    put("brain/planner_config_works.py", s.replace(m.group(0), f'    "{m.group(1)}": 4,', 1))
    put("brain/planner_zz.py", '"""planner_zz: a made-up module for the merge\'s test, with a line of its own. More.\n"""\n')
    put("lua/ai-zz.lua", "--@module = true\n-- ai-zz (0.110): what the made-up part does in the game,\n"
        "-- and where. More.\nZ = 1\n")
    put("lua/ai-gates-works.lua", text("lua/ai-gates-works.lua").replace(f"'{WANT}'", "'0.1.2'"))      # a branch of an older base
    put("brain/effects/zz_one.py", 'PACKAGE = "1.1"\nSWITCH = "zz_new_on"\nTITLE = "t"\nDONE = "d"\n'
        'EFFECTS = [{"action": "a", "what": "w", "within_days": 1, "check": lambda b, n, a, r: None}]\n'
        'MEASURES = [{"name": "m", "read": lambda r: None, "good": "<= 5"}]\n')
    commit("merged")
    assert run(sys.executable, "tests/test_r7_d6.py")[0] != 0
    c, out = run(sys.executable, "tools/merge_up.py", "--no-tests", "--label", "0.110.0")
    assert c == 0, out
    for want in ("+ zz_new_on = True", f"LOOK ~ {m.group(1)}: 3 -> 4", "ZZ_CONST", "+zz_dict", "1 changed", "0 broken"):
        assert want in out, (want, out)
    assert f"'{WANT}'" in text("lua/ai-gates-works.lua") and "BRIDGE_MODULES = {\n    'ai-zz'," in text("lua/ai-bridge.lua")
    way = text("docs/overnight.md")
    assert "`planner_zz.py`" in way and "`ai-zz.lua`" in way and "`effects/zz_one.py`" in way
    cm = text("docs/code-map.md")
    assert "| (0.110.0) `brain/planner_zz.py` | a made-up module for the merge's test, with a line of its own |" in cm, cm[-900:]
    assert "`lua/ai-zz.lua` | ai-zz (0.110): what the made-up part does in the game, and where |" in cm, cm[-900:]
    for t in ("tests/test_r7_d4.py", "tests/test_r7_d5.py", "tests/test_r7_d6.py", "tests/test_109_v1-preflight.py", "tests/test_fix26_bridge.py"):
        c, out = run(sys.executable, t)
        assert c == 0, (t, out[-1500:])
    commit("renewed")
    c, out = run(sys.executable, "tools/merge_up.py", "--check")
    assert c == 0 and "0 files due; 0 broken" in out, out       # and the next one starts from here


@test("two branches that add to the same lists are joined, each name in its place; a real conflict is taken back and named")
def _():
    COUNT = int(re.search(r"len\(features\.NAMES\) == (\d+)", text("tests/test_features.py")).group(1))
    last = lua_names()[-1]
    lists = (("brain/features/__init__.py", '"smooth", "decor"', '"smooth", "%s", "decor"'), ("lua/ai-bridge-features.lua", f"'{last}'", f"'{last}', '%s'"),
             ("tests/test_106_hooks_lua.py", f"{last}\")", f"{last}, %s\")"), ("tests/test_features.py", f"== {COUNT}", ">= 4%d"))
    start = "zstart"                       # (0.118) a branch of its own: a copy of a detached HEAD has none to come back to
    assert run("git", "checkout", "-qb", start)[0] == 0
    for i, n in enumerate(("zone", "ztwo")):
        run("git", "checkout", "-qb", n, start)
        for p, a, b in lists:
            swap(p, a, b % (n if "%s" in b else 7 + i))
        put(f"brain/features/f_{n}.py", f'"""{n}: a made-up feature."""\nFEATURE = {{"name": "{n}"}}\n')
        put(f"lua/ai-feat-{n}.lua", f"--@module = true\n-- {n}: a made-up feature's game side\nPART_VERSION = '{WANT}'\nFEATURE = {{name = '{n}'}}\n")
        commit(n)
    run("git", "checkout", "-qb", "zbad", start)
    swap("lua/ai-bridge-features.lua", f"'{last}'", "'zbad' .. 'x'")
    commit("zbad")
    run("git", "checkout", "-q", start)
    c, out = run(sys.executable, "tools/merge_up.py", "--no-tests", "--merge", "zone", "zbad", "ztwo")
    assert c == 1 and "NOT MERGED zbad: conflict in lua/ai-bridge-features.lua" in out and "0 broken" in out, out
    assert '"smooth", "ztwo", "zone", "decor"' in text("brain/features/__init__.py")
    assert f"'{last}', 'ztwo', 'zone'" in text("lua/ai-bridge-features.lua") and f"== {COUNT + 2}" in text("tests/test_features.py")
    for t in ("tests/test_features.py", "tests/test_106_hooks_lua.py"):
        c, out = run(sys.executable, t)
        assert c == 0, (t, out[-1500:])
    commit("joined")


@test("(review) code is never joined, nor a file that holds no list; a dirty tree and --check with --merge are refused")
def _():
    sys.path.insert(0, str(ROOT / "tools"))
    import merge_up as M
    assert M.join_words('return choose("a")\n', 'return choose("a", "b")\n', 'return choose("a", "c")\n') is None
    assert M.join_words('X = {"a": f(1)}\n', 'X = {"a": f(1), "b": 2}\n', 'X = {"a": f(1), "c": 2}\n') is None
    assert M.join_words("  'a',\n", "  'a', 'b',\n", "  'a', 'c',\n") == "  'a', 'c', 'b',\n"
    assert not M.join_file("brain/planner_gates.py")
    c, out = run(sys.executable, "tools/merge_up.py", "--check", "--merge", "zone")
    assert c == 2, out
    util = COPY / "brain/util.py"
    keep = util.read_bytes()
    try:
        util.write_bytes(keep + b"\n# unfinished\n")
        head = run("git", "rev-parse", "HEAD")[1]
        c, out = run(sys.executable, "tools/merge_up.py", "--no-tests", "--merge", "zbad")
        assert c != 0 and "nothing was merged" in out and head == run("git", "rev-parse", "HEAD")[1], out
    finally:
        util.write_bytes(keep)
    hub = text("lua/ai-bridge.lua").replace("\n", "\r\n")
    assert M.module_list(hub, "x")[0].startswith(hub[:200]), "a hub with Windows line ends is read"


@test("a new version in one command: the number, every mark, the night's page, the bench page, the changelog; no result claimed; twice does no harm")
def _():
    c, out = run(sys.executable, "tools/release_prep.py", "0.999.0", "--date", "2 Jan 2027", "--no-tests")
    assert c == 0, out
    assert 'EXPECTED_BRIDGE_VERSION = "0.999.0"' in text("brain/expected_bridge.py")
    left = [p.name for p in (COPY / "lua").rglob("*.lua") if re.search(rf"VERSION.*'{re.escape(WANT)}'", p.read_text(encoding="utf-8"))]
    assert not left, left
    way = text("docs/overnight.md")
    assert way.startswith("# The night run on 0.999.0 ") and "2 Jan 2027)" in way.split("\n")[0]
    assert f"0.999.0 has never played a real fort, nor have 0.109.1 to {WANT}" in way or WANT != "0.109.5"
    assert way.count("**What 0.999.0 adds**") == 1 and f"**What {WANT} adds" in way and "`bench-0.999.0.md`" in way
    page = text("docs/bench-0.999.0.md")
    assert "| 1.1 t | `zz_new_on` | d |" in page and "No result is written here yet" in page, page
    row = [ln for ln in text("handoff.md").split("\n") if ln.startswith("| 0.999.0 | Jan 2 |")]
    assert len(row) == 1 and "not benched, not installed" in row[0], row
    for t in ("tests/test_109_v1-preflight.py", "tests/test_f4_read_guard.py", "tests/test_fix26_bridge.py", "tests/test_bridge_memory.py"):
        c, out = run(sys.executable, t)
        assert c == 0, (t, out[-1500:])
    before = run("git", "status", "--porcelain")[1], run("git", "diff")[1]
    c, out = run(sys.executable, "tools/release_prep.py", "0.999.0", "--no-tests")
    assert c == 0 and before == (run("git", "status", "--porcelain")[1], run("git", "diff")[1]), out
    commit("0.999.0")
    c, out = run(sys.executable, "tools/release_prep.py", "0.109.1", "--no-tests")
    assert c == 2 and "older" in out, out


@test("a bad merge: a file too big, a function twice, a helper's name taken, a key twice, a switch nobody has, a feature on no list")
def _():
    put("lua/ai-zz.lua", text("lua/ai-zz.lua") + "-- " + "x" * 60_000 + "\n")
    put("brain/planner_zz.py", '"""zz"""\n\n\ndef _int(v):\n    return 1\n\n\ndef two():\n    pass\n\n\ndef two():\n    pass\n\n\nD = {"a": 1, "a": 2}\n')
    swap("brain/effects/zz_one.py", "zz_new_on", "zz_nowhere_on")
    put("brain/features/f_zz.py", 'FEATURE = {"name": "zz"}\n')
    put("lua/ai-feat-zz.lua", "--@module = true\nPART_VERSION = '%s'\n" % WANT)
    put("lua/ai-gates-works.lua", text("lua/ai-gates-works.lua") + "\nfunction zz_same() end\n")
    put("lua/ai-gates-wings.lua", text("lua/ai-gates-wings.lua") + "\nfunction zz_same() end\n")
    c, out = run(sys.executable, "tools/merge_up.py", "--check")
    assert c == 1, out
    for want in ("lua/ai-zz.lua: 60", "planner_zz.py: its own _int", "two defined 2 times", "key 'a' 2 times", "'zz_nowhere_on' is named nowhere",
                 "f_zz.py: not on the loader's list", "ai-feat-zz.lua: not on FEATURE_NAMES", "lua function zz_same is in"):
        assert re.search("BROKEN .*" + re.escape(want), out), (want, out)


if __name__ == "__main__":
    try:
        finish()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
