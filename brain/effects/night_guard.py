"""(0.110, 1.5) Never a lost night: it acts on processes and saves, not in the fort: read logs/alerts.txt, unattended.log and watchdog.log."""

PACKAGE = "1.5"
SWITCH = None        # never part of a comparison: a fort with it off could not be followed through its night (brain/night_guard.py CONFIG)
TITLE = "Never a lost night"
EFFECTS = []
MEASURES = []
DONE = ("a killed game is back in play within 10 minutes; a dead keeper within 10 (watchdog installed); no fort stands without an alert after three failed tries")
