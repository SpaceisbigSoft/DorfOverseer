"""What package 4.5 of 0.111 (notes over a restart) should be seen to do. Read by the lane `report`."""
PACKAGE = "4.5 notes kept"
SWITCH = "saga_notes_book_on"
TITLE = "Notes are not said again after a restart"
EFFECTS = []           # it prints less; it does nothing in the fort
MEASURES = []          # read from the log: grep -c "  note: " unattended.log over the game years
DONE = "under 300 note lines a year a fort in unattended.log however often the overseer starts; quiet.json beside notes.log"
