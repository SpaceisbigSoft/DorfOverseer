"""(0.110) A made-up Dwarf Fortress for the night queue's tests: real processes, real files, a real port.

`Pc()` makes a temporary PC: a slot folder with a copy of this brain (its waits shortened, the overseer and the
bridge replaced by small ones), a game folder with saves, the programs the code calls (dfhack-run, powershell,
netstat, taskkill) and, under a name of their own, games that load, play, save and die. The keeper, the reviver, the pin, the planned
restart, the saves and the locks are the real ones."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

GAME = f"""#!{PY}
import json, os, socket, sys, time
from pathlib import Path
home = Path(__file__).resolve().parent
save, port = home / 'save', int((home / 'port').read_text())
if (home / 'broken').exists():
    sys.exit(1)
srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.bind(('127.0.0.1', port)); srv.listen(20)
loaded, t0, at, site_mark, found = None, 0, 0, None, 'none'
still, goes, until, halts = None, None, 0, 0          # (0.110 probes) a game that is paused: its date, since when it goes, up to where
def tick():
    if still is not None:
        if goes is None: return still
        t = int(still + (time.time() - goes) * 2000)
        return min(t, until) if not (home / 'timerless').exists() else t
    return int(at + (time.time() - t0) * 20000)
def probes(a):
    # what tools/probe_copies.py asks: the date and the pause, half a day, the probes' files
    global still, goes, until, halts
    if a[1] == '-f':
        name = Path(a[2]).stem
        (home / 'asked.txt').open('a').write(name + ' ' + str(Path(a[2]).is_file()) + ' ' + str(goes is None) + '\\n')
        if (home / ('mute ' + name)).exists(): return 'attempt to index a nil value'
        return json.dumps(dict(probe=name, errors=[], year=0, tick=tick(), paused=goes is None, ids=[1, 2, 3] if tick() % 403200 < 5600 else [2, 3, 4]))
    if still is None: still = tick()
    if goes is not None and tick() >= until and not (home / 'timerless').exists(): still, goes = until, None
    if "'pause'" in a[1]: still, goes = tick(), None
    if "'go'" in a[1]:
        n = int(a[2]); goes, until = time.time(), still + n if n else until
        if (home / 'autosaves').exists():
            for n in (1, 4): (save / ('autosave %d' % n)).mkdir(exist_ok=True); (save / ('autosave %d' % n) / 'world.sav').write_bytes(b'the copy wrote this')
        if (home / 'last-fort').exists(): Path((home / 'last-fort').read_text()).write_text('other')
        if halts < 2 and (home / 'news').exists(): halts += 1; still, goes = still + 10 * halts, None
        if (home / 'dies').exists(): os._exit(1)
    return json.dumps(dict(ok=True, year=0, tick=tick(), paused=goes is None, site=int((home / 'site').read_text()) if (home / 'site').exists() else 7, save=loaded))
