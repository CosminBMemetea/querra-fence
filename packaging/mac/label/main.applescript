-- Querra Label: review a labelling set's drafted frames in the browser (tools/label_drafts.py serve), as a Mac app.
-- Lists the sets under ~/querra-data/real, starts the page's server on a free port, opens the browser, and stops the
-- server when you click Stop. Built by packaging/mac/build.sh.

on run
	set res to POSIX path of (path to me) & "Contents/Resources/"
	set base to POSIX path of (path to home folder) & "querra-data/real"
	set other to "Another folder..."
	set listing to do shell script quoted form of (res & "sets.sh") & " " & quoted form of base
	if listing is "" then
		set choices to {other}
	else
		set choices to (paragraphs of listing) & {other}
	end if
	set pick to choose from list choices with title "Querra Label" with prompt "Which frames do you want to label?" default items {item 1 of choices} OK button name "Open" cancel button name "Quit"
	if pick is false then return
	set pick to item 1 of pick
	if pick is other then
		try
			set startAt to POSIX file base as alias
		on error
			set startAt to path to home folder
		end try
		set d to POSIX path of (choose folder with prompt "A labelling folder (it has images/all inside):" default location startAt)
		set label to d
	else
		set AppleScript's text item delimiters to "  ·  "
		set label to text item 1 of pick
		set AppleScript's text item delimiters to ""
		set d to base & "/" & label
	end if
	try
		set port to do shell script quoted form of (res & "start.sh") & " " & quoted form of d
	on error msg
		display dialog msg buttons {"OK"} default button 1 with title "Querra Label" with icon stop
		return
	end try
	set pageUrl to "http://127.0.0.1:" & port & "/"
	open location pageUrl
	repeat
		set r to display dialog "Labelling " & label & return & pageUrl & return & return & ¬
			"Every save (Enter) is written at once. Click Stop when you are done." buttons {"Open the page again", "Stop"} ¬
			default button "Stop" with title "Querra Label" giving up after 43200
		if button returned of r is "Stop" then exit repeat
		if button returned of r is "Open the page again" then open location pageUrl
	end repeat
	do shell script quoted form of (res & "start.sh") & " --stop " & port
end run
