# 0.118 goes into one real fort: your page

Only if tonight's games went well. **First fort: B.** The test games are copies of B's last save: 40 of them started under the new
version, none with a crash of the AI. No copy of A, C or F was ever tried. "Claude" does what is marked so; the rest is yours. Stop at the first step that doesn't end as written.

## Before
1. No test game runs (they copy from B's folder). Every keeper is stopped, every game saved and closed.
2. **The backup, the way back begins with it.** Paste into PowerShell:
```powershell
& {
$To = 'D:\Before-0.118-B'; $S = 'D:\DF-B\save'; $D = 'C:\Users\skulr\Documents'
if (Test-Path $To) { Write-Host "$To is there already: nothing done" -ForegroundColor Red; return }
New-Item -ItemType Directory "$To\save","$To\logs" | Out-Null
$all = @(Get-ChildItem $S | Where-Object { $_.Name -notlike 'AI Run*' }); $all | Copy-Item -Destination "$To\save" -Recurse
Copy-Item "$D\DF-AI-B\logs\forts" "$To\logs" -Recurse
Copy-Item "$D\DF-AI-B\logs\last-fort.json","$D\DF-AI\logs\forts-on.txt" "$To\logs"
Copy-Item "$D\DF-AI-B\config.json" $To
$a = @($all | Get-ChildItem -Recurse -File).Count; $b = @(Get-ChildItem "$To\save" -Recurse -File).Count
"Files in the saves: $a, copied: $b (want the same, and not 0)"
}
```
3. Claude installs 0.118.0. The program goes into all six folders; **only B is started**. No save is touched by this.
4. So that no other fort starts:
   `Set-Content 'C:\Users\skulr\Documents\DF-AI\logs\forts-on.txt' 'B'`
5. `docs\overnight.md`, block 1 (all say OK), then block 2 (the launchers).

## Start
6. Double-click `Start keeper B.bat` in Documents. The game opens and loads by itself.
7. Tell Claude, who reads the log. Watch for ten minutes.

**Right:** `Connected: bridge 0.118.0`, `Militarism 150 -> 124`, `begun one after another over 45 days`, then a line with `proposal(s)` every few seconds.

**Wrong, stop and tell Claude:** `Traceback`, `nothing is acted on`, `not loaded`, `holds no run id`, the game closes by itself, or people die with no enemy there.

## What B will do, and it is right
- **First day:** about 30 to 50 small orders: watchers switched on, barrels, flasks, a small field outside, old smoothing marks set aside (some 3,000), squad names.
- **Soldiers go home:** 66 become 51 in about two weeks: 2 on the first day, **one green squad of ten on day 2**. B has too few workers.
- **New habits, one after another over 45 game days** (a quarter of an hour): a digging crew of 4 on day 6, a storage level on day 8, larger homes on day 28.
- **Not in the first days:** no mass digging, no building taken down, nobody drafted or sent away, no cavern opened. Gates close only for an enemy, as before. A squad may leave for a raid, as before.
- Your sliders and rules stay; Militarism alone changes, once.

## Stop
`Start keepers.bat`, then **S**, then **Y**. Wait for "Every keeper has stopped", save and close the game.

## The way back
In the first days, the sure way; what B lived since is lost:
1. Stop, close the game. Claude puts 0.109.3 (`6b0f949a`) back into the folders.
2. Rename `D:\DF-B\save` to `save-0.118` and copy `D:\Before-0.118-B\save` there. The same with `Documents\DF-AI-B\logs\forts`; copy `last-fort.json` and `config.json` over B's.

To keep what B lived: `docs\overnight.md`, "Back to 0.109.3". No game has tried that yet. And 0.109.3 can crash the game when two caravans stand at the depot; 0.118 cured that. So a small fault is better mended than fled from.

## Then
After a day of play without a fault: back up and add **A** (the healthiest), then **C** (22 soldiers were on a raid), last **F** (fewest workers, least drink, a great danger was near). One at a time; `forts-on.txt` then says `B A`, and so on. D and E: nobody has read their files; they stay off.