def cmd(a):
    global loaded, t0, at, site_mark, found
    if a[0] == 'lua' and (a[1] == '-f' or 'probes =' in a[1]): return probes(a)
    if a[0] == 'lua' and 'WORLD-LOADED' in a[1]:
        return ('WORLD-LOADED SITE=7' if loaded else 'NO-WORLD SITE=') + ' DFPATH=' + str(home)
    if a[0] == 'lua' and 'getScriptPaths' in a[1]:
        if len(a) > 2: found = a[2]
        return json.dumps(dict(ok=True, found=found + '/ai-bridge.lua'))
    if a[0] == 'lua' and 'SAVING=' in a[1]: return 'SAVING=false'      # (0.118: every save here is written at once)
    if a[0] == 'lua': return ''
    if a[0] == 'ai-title' and a[1] in ('load', 'load-match'):
        want = a[2] if a[1] == 'load' else a[3].split('|')[0]
        raw = (save / want / 'world.sav').read_bytes()
        if raw.endswith(b'\\0' * 64) or b'BAD' in raw[:40]: os._exit(3)
        d = json.loads(raw.split(b'\\n')[0]); at, t0, loaded, site_mark = d['tick'], time.time(), want, d.get('mark')
        return json.dumps(dict(ok=True, folder=want))
    if a[0] == 'ai-title': return json.dumps(dict(ok=True, folder=loaded, steps=[]))
    if a[0] == 'quicksave':
        if (home / 'nosave').exists(): return 'saved'
        n = max([p.stat().st_mtime_ns, int(p.name[-1])] for p in save.glob('autosave ?')) if list(save.glob('autosave ?')) else [0, 0]
        d = save / ('autosave %d' % (n[1] % 3 + 1)); d.mkdir(exist_ok=True)
        (d / 'world.sav').write_bytes(json.dumps(dict(tick=tick(), mark=site_mark)).encode() + b'\\n' + b'x' * 9000)
        return 'saved'
    if a[0] == 'ai-feat-scenario':
        q = json.loads(a[1])
        if q['op'] == 'mark': site_mark = q['run']; return '{{"ok": true}}'
        return json.dumps(dict(ok=True, loaded=loaded is not None, save_dir=loaded, mark=site_mark, site_mark=site_mark,
                               df_path=str(home), version='V', refused=None))
    if a[0] == 'state':
        return json.dumps(dict(loaded=loaded, tick=tick(), home=str(home)))
    return ''
while True:
    c, _ = srv.accept()
    with c:
        try:
            c.settimeout(5)
            raw = c.makefile('r').readline()
            if raw.strip(): c.sendall(cmd(json.loads(raw)).encode())
        except (OSError, ValueError): pass
"""

RUN = f"""#!{PY}
import json, os, socket, sys
try:
    s = socket.create_connection(('127.0.0.1', int(os.environ['DFHACK_PORT'])), 5)
    s.sendall((json.dumps(sys.argv[1:]) + '\\n').encode())
    out = s.makefile('r').read()
except OSError:
    print('Could not connect'); sys.exit(2)
print(out)
"""

TOOL = f"""#!{PY}
import os, sys
from pathlib import Path
me, a = Path(sys.argv[0]).name, ' '.join(sys.argv[1:])
rows = []
for p in Path('/proc').glob('[0-9]*'):
    try: line = (p / 'cmdline').read_bytes().split(b'\\0')
    except OSError: continue
    try:
        if (p / 'stat').read_text().rpartition(')')[2].split()[0] == 'Z': continue
    except OSError: continue
    x = [w.decode() for w in line[:2] if w.endswith(b'df.exe')]
    if x and b'python' in line[0]: rows.append((p.name, x[0]))
if me == 'powershell':
    print('\\n'.join(f'{{n}}|{{x}}' for n, x in rows))
elif me == 'netstat':
    for n, x in rows:
        port = Path(x).with_name('port').read_text()
        print(f'  TCP    127.0.0.1:{{port}}    0.0.0.0:0    LISTENING    {{n}}')
elif me == 'taskkill':
    os.kill(int(sys.argv[-1]), 9)
"""

BRIDGE = """
import json
from dfhack import *
from dfhack import DFHack, PROJECT_ROOT
class BridgeError(DFHackError): pass
class Bridge:
    def __init__(self): self.df = DFHack.from_config()
    def handshake(self): return {'bridge_version': 'V', 'dfhack_version': 'x'}
    def status(self): return {'in_fort': True, 'halted': False}
    def state(self, include_units=True):
        d = self.df.run_json('state')
        return {'fort': {'save_dir': d['loaded'], 'world': 'W', 'site_id': 7}, 'dwarves': {'total': 9}}
    def act(self, a): return self.df.run_json('ai-feat-scenario', json.dumps({'op': 'mark', 'run': a['run_id']}))
