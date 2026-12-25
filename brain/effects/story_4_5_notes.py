"""What package 4.5's quiet notes should be seen to do. Read by the lane `report`."""
PACKAGE = "4.5 notes"
SWITCH = "saga_quiet_notes_on"
TITLE = "Quiet notes"
EFFECTS = []           # it prints less; it does nothing in the fort
MEASURES = []          # read from the log: grep -c "  note: " unattended.log over the game years
DONE = ("under 300 note lines a year a fort in unattended.log (1,000 to 3,600 before); every NEEDS YOU line names an act of "
        "the owner's; every change of words still in logs/forts/<fort>/notes.log")
