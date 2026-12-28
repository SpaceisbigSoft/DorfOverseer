# Before the first night with the live ruler: the list

Tick from top to bottom. One "no" means: not tonight. Only one fort gets the live ruler, the others run without it. Fort F stands here for the one you choose.

The longer page with the blocks to paste is `C:\Users\skulr\Documents\DF-AI\docs\overnight.md`; `overnight.md` below means that file.

## Days before

- [ ] Claude has read the last bench games and says nothing in them speaks against a night. The scenes `ruler_scripted` and `ruler_hang` passed.
- [ ] A rehearsal went well: `C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools\launch\Rehearse the night.bat`. It ends with "All of it went well".
- [ ] The new version is in all six fort folders, and the new start files are in Documents ("2. The launchers (the old ones are kept)" in `overnight.md`).
- [ ] That version has played one real fort without the ruler, at least one evening.

## The evening: the PC

- [ ] Windows Update is paused (Settings, Windows Update, Pause), and no restart is waiting there.
- [ ] The PC does not go to sleep by itself.
- [ ] 20 GB or more are free on C: and on D:.
- [ ] Memory: the starters look themselves (0.115). A fort whose game was measured for an hour gets that figure and a tenth more; until then 5 GB each, and 2 stay free. What does not fit is not started, and they say which and why. By the guess of 5, four forts need 22 GB free and six 32; about 27 were free when last measured. After one evening `python brain\fort_memory.py` in a fort's folder says its real figure. Which forts run, **the most important first** (the last goes without when memory is short), stands in `C:\Users\skulr\Documents\DF-AI\logs\forts-on.txt` (now `A B C F`).
- [ ] Every Dwarf Fortress, keeper, bench and test run is closed. So are SpaceBench and UltraCorps.
- [ ] Decided: watchdog or not. It starts a keeper again when the keeper itself dies. It has never done so on a real night. To install it: `C:\Users\skulr\Documents\Install watchdog.bat`. Without it the other forts play on, and that one fort waits for you.

## The evening: the ruler

- [ ] On claude.ai, Settings: "extra usage" is **off**. Only you can see this.
- [ ] `C:\Users\skulr\Documents\DF-AI-F\config.json` holds these four lines, each once. You write them yourself; Claude does not. In the other five folders there is no `ruler_mode` line, or it says "off".
```
"ruler_mode": "live",
"strategist_backend": "subscription",
"pc_token_cap": 150000,
"ruler_works_rows": 0
```
- [ ] The block "1. Check (changes nothing)" in `overnight.md` says OK for every fort. For the ruler's fort alone, `ruler_mode is live` in red is right.
- [ ] This check ends with **GO**. It costs no tokens. `--hours` is how long the night is:
```powershell
python "C:\Users\skulr\Documents\DF-AI-F\brain\ruler_night.py" before --hours 9
```
- [ ] Once, before the first such night (this **spends a little**): both models answer one line.
```powershell
python "C:\Users\skulr\Documents\DF-AI-F\brain\check_ai.py" --ruler --spend-tokens
```
- [ ] You need little of Claude yourself tonight. The ruler uses the same subscription: at its limit he rests five hours or more.

## Start

1. The ruler's fort alone: `C:\Users\skulr\Documents\Start keeper F.bat`. Wait ten minutes.
2. Look with the block "4. After about 15 minutes (changes nothing)" in `overnight.md`.
3. All well? Then the others: `C:\Users\skulr\Documents\Start keepers.bat`. Leave its window open.
4. The page with all forts, in a PowerShell window of its own:
```powershell
python "C:\Users\skulr\Documents\DF-AI\brain\watch_page.py" --serve --open
```

## All is well when you see

- [ ] In the keepers' window: `on` beside every fort that should run, `rests` beside the others.
- [ ] For each fort a heartbeat under a minute old, `Connected: bridge ...`, and every few seconds a line like `18 proposal(s), 11 allowed`.
- [ ] No `Traceback`, no `nothing is acted on`, no `left at the title`.
- [ ] No line of tonight in any fort's `logs\alerts.txt`, for fort F `C:\Users\skulr\Documents\DF-AI-F\logs\alerts.txt`. No such file is well too.
- [ ] On the page, the ruler's fort has a card "The ruler". After some minutes: "The fort has a ruler", then what he builds. "No word from the AI" means he is silent; the reason stands beside it, and the fort plays on.