"""

OVERSEER = """
import json, os, sys, time
from datetime import datetime
from pathlib import Path
import dfhack, revive
PLANNER_CONFIG = {}
def main():
    logs = dfhack.logs_dir(); fort = logs / 'forts' / 'run-x-7'; fort.mkdir(parents=True, exist_ok=True)
    (logs / 'overseers.txt').open('a').write(str(os.getpid()) + ' ' + json.dumps(dfhack.read_config().get('switches_off')) + '\\n')
    (logs / 'overseer-args.txt').write_text(json.dumps({'argv': sys.argv[1:], 'on': dfhack.read_config().get('switches_on')}))
    df = dfhack.DFHack.from_config()
    while True:
        (logs / 'heartbeat').write_text('x')
        try:
            d = df.run_json('state')
        except dfhack.DFHackError:
            d = {}
        if d.get('loaded'):
            with (fort / 'perf.jsonl').open('a') as f: f.write(json.dumps({'time': datetime.now().isoformat(), 'tick': d['tick']}) + '\\n')
            revive.write_last_fort(d['home'], d['loaded'], 'W@r#7', world='W')
            (logs / 'calm.json').write_text(json.dumps({'why': [], 'threat': False, 'cycle_at': time.time(), 'status_at': time.time(), 'in_fort': True}))
        time.sleep(0.2)