It is also right when a game says "Paused" for up to half a minute, or closes and opens again about every three hours ("Fresh start"), one game at a time.

## To stop in the middle

- **Only the ruler:** write `"ruler_mode": "off"` in his fort's `config.json` and save. No new call goes out. What he has begun goes on until that keeper is stopped and started.
- **Everything:** in the keepers' window press **S**, then **Y**, then Enter. Wait for "Every keeper has stopped." The games stay open **and are not saved: save and close each one yourself.** Then **Q**.
- **K** only for a keeper that S cannot stop: its gates are not opened first.

## The morning

1. Look first, with the block "5. Look in the morning, before stopping (changes nothing)" in `overnight.md`.
2. The ruler's night on one page:
```powershell
python "C:\Users\skulr\Documents\DF-AI-F\brain\ruler_night.py" after
```
3. Stop as above. Write `"ruler_mode": "off"` back, or the next night has a ruler again.

## If something goes wrong in the night

"Seen" means in a real game on your PC. "Tests" means only with made-up games and answers.

| What | What happens by itself | Shown by | What it does not do |
| --- | --- | --- | --- |
| Start | Keepers 3 seconds apart; each opens its game and loads the newest whole save | Seen, four forts | Six at once with this version: not seen |
| A game crashes | Looked at every 15 s; after a minute the game is started again and its newest whole save loaded. A save that fails twice gives way to an older one. After three starts without a load, or eight loads, it stops and writes to `alerts.txt` | Tests. The same way of opening and loading: seen at 12 planned restarts | Play since the last save is lost. A game that hangs without closing is ended after 30 minutes |
| The brain (overseer) crashes | Started again after 2 seconds, then after 30 s to 10 minutes if it keeps failing. If it gives no sign for 10 minutes, it is ended and started | Seen: killed on purpose on the bench | - |
| The keeper itself dies | With the watchdog: started again within about 5 minutes. Without it: nobody; after ten minutes without the AI the game pauses itself | Seen on the bench, which played the watchdog. The watchdog's own start: tests | Needs the watchdog, or you |
| Disk full | A line in `alerts.txt` under 10 GB, a loud one under 3 GB. No planned restart then, no backup copies under 5 GB. A torn save is never loaded. The ruler asks nothing while his token book cannot be written | Tests, and a small disk filled on purpose (on Linux) | Nothing is deleted to make room, and the game goes on writing its own autosaves |
| A save that hangs | At a planned restart: 15 minutes are waited, then the game plays on and the restart is tried an hour later. A game that then stays silent for 30 minutes is ended, not while a save is still being written | Tests | - |
| Windows restarts for an update | Nothing more is started while Windows goes down. With the watchdog the forts that ran go on within 5 minutes of your signing in, if that is within two hours. Without it **the night is over:** use `Start keepers.bat`. Torn saves are passed over | Tests; a shutdown on 16 Nov showed what was needed | Nobody signs in for you. Play since the last save is lost |
| Token cap reached | No call after it. 135,000 of the 150,000 are the ruler's, in any 20 hours, over midnight too. The fort plays on | Tests with the real token book | Never seen with real answers |
| The model does not answer | Given up after 3 minutes, asked again after 20 minutes, then later and later. The fort never waits for him. Each such call counts against the cap, as nobody can say what it cost | Tests | Never seen with a real model |
| No internet | It is looked before each call: nothing is sent, nothing counted, looked again every ten minutes. The forts play on | Tests | A line that breaks in the middle of a call is counted as used |
| Two forts ask at once | One call at a time for the whole PC: the second waits a minute. Tonight only one fort asks | Tests, six programs at once | - |
| You stop it in the middle | S is heard within seconds, also during a restart; the gates are opened if no enemy is near. A call on its way is ended and counted as used | Seen: 18 stops in the logs, on the bench and in the forts. With a call on its way: tests | The games are not saved for you |

After a blue screen: start Windows, do the check of block 1 again, then `Start keepers.bat`.