if __name__ == '__main__': main()
"""

SHORT = {"keeper.py": [(r"seconds: float = 5\)", "seconds: float = 0.2)"), (r"^BACKOFF = .*", "BACKOFF = [0.2]"), (r"step: float = 5\.0", "step: float = 0.2")],
         "revive.py": [(r"^PROBE_EVERY_S = 60", "PROBE_EVERY_S = 0.4"), (r"^DOWN_S = 60", "DOWN_S = 0.5"), (r"^START_PROBE_S = 15", "START_PROBE_S = 0.3"),
                       (r"^START_DOWN_S = 15", "START_DOWN_S = 0.3"), (r"^START_BUSY_S = 120", "START_BUSY_S = 1"), (r"^TITLE_S = 120", "TITLE_S = 0.5"),
                       (r"^TITLE_OWN_S = 15", "TITLE_OWN_S = 0.3"), (r"^LAUNCH_EVERY_S = 120", "LAUNCH_EVERY_S = 2"), (r"^LOADS_PER_HOUR = 3", "LOADS_PER_HOUR = 99")],
         "session_end.py": [(r'_cfg\("g9_all_closed_hold_s", 300\.0\)', "0.0")],
         "fresh_start.py": [(r"^SAVE_STABLE_S = 30", "SAVE_STABLE_S = 0.5"), (r"^        sleep\(5\)", "        sleep(0.2)")],
         "night_long.py": [(r"^POLL_S = 5\.0", "POLL_S = 0.2"), (r"^SAVE_AGAIN_S = 60", "SAVE_AGAIN_S = 1"), (r"^SAVE_S = 600", "SAVE_S = 6")],
         "night_drill.py": [(r"^GAP_S = 300", "GAP_S = 1"), (r"^BACK_S = 600", "BACK_S = 25")],
         "scenario_bench.py": [(r"^        time\.sleep\(3\)|(?<=    )time\.sleep\(3\)", "time.sleep(0.2)")],
         "health_check.py": [], "backup.py": []}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def save(folder: Path, tick: int, body: bytes = b"") -> Path:
    folder.mkdir(parents=True)
    (folder / "world.sav").write_bytes(json.dumps({"tick": tick}).encode() + b"\n" + body + b"x" * 9000)
    return folder


class Pc:
    def __init__(self, slot_name="DFBench-T", bench_slot=True):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-pc-"))
        self.game, self.fort, self.slot, self.bin = (self.dir / n for n in ("DF-T", "DF-AI-T", slot_name, "bin"))
        for d in (self.game / "save", self.game / "prefs", self.game / "dfhack-config", self.fort / "lua", self.fort / "logs", self.bin):
            d.mkdir(parents=True)
        shutil.copytree(ROOT / "brain", self.slot / "brain", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for d in ("lua", "logs"):
            (self.slot / d).mkdir()
        self.port = free_port()
        self.exe = self._tool(self.game / "df.exe", GAME)
        (self.game / "port").write_text(str(self.port))
        (self.game / "prefs" / "portable.txt").write_text("")
        run = self._tool(self.bin / "dfhack-run", RUN)
        for t in ("powershell", "netstat", "taskkill"):
            self._tool(self.bin / t, TOOL)
        for d in (self.fort, self.slot):
            (d / "lua" / "ai-bridge.lua").write_text("--")
        (self.game / "dfhack-config" / "script-paths.txt").write_text(f"+{(self.fort if bench_slot else self.slot) / 'lua'}\n")
        (self.slot / "config.json").write_text(json.dumps({"dfhack_run": str(run), "dfhack_port": self.port, "df_launch": str(self.exe),
                                                           "timeout_s": 5, "night_guard_on": True, "night_queue_on": True, **({"bench_slot": True} if bench_slot else {})}))
        b = self.slot / "brain"
        for name, subs in SHORT.items():
            text = (b / name).read_text(encoding="utf-8")
            for old, new in subs:
                text, n = re.subn(old, lambda _m, new=new: new, text, flags=re.M)
                assert n, f"{name}: {old} is not there any more"
            (b / name).write_text(text, encoding="utf-8")
        (b / "bridge.py").write_text(BRIDGE)
        (b / "overseer.py").write_text(OVERSEER)
        (b / "expected_bridge.py").write_text('EXPECTED_BRIDGE_VERSION = "V"\n')
        save(self.game / "save" / "region4", 1000)
        for i in (1, 2, 3):
            save(self.game / "save" / f"autosave {i}", 5000 + i, b"the fort's own ")
        self.env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "PYTHONDONTWRITEBYTECODE": "1",
                    "LOCALAPPDATA": str(self.dir / "local"), "DFAI_NIGHT_STATE": str(self.dir / "night" / "night.json")}
        self.env.pop("DFAI_LOG_DIR", None)

    @staticmethod
    def _tool(path: Path, text: str) -> Path:
        path.write_text(text)
        path.chmod(0o755)
        return path

    def saves(self) -> dict:
        return {p.relative_to(self.game / "save").as_posix(): p.read_bytes() for p in (self.game / "save").rglob("world.sav")
                if not p.parent.name.startswith("AI Run")}

    def job(self, name="job", **job) -> Path:
        d = self.dir / name
        d.mkdir()
        (d / "job.json").write_text(json.dumps({"kind": "long", "slot_dir": str(self.slot), "game_dir": str(self.game), "save": "region4", **job}))
        return d

    def start(self, jobdir: Path):
        with (jobdir / "log.txt").open("a") as out:
            return subprocess.Popen([PY, "-u", str(self.slot / "brain" / "night_long.py"), "run", str(jobdir)], env=self.env, stdout=out, stderr=out,
                                    stdin=subprocess.DEVNULL, start_new_session=True)

    def result(self, jobdir: Path) -> dict:
        f = jobdir / "result.json"
        assert f.is_file(), "no result:\n" + (jobdir / "log.txt").read_text()[-3000:]
        return json.loads(f.read_text())

    def run_dir(self, jobdir: Path) -> Path:
        return Path(json.loads((jobdir / "run.json").read_text())["logs"])

    def mine(self) -> list[tuple[int, str]]:
        """Every process of this made-up PC."""
        out = []
        for p in Path("/proc").glob("[0-9]*"):
            try:
                line = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
                dead = (p / "stat").read_text().rpartition(")")[2].split()[0] == "Z"
            except (OSError, IndexError):
                continue
            if str(self.dir) in line and not dead and int(p.name) != os.getpid():
                out.append((int(p.name), line))
        return out

    def wait(self, what, seconds=40):
        end = time.time() + seconds
        while time.time() < end:
            v = what()
            if v:
                return v
            time.sleep(0.1)
        return what()

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        for _ in range(3):
            for pid, _line in self.mine():
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            time.sleep(0.1)
        shutil.rmtree(self.dir, True)
