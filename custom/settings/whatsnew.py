"""What each build of the kit changed: the texts of Change Notes (pages/notes.py).

Newest first, and every build stays listed. Loaded only when Change Notes is opened or searched: the texts are the
largest thing the settings have in memory.
"""

from __future__ import annotations

# (build, [(what, where to find it or what it does)])
WHATS_NEW: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "-145 · January 1",
        [
            (
                "Kioku RWKV",
                "The new name of this app in the store and on its page. On the Home Screen it is Kioku, as before.",
            ),
            (
                "D-pad",
                "Some controllers send theirs as a right stick, which only scrolled. It zooms now, and Controls… hears "
                "all four directions.",
            ),
            (
                "Controller in the Top Bar",
                "A small controller beside RWKV while one is connected. Top Bar › Controller Sign.",
            ),
            (
                "Copy to Another Device",
                "Leaves the other device's top bar and answer bar as they are. A switch there takes them too.",
            ),
            (
                "Ready for Anki 128",
                "Tools › Add-ons, and typing in Browse, in Settings and in an add-on's Config, work with the next Anki "
                "as they do now. At its first start RWKV builds its data from your reviews once more.",
            ),
            (
                "RWKV's New Setup Page",
                "Comes with Anki 128. What it changes in Anki's own settings stays, also when Settings is open.",
            ),
        ],
    ),
    (
        "-144 · January 1",
        [
            (
                "Zoom on the D-pad",
                "Where scrolling had been moved to other directions, the zoom had no button. It is on the other two "
                "now. Gestures › D-pad Scrolls With sets all four at once.",
            ),
        ],
    ),
    (
        "-143 · January 1",
        [
            (
                "Copy Settings to Another Device",
                "General › Copy to Another Device saves this device's settings with your collection. Sync both "
                "devices, then use them on the other one. Undo takes it back.",
            ),
        ],
    ),
    (
        "-142 · January 1",
        [
            (
                "One Bar on iPad",
                "The time, Wi-Fi and battery are in Kioku's top bar, and the iPad's own status bar is hidden. "
                "Top Bar › Status › In the Top Bar turns that off.",
            ),
        ],
    ),
    (
        "-141 · January 1",
        [
            (
                "Sync in the Top Bar",
                "While it turns, its symbol is level with the icons a theme add-on draws, and as large.",
            ),
        ],
    ),
    (
        "-140 · January 1",
        [
            (
                "Studied Today",
                "The line under the deck list stays visible when a theme add-on hides it.",
            ),
        ],
    ),
    (
        "-139 · January 1",
        [
            (
                "Heat Map",
                "Today, the arrows and Show Cards are pills now, whatever theme add-on is on.",
            ),
        ],
    ),
    (
        "-138 · December 31",
        [
            (
                "Zoom With the D-Pad",
                "While you study, right on a controller's D-pad makes the card's text larger and left makes it "
                "smaller, as you hold the controller. Keep it pressed to go on. General › Gamepad › Controls… changes "
                "the buttons.",
            ),
            (
                "Choose Cards in Browse",
                "Hold one card, then tap the others. Suspend, Flag, Change Deck, tags, Set Due Date, Mark and Delete "
                "Notes are buttons over the list, and Done ends it.",
            ),
            (
                "A Deck's Page",
                "The counts stand side by side, with the time to finish and the buttons right under Study Now, so "
                "everything fits on one screen. The heat map comes last.",
            ),
            (
                "The Deck List",
                "Long names take two lines, and the fold arrow is easier to hit.",
            ),
            (
                "Studying",
                "Undo is in the message after you suspend, bury or delete a card, in Browse too. A card you pinched "
                "larger no longer carries its zoom to the next one.",
            ),
            (
                "Remaining Time",
                "The figures over the answer buttons stand in columns where they fit, and their names are larger. Days "
                "shows 90 and 365 days as weeks, and a finger that slides along a chart reads its values. Text is "
                "larger on every tab.",
            ),
            (
                "Sync",
                "At the start and when you come back, the sync window only appears if there is something to sync. When "
                "iOS has no connection there is no warning.",
            ),
            (
                "Faster",
                "The opening screen leaves sooner, and Browse no longer stops while it looks for cards or sorts them.",
            ),
        ],
    ),
    (
        "-137 · December 31",
        [
            (
                "Heat Map",
                "Built in now, under the deck list and on a deck's page. Tap a day for its reviews, then Show Cards "
                "to see them in Browse. The arrows go to other years.",
            ),
            (
                "Its Settings",
                "Decks › Heat Map has its color, a full year or six months, the cards due on days ahead, and decks to "
                "leave out.",
            ),
            (
                "Review Heatmap",
                "The add-on isn't needed any more, and isn't loaded while the built-in one is on. Its settings were "
                "taken over, so you can delete it in Tools › Add-ons.",
            ),
            (
                "Fixed",
                "An error that some add-ons' windows caused when the screen changed, Review Heatmap's among them.",
            ),
        ],
    ),
    (
        "-136 · December 31",
        [
            (
                "Search Decks",
                "A magnifying glass beside the title Decks. A tap on it brings up the search field, and Cancel takes "
                "it away again, so it no longer has a line of its own over the list.",
            ),
            (
                "Due Only",
                "Now beside the magnifying glass, larger, and filled while it is on.",
            ),
            (
                "Remaining Time",
                "The Speed tab is easier to read: larger text, each card's or deck's time beside its name, and the "
                "other figures in a line of their own. Text no longer overlaps there.",
            ),
            (
                "Easier to Read",
                "Grey text on Remaining Time's light pages is darker, and the names under Today's counts are larger.",
            ),
        ],
    ),
    (
        "-135 · December 31",
        [
            (
                "Search Decks",
                "The field over the deck list finds any deck by words of its name or its parents, also inside folded "
                "ones. Tap a result to open it.",
            ),
            (
                "Due Only",
                "Beside the search field, it hides the decks with nothing to do today until you tap it again. Decks › "
                "Search and Due Only hides the line.",
            ),
            (
                "The Deck List",
                "Coming back from a deck, the list is where you left it, with that deck in view.",
            ),
            (
                "Next Deck",
                "A finished deck's page offers the next one with cards due. A tap, or B on a controller, takes "
                "you to its first card.",
            ),
            (
                "Edit the Previous Card",
                "After an answer, Edit beside Undo opens the note of the card you just graded. The grade stays, and "
                "Back returns to the card you were on. Also in the review's ⋯ › Card.",
            ),
            (
                "Swipe Right",
                "With Swipe to Grade on, a swipe to the right on the question shows the answer instead of leaving for "
                "the deck list. A swipe from the left edge still goes back. Gestures has the choice.",
            ),
            (
                "Flags and Mark",
                "Hold a card to pick one of the seven flags or to mark its note. A tap on the flag it has takes it "
                "off.",
            ),
            (
                "Taps and Swipes",
                "Swipes, and taps on the answer, can also flag a card red, mark, edit or bury it, replay its audio or "
                "show its info. Choose in Gestures.",
            ),
            (
                "Remaining Time",
                "The Speed tab lists the cards you spent the most minutes on; a tap opens one in Browse. By Deck adds "
                "subdecks up, opens with a tap and sorts by Time or Weakest.",
            ),
            (
                "Your Streak",
                "It counts only days on which you answered a card. A day with nothing but Set Due Date or Forget no "
                "longer counts, so the number can be lower than before.",
            ),
            (
                "Backups",
                "Sync and Backups shows when the last one was made, and says so when one was skipped or is overdue. "
                "Back Up Now makes one; Restore or Share lists them all.",
            ),
        ],
    ),
    (
        "-134 · December 30",
        [
            (
                "Remaining Time",
                "Swipe its box off the screen from the bottom, and the arrow waits at the bottom too. A tap on it puts "
                "the box back where it was. With the phone on its side, a flick takes the box off at either edge.",
            ),
        ],
    ),
    (
        "-133 · December 30",
        [
            (
                "Updates",
                "BariStore, SideStore, AltStore and LiveContainer can follow this app's source and offer each new "
                "build. Each has a version number of its own now.",
            ),
            (
                "Gamepad",
                "A new install takes a controller as held upright. Yours stays as it is: Gestures › Gamepad › "
                "Controller With A at the Top.",
            ),
        ],
    ),
    (
        "-132 · December 29",
        [
            (
                "Remaining Time",
                "The progress line of a filtered deck keeps every answer after Reset Session, a long break or a look "
                "into another deck. New Session is called Reset Session everywhere.",
            ),
            (
                "The Dashboard",
                "Graphs that count cards have whole numbers at the side, also right after a reset. Clearer notes under "
                "Adjusted to You and What Makes You Slower.",
            ),
        ],
    ),
    (
        "-131 · December 29",
        [
            (
                "Remaining Time",
                "Remaining Time… in ⋯ and in ☰ › Review Settings opens the dashboard. Its gear opens the settings. "
                "Reset is at the top of Session and RWKV, and at the top of the settings too.",
            ),
            (
                "The Dashboard",
                "Shorter pages, larger graphs, plainer words. Tap a graph for its figures. The figures follow each "
                "answer, and Accuracy says how much of your history it learned from.",
            ),
            (
                "Save Data",
                "Remaining Time › Data. Off, no new predictions and sessions are kept for the dashboard, and Predicted "
                "learns nothing new. Anki's review history isn't affected.",
            ),
            (
                "RWKV › Calibration",
                "A page of its own: how much you remembered of what RWKV expected, for the last 7 days up to all "
                "reviews, with today's answers in it.",
            ),
            (
                "Gamepad",
                "In a long menu the chosen row is lit and stays in view. While the iPhone asks for a text, no button "
                "answers the card behind it.",
            ),
            (
                "Fixes",
                "A session ends after a long break also when nothing was answered in it. The streak is right after a "
                "sync. Dark mode by the sun comes when you leave a review. Choose Deck opens at the deck in use.",
            ),
        ],
    ),
    (
        "-130 · December 29",
        [
            (
                "Deck List",
                "Drag a subdeck to the top of the list to move it out to the main list. Decks stay in the order of "
                "their names, as Anki keeps them.",
            ),
            (
                "Undo on the Controller",
                "On any screen now, and for settings too: it takes back the last change, whatever it was. The button "
                "is the one from your reviews (L1), and Previous Item is on L2. General › Gamepad › Controls… changes "
                "both.",
            ),
            (
                "Background Strength",
                "The deck list's colors are deeper. Appearance › Decks has Soft, as they were, Medium and Deep.",
            ),
            (
                "Dark Opening Screen",
                "The app opens dark, by day too. Appearance › Light and Dark turns it off. iOS's own first moment is "
                "black either way.",
            ),
            (
                "Full Screen",
                "Gone from ☰ › View: the bars leave the card its room. Cards and Review › Hide in Reviews still hides "
                "them.",
            ),
            (
                "Speed",
                "The app opens sooner, and the deck list no longer moves down as it does. Settings, Anki's windows and "
                "long menus open with less work, and a review draws less.",
            ),
        ],
    ),
    (
        "-129 · December 29",
        [
            (
                "Gamepad",
                "The D-pad goes by how you hold the controller, with A at the top: → on it is up and scrolls the card "
                "up, ← is down. So it is in lists and menus too. Gestures › Gamepad turns it off.",
            ),
        ],
    ),
    (
        "-128 · December 28",
        [
            (
                "Gamepad",
                "While you study, D-pad ↑ and ↓ scroll the card, and ← and → no longer do. A job you had given ↑ or ↓ "
                "moves to ← or → if that is free. General › Gamepad › Controls… changes them.",
            ),
            ("Browse", "The sidebar no longer opens blank the first time: its page is drawn beforehand."),
            (
                "Long Button Names",
                "A name too long for its button in a question, as in RWKV's about its state, is written a little "
                "smaller. It was cut off at both ends.",
            ),
            (
                "RWKV Drop-Down",
                "Its figures are whole while RWKV gets ready. They were cut under a status of two lines.",
            ),
        ],
    ),
    (
        "-127 · December 28",
        [
            (
                "Under the Hood",
                "The app's own code is laid out anew, with less work at Dark Mode, in Browse and on the way back to "
                "Decks. RWKV is untouched.",
            ),
            (
                "Next Card's Pictures",
                "Loaded ahead only when the next card is known. With RWKV-Instant that takes the deck option "
                "“Precompute next card before this card answer”.",
            ),
            (
                "Reviews",
                "The progress line and the timer go on when the answer bar is drawn again. Keep Screen On, switched "
                "off in a review, hands over to While Reviewing.",
            ),
            (
                "Remaining Time",
                "Undoing a bury or an edit keeps your last answer in the session, and two undone answers both leave "
                "it. The Session tab opens at once.",
            ),
            (
                "Decks",
                "“Pull to Sync” and a deck's sheet no longer stay when iOS takes the touch away. Covers keep their "
                "size with Compact and Roomy.",
            ),
            (
                "Windows",
                "Kioku no longer closes when light turns dark with the gamepad's Controls open. Save works by keyboard "
                "in an add-on's Config.",
            ),
            (
                "Turning the Phone",
                "Kioku could stop noticing it after a while: the space under the bar and the battery stayed as they "
                "were.",
            ),
            (
                "Settings",
                "Redesigned Parts, All Changes and Reset All also reach the pages that are already drawn.",
            ),
            ("Smaller", "About 60 faults fixed in all. Kioku Patch, for builds before -113, is gone."),
        ],
    ),
    (
        "-126 · December 28",
        [
            (
                "Reviews",
                "Holding a card you have just answered no longer opens its menu. Swipe to Grade follows new button "
                "colors.",
            ),
            ("Leaving During a Sync", "iOS no longer cuts off a sync that is still running after you leave Kioku."),
            ("Text Size", "Decks also sets the text on a finished deck's page."),
            (
                "Light to Dark",
                "No flash behind the clock as the shade passes the middle. Follow Sunrise and Sunset works at once "
                "when turned back on.",
            ),
            ("Top Bar", "The CPU figure stays with a slow refresh, and the drop-down shows the phone's heat."),
            (
                "Remaining Time",
                "A card left open over a long break is counted. Landscape places work, and Reset All keeps a deleted "
                "add-on away.",
            ),
            (
                "Settings",
                "Space Under the Bar changes the bar style you use, and a choice that wasn't taken no longer stays on "
                "the screen.",
            ),
            ("Smaller", "About 30 faults fixed in all, and less code."),
        ],
    ),
    (
        "-125 · December 27",
        [
            ("Deck List", "The deck you last opened is no longer shaded. A row is shaded only while you press it."),
        ],
    ),
    (
        "-124 · December 27",
        [
            (
                "Statistics",
                "The page has the whole screen, with the deck in one row under it. Save PDF is the share button at the "
                "top right.",
            ),
            ("Card Preview in Browse", "Replay, Back Side Only, ‹ and › are one low row along the bottom."),
            ("Card Types", "Its buttons are one row, and the preview is under the template instead of beside it."),
            ("Bottom Bar", "Decks no longer stays highlighted. A button lights up only while you press it."),
            ("Error Window", "Closing a list of decks, note types or fields no longer shows an error."),
            (
                "Faster",
                "Changing the theme with Settings open, every 50th card in a review, and coming back to Kioku after a "
                "break.",
            ),
        ],
    ),
    (
        "-123 · December 27",
        [
            (
                "Opening Kioku",
                "The opening screen shows the icon you chose, and leaves as soon as the decks are there.",
            ),
            (
                "Browse",
                "It opens at once, and its cards follow when they are found. Opened from a card, the list goes to that "
                "card.",
            ),
            ("Delete in Browse", "It works right after a search or a tap on Sort too. It used to do nothing then."),
            ("Studying", "The review limit's count no longer holds up every fifth card."),
            ("Battery Use", "Time away from Kioku no longer counts, so the number is higher than it was."),
            (
                "Add-ons",
                "Restore Defaults works with the settings shown as a form, and a switch leaves the list where it was.",
            ),
        ],
    ),
    (
        "-122 · December 27",
        [
            (
                "Edit",
                "The note opens at the screen's width and stays there. It used to open zoomed in, and move sideways.",
            ),
            (
                "Top bar pill",
                "It shows up to three figures, in any order you like: Phone › Live Usage, or tap the pill, then "
                "Settings.",
            ),
            ("Clock When Sideways", "It says AM or PM. Top Bar › Status in Landscape › AM/PM turns that off."),
            (
                "Game Controllers",
                "While you study, D-pad ← scrolls the card down and → scrolls it up. ↓ and ↑ still do too. Advanced › "
                "Gamepad › Controls… › Studying changes them.",
            ),
            ("⋯ While You Study", "Note, Card and Audio open in ⋯'s corner. They used to float higher up."),
        ],
    ),
    (
        "-121 · December 27",
        [
            (
                "Columns in Browse",
                "Each column has its name over the list, with its values under it. Tap a name to sort by it, and again "
                "to turn the order round. The column you sort by is always shown, so sorting by Lapses shows how many "
                "each card has.",
            ),
            (
                "Choosing Columns",
                "Hold a column's name, or use Columns in ⋯. When they need more room than the screen has, swipe the "
                "list sideways.",
            ),
            ("Sidebar in Browse", "It opens as wide as you left it, with one width for upright and one for sideways."),
            ("Editing in Browse", "There is room under the tags, so a short note scrolls too."),
            ("Select All", "It is at the top of ⋯ in Browse, and still in Edit."),
            ("Menus", "They are narrower. While you study, Text Size in ⋯ shows an arrow round when a tap resets it."),
        ],
    ),
    (
        "-120 · December 26",
        [
            (
                "Editing in Browse",
                "The editor stays in place when you tap to type, and fills the room above the keyboard.",
            ),
            (
                "Tags in Browse",
                "They come after the last field and scroll with the fields, so they no longer lag behind the divider.",
            ),
        ],
    ),
    (
        "-119 · December 26",
        [
            ("Top bar pill", "It can also show today's studying: cards done, % correct, minutes."),
        ],
    ),
    (
        "-118 · December 26",
        [
            ("Editing", "‹ and › in the editor's toolbar move the cursor one character. Hold one to keep going."),
            (
                "Top bar pill",
                "It can also show the battery's level or time left, memory or heat (Phone › Live Usage, or tap the "
                "pill, then Settings).",
            ),
            ("Menus", "Narrower."),
            ("Answer bar", "⋯ is easier to hit."),
        ],
    ),
    (
        "-117 · December 26",
        [
            (
                "Editing in Browse",
                "The cursor stays where you put it. It used to jump to the end of the field each time the note was "
                "saved, about half a second after a change.",
            ),
        ],
    ),
    (
        "-116 · December 25",
        [
            (
                "Game Controllers",
                "Outside a review, B selects and A goes back. The buttons while studying are as before. Advanced › "
                "Gamepad › Controls… changes both.",
            ),
        ],
    ),
    (
        "-115 · December 25",
        [
            ("Tab Bar", "Sync's symbol turns in place when the bar is small. It used to swing around as well."),
        ],
    ),
    (
        "-114 · December 25",
        [
            (
                "Remaining Time",
                "Takes about a third of the work per card when many reviews are due. It learns from your past reviews "
                "a few seconds after Kioku opens.",
            ),
            ("Browse", "Closing it frees its memory. Searching after Select All is several times faster."),
            ("Sync", "Reviews are sent when you leave Kioku, also if it was busy at that moment."),
            ("Reviews", "After you turn the phone, cards with pictures get their answer bar early again."),
        ],
    ),
    (
        "-113 · December 25",
        [
            ("Remaining Time", "When you turn the phone, the box is seen only once it is in its place at the side."),
            ("Turning the Phone", "The screen fades in when everything on it has its new place."),
            ("Reviews", "The first card, the answer bar and the Remaining Time box come in together."),
            ("Windows", "Statistics, Deck Options and the editor fade in, and a window fades out as it closes."),
        ],
    ),
    (
        "-112 · December 25",
        [
            (
                "Browse",
                "The card is on top and the list is under it. When you choose several cards, the list stays where it "
                "is.",
            ),
            ("Browse", "The sidebar's button is on the left, where the sidebar comes out."),
            ("Browse", "The sidebar's rows are closer together and no longer drift sideways as you scroll."),
            ("Decks", "The line about today is in a box like the others."),
        ],
    ),
    (
        "-111 · December 24",
        [
            ("Browse", "The sidebar opens at once and scrolls as smoothly as Settings does."),
            ("Decks", "The cards you studied today are back, right under your decks."),
        ],
    ),
    (
        "-110 · December 24",
        [
            ("Bars", "The answer bar goes away with the review. It no longer stays on the deck list."),
            ("Top Bar", "On the deck list, a leftover of the answer bar no longer lies over the three lines."),
            ("Gestures", "On the deck list, Notification Center and Control Center need only one swipe again."),
        ],
    ),
    (
        "-109 · December 24",
        [
            ("Stability", "Kioku no longer closes by itself when you close Browse or a window with a drop-down menu."),
            ("Browse", "After a touch stops a moving list, your next swipe or tap counts."),
            ("Gestures", "On the deck list, a swipe from the left edge opens the menu behind the three lines."),
        ],
    ),
    (
        "-108 · December 24",
        [
            ("Bars", "In portrait, decks pass behind the top bar too."),
            ("Browse", "The lists of cards, decks and tags coast more smoothly."),
        ],
    ),
    (
        "-107 · December 24",
        [
            ("Bars", "In portrait, cards pass behind the top bar and show above it, as they do at the bottom bar."),
        ],
    ),
    (
        "-106 · December 24",
        [
            (
                "Browse",
                "Swiping, or touching a list that is still moving, no longer selects anything. The sidebar scrolls "
                "faster.",
            ),
            ("Add-ons", "Kioku Patch and Remaining Time install as soon as you open their file with Kioku."),
        ],
    ),
    (
        "-105 · December 24",
        [
            ("Top Bar", "The three lines open the menu again on the main screen in portrait."),
        ],
    ),
    (
        "-104 · December 24",
        [
            ("Bars", "Pages Behind the Capsules no longer turns itself off when Kioku syncs at the start."),
            ("Speed", "The return from a review to the deck list is quicker the first time."),
        ],
    ),
    (
        "-103 · December 24",
        [
            ("Cards", "The area behind the clock takes the card's color right away."),
        ],
    ),
    (
        "-102 · December 24",
        [
            (
                "Remaining Time",
                "The arrow sits at the very edge of the screen, on both sides and in both orientations.",
            ),
        ],
    ),
    (
        "-101 · December 24",
        [
            ("Heatmap", "Its box has the same light gray as the deck list."),
            ("RWKV", "The graph counts up to your first 30 reviews of the day, then shows the newest 30."),
        ],
    ),
    (
        "-100 · December 24",
        [
            (
                "Remaining Time",
                "Swipe its box off the left or right edge to put it away. Tap the small arrow there to bring it back.",
            ),
            (
                "Browse",
                "The sidebar scrolls sideways for long names. The keyboard stays down until you tap the search field.",
            ),
            (
                "Cards",
                "The buttons for First Aid, Sketchy and the others have round ends, with their text in the middle.",
            ),
        ],
    ),
    (
        "-99 · December 24",
        [
            (
                "Previews",
                "The picture at the top of a Settings page folds away. Tap the arrow under it, or drag it, from "
                "anywhere on the page. Every page keeps it as you left it.",
            ),
            (
                "Remaining Time",
                "It comes with Kioku now, so there is no add-on file to install. Your sessions and settings stay.",
            ),
            ("Heatmap", "In a rounded card of its own, with days that stand out from it."),
            (
                "Names",
                "The name in the top bar and the names of decks use the room beside them before they are cut short.",
            ),
            (
                "Lines",
                "The white line under the top bar in a review is gone, and the thin one across Due, Learning and New.",
            ),
        ],
    ),
    (
        "-98 · December 24",
        [
            (
                "Settings",
                "Its pages could open blank after a sync, a change of theme or a changed setting, until Kioku was "
                "started again. Fixed.",
            ),
            (
                "RWKV",
                "Tap it in the top bar for a live graph of your last reviews, a red ring for each forgotten one. Its "
                "page in Settings has today and the last 30 days, and opens at once.",
            ),
            ("Remaining Time", "Every section fits in its top bar, once the add-on is updated."),
            ("Media sync", "The turning symbol stays beside the number of files."),
            ("Top bar", "The profile's name is in the middle on the deck screens (Settings › Top Bar)."),
            ("Usage", "Battery use without the ~, and lower graphs in the drop-down."),
        ],
    ),
    (
        "-97 · December 24",
        [
            (
                "Decks",
                "The deck list and a deck's page are there at the tap, and only the counts that changed are filled in. "
                "The list stays where you scrolled to.",
            ),
            ("Reviews", "They open in one step, and the answer bar changes with the card."),
            (
                "Grades",
                'A card you flagged, marked or edited first could lose its grade when RWKV orders the deck ("not at '
                'top of queue"). It is saved now. A card left open overnight no longer ends in an error.',
            ),
            (
                "Steadier",
                "A tap counts only for the card it began on, and nothing comes between a grade and the next card.",
            ),
            (
                "Windows",
                "Statistics, Deck Options, Add, Browse and Settings open faster. They no longer start a web process of "
                "their own.",
            ),
            ("Hide in Reviews", "It works now. It did nothing before, and is off until you choose it."),
            ("Lighter", "Less is loaded at the start, and nothing is drawn or saved again that hasn't changed."),
        ],
    ),
    (
        "-96 · December 24",
        [
            (
                "Deck list",
                "New counts from RWKV take a fraction of the work they did, most of all with many decks open.",
            ),
            ("Lighter", "The top bar no longer measures links it isn't showing."),
        ],
    ),
    (
        "-95 · December 24",
        [
            (
                "Lighter",
                "Opening Settings no longer builds all its pages, and going back to Decks loads one page in place of "
                "two.",
            ),
            ("Search", "In Settings, a result opens the right page also after a sync or a change of theme."),
        ],
    ),
    (
        "-94 · December 24",
        [
            (
                "Settings",
                "Rebuilt as a page iOS scrolls and slides by itself. Choices, number pads and colors are the iPhone's "
                "own.",
            ),
            (
                "One list",
                "Anki's settings and the phone layout's are together, by subject. No second Appearance, and no Phone "
                "page in between.",
            ),
            (
                "Text Size",
                "Every size on one page, with new ones for Decks, Statistics and Editor. You can remove Zoom for Anki. "
                "Settings › Appearance › Text Size.",
            ),
            ("No doubles", "Timebox and Due Counts are only under Answer Bar now."),
            ("To go back", "Fast Settings and One Settings List are switches in General › Redesigned Parts."),
        ],
    ),
    (
        "-93 · December 24",
        [
            (
                "Scrolling",
                "A flick in Settings, Browse and other lists runs out as in the iPhone's own lists. A gentle one used "
                "to stop after a third of the way.",
            ),
            (
                "Settings",
                "iOS moves the pages as they slide, which takes far less of the processor. A card cut off by the title "
                "or a preview fades out in place of a square edge.",
            ),
            ("Remaining Time", "The same for its settings, once the add-on is updated."),
        ],
    ),
    (
        "-92 · December 23",
        [
            (
                "Swipe to Grade",
                "On a card wider than the screen, a swipe on the answer no longer goes back to the deck list.",
            ),
            ("Dark Mode", "The old screen fades out as the colors change."),
            ("Settings", "Opens again at the top, without the last search. A Classic button height of 42 stays."),
            ("Decks", "Deleting a filtered deck says its cards go back to their own decks."),
            ("Smaller", "Parts that no longer did anything are gone."),
        ],
    ),
    (
        "-91 · December 23",
        [
            (
                "Undo",
                "Stays after a quick look at another app. The sync on leaving waits 10 seconds and stops when you come "
                "back.",
            ),
            ("Sync", "Time with the phone asleep counts, so Kioku syncs after 5 minutes away."),
            (
                "Decks",
                "A slow tap opens the deck. Pulling a deck's menu down no longer syncs. The background follows light "
                "and dark at once.",
            ),
            ("Cards", "A tap on [...] shows the answer. Smaller Gaps leaves equations and < alone."),
            ("Session Progress", "The line no longer jumps while RWKV counts."),
            (
                "Settings",
                "Scrolling over Light to Dark leaves it as it was. Settings shows what a sync brought. A tap on a "
                "number opens the number pad.",
            ),
            ("Remaining Time", "Closer with more than 400 reviews due, and finished sessions are marked Finished."),
        ],
    ),
    (
        "-90 · December 22",
        [
            ("Menus", "The review ⋯ menu scrolls when it is longer than the screen."),
            ("Top Bar", "Round ends at every height, and no cut edge after the phone is turned."),
        ],
    ),
    (
        "-89 · December 22",
        [
            ("☰", "Opens again on the main screen with the phone upright."),
            (
                "Drag Decks",
                "Hold a deck, then move it onto another to make it a subdeck, or to the top of the screen to take it "
                "out. Phone › Decks.",
            ),
            (
                "Names",
                "Deck names and other short texts are typed in the iPhone's own text box. Settings › Phone › General › "
                "Redesigned Parts.",
            ),
            ("Cards", "Smaller gaps between question, answer and extra text, on this device only. Phone › Cards."),
            ("Live Usage", "The drop-down gets wider as you add to it, and its settings stay in reach."),
            (
                "Remaining Time",
                "A slimmer Settings button, which can be turned off. Its settings are also in ⋯ and in ☰ › Review "
                "Settings.",
            ),
            ("Cover Color", "Shows each color beside its name."),
            ("Smoother", "Settings scrolls without background work. The answer bar sits a little higher in portrait."),
        ],
    ),
    (
        "-88 · December 22",
        [
            (
                "Floating Capsules",
                "Cards and lists pass behind both bars, up to the edges of the screen. No blur above the answer bar. "
                "Phone › Appearance › Pages Behind the Capsules.",
            ),
            (
                "A Look for Each Style",
                "Capsule and Classic keep their own colors, layout, sizes and Remaining Time box. Switching brings "
                "them back.",
            ),
            (
                "Answer Bar",
                "Stays at one height, low on the screen. The sizes of the counts and the timer sit next to their "
                "switches, and the timebox's length can be set there.",
            ),
            ("Cards", "No flash when the next card loads. AnkiHub's View Note button is hidden. Phone › Cards."),
            (
                "Remaining Time",
                "Joins the answer bar in any color, or stays its own block. One Settings button under the figures; "
                "resetting is in the settings. Faster settings.",
            ),
            ("Live Usage", "A smaller drop-down, with its settings in it."),
            ("Menus", "Long lists in ☰ no longer cut off at the bottom. Change Notes moved to Settings."),
            ("Settings", "Pages reach the bottom of the screen, so cards keep their round corners."),
        ],
    ),
    (
        "-87 · December 22",
        [
            ("Floating Bars", "In Capsule, pages and cards fade out softly under the bars. No line, no shadow."),
            ("Straight Bars", "In Classic, the bars meet the page in a straight edge."),
            (
                "Sizes",
                "Button height, spacing, text, counts, timer and icons, for Capsule and Classic. Phone › Answer Bar › "
                "Sizes.",
            ),
            (
                "Remaining Time",
                "At the bottom of the screen, the box is part of the answer bar in Capsule. New Color choice: "
                "Automatic, Always Light or Always Dark. Settings › Remaining Time.",
            ),
            ("Landscape", "The bars stay clear of the screen's round corners."),
            (
                "Cards",
                "Text starts closer to the top bar in Capsule. The area behind the clock follows the card's color.",
            ),
            ("Deck List", "No pale band at the bottom when you pull the page past its end."),
        ],
    ),
    (
        "-86 · December 22",
        [
            (
                "Layout",
                "Put the due counts left, right, above the buttons or in the top bar, and the timer left, right or "
                "above. Drag them on a picture of the bars, for portrait and landscape. Phone › Answer Bar.",
            ),
            ("Centered Buttons", "In landscape the answer buttons stay in the middle. Switch in Layout."),
            ("Button Shape", "Round, Slightly Square or Square. Phone › Answer Bar."),
            ("Answer Bar", "No gap where the counts or the timer are turned off."),
        ],
    ),
    (
        "-85 · December 22",
        [
            (
                "Bar Style",
                "Capsule or Classic, always the same top and bottom. Card counts, timer and buttons sit inside the "
                "capsule. Phone › Appearance.",
            ),
            ("Appearance", "Bar style, bar color, background color and accent on one page, with a live preview."),
            ("Background", "Pick one color for the background behind your decks. Phone › Appearance."),
            ("Landscape", "The bars and pages use the full width."),
            (
                "Faster",
                "Settings, menus and Browse scroll with much less work, and Remaining Time's settings open at once.",
            ),
            ("Taps", "Menus and Back respond to the first tap, also while a page is still sliding in."),
            (
                "Remaining Time",
                "Out of the answer bar. The box has eight places, or drag it anywhere. Its settings and field list are "
                "new. Needs the add-on that comes with this build.",
            ),
            ("RWKV", "Tap RWKV in the top bar for this card's recall and today's results."),
            (
                "Live Usage",
                "The top bar readout's settings are here, with its refresh rate first. Battery use shows an estimate "
                "(~) until it is measured.",
            ),
            ("Answer Bar", "Button size, and a left-handed layout."),
            ("Review Settings", "⋯ is on the card again as well as in the answer bar. Phone › Answer Bar."),
            ("Previews", "Show the look you are using, and hide when a feature is off."),
            ("Settings", "Fewer adjusters. Answer Bar is below Top Bar. Check Battery Reading is gone."),
        ],
    ),
    (
        "-84 · December 22",
        [
            (
                "New design",
                "A glass tab bar at the bottom, large titles, deck covers, clearer due counts and a background that "
                "follows the day. Phone › Appearance and Phone › Decks.",
            ),
            (
                "Light to dark",
                "A slider with shades in between, and a switch that follows sunrise and sunset. Phone › Appearance.",
            ),
            (
                "More room for the card",
                "The answer buttons are one slim floating bar, the top bar hides while you review, and Remaining Time "
                "sits in the answer bar. Tap the handle at the top edge to bring the top bar back.",
            ),
            (
                "Swipe to grade",
                "Right for Good, further for Easy. Left for Again, further for Hard. The first swipe asks before it "
                "grades. Phone › Gestures.",
            ),
            ("Hold a card", "Edit, bury or suspend it. Phone › Cards."),
            ("Decks", "Swipe a deck for its actions, hold it for a preview and menu, or tap ⋯ for a sheet."),
            ("Browse", "Each card is one row, with the count and the sort above the list."),
            (
                "Settings",
                "Phone has new pages: Design, Decks, Cards, Answer Bar, Top Bar, Gestures, Start and Sync, Battery and "
                "Speed, Live Usage and General. Related switches are now one. Search finds any setting.",
            ),
            ("Review Settings", "Text size, swipes and more from ☰, without starting a review."),
            (
                "Usage in the top bar",
                "One figure in a pill that turns amber or red under load. Choose how often it refreshes in Phone › Top "
                "Bar.",
            ),
            (
                "Faster",
                "The deck list loads less than half as much, the next card's pictures load while you read, and RWKV "
                "starts its scoring once the next card is on screen.",
            ),
            ("Audio", "Opening Kioku no longer stops your music. Card audio is off; turn it on in Phone › Cards."),
            ("Files", "Open .apkg, .colpkg and .ankiaddon files in Kioku from the share sheet."),
            ("Start", "Kioku opens on your last deck. Phone › Start and Sync."),
            (
                "iPad",
                "The opening screen fills the display. Decks sit beside the card in landscape, and in Browse you can "
                "drag cards onto a deck.",
            ),
            (
                "Also new",
                "Haptics as cards turn, card animations and fonts, tilt, VoiceOver labels, the iPhone's own text size, "
                "and dark and tinted app icons.",
            ),
        ],
    ),
    (
        "-83 · December 21",
        [
            (
                "Motion",
                "New in Phone › Look › Motion: buttons shrink a little while pressed, cards fade in, a shadow shows "
                "under the top bar while you scroll, and Dark Mode fades between light and dark.",
            ),
            ("Haptics", "A firmer tick on Undo, beside the light one when you answer."),
        ],
    ),
    (
        "-82 · December 21",
        [
            ("Rounded corners", "Phone › Look › Rounded Bar Corners turns the bars' curved corners on or off."),
        ],
    ),
    (
        "-81 · December 21",
        [
            ("Rounded corners", "A smaller curve on the bars' corners."),
        ],
    ),
    (
        "-80 · December 21",
        [
            (
                "Rounded corners",
                "Now on the bars: the top bar's lower corners and the answer bar's upper ones curve, with the page's "
                "colour in the curve.",
            ),
        ],
    ),
    (
        "-79 · December 21",
        [
            (
                "Text Size",
                "Phone › Look › Text Size, 85% to start: cards, pages, bars and Kioku's windows look as they did at "
                "85%, while Preferences' interface size stays at 100%, so there are no stray lines. From the next "
                "start.",
            ),
            (
                "Opening screen",
                "Stays at least 2 seconds and waits for the deck list to say it has finished loading, then fades into "
                "it.",
            ),
            (
                "Rounded corners",
                "The page's corners round off where it meets the top bar, and the answer bar on the review screen. The "
                "heatmap and the type-in answer field are rounded too.",
            ),
            ("Undo capsule", "Smaller."),
        ],
    ),
    (
        "-78 · December 21",
        [
            (
                "Swipe back",
                "Swiping in from the screen's left edge now works on the phone. Since -70 it never switched on at "
                "start, so only swipes on lists went back.",
            ),
            (
                "Remaining Time",
                "The deck's name is looked up while the deck's page shows, so the first card of a review no longer "
                "waits on it.",
            ),
            ("Live Usage log", "A review's card count no longer goes negative after a sync."),
        ],
    ),
    (
        "-77 · December 20",
        [
            (
                "Opening screen",
                "Shows the same picture as your Home Screen icon: Anki's star when that is the icon you chose, Kioku's "
                "cards otherwise.",
            ),
        ],
    ),
    (
        "-76 · December 20",
        [
            (
                "Opening screen",
                "Kioku opens on a clean screen with its mark, the same plain background as iOS's launch screen, and "
                "fades into the deck list once it has drawn, instead of showing the windows as they are built. Any "
                "question that pops up at start ends it at once.",
            ),
            ("Deck title", "A deck's name on its page is smaller: 28 points, iOS's Title 1, instead of 34."),
            (
                "Top bar",
                "In portrait the main buttons sit centred on the screen: the gaps between them give a little room when "
                'that is what it takes, and the CPU readout drops its "CPU" word if that is enough. With both figures '
                "showing it is wider than RWKV, so they sit as near the middle as the room allows.",
            ),
        ],
    ),
    (
        "-75 · December 20",
        [
            (
                "Lighter drawing",
                "Settings, menus and Anki's windows no longer redraw the whole window for every change. That was the "
                "old fix for thin lines at 85%, which you no longer see, so scrolling and switches there cost less.",
            ),
        ],
    ),
    (
        "-74 · December 20",
        [
            (
                "Settings",
                "Settings stays ready in memory after you close it, so it opens again at once. It is built fresh after "
                "a sync, a theme change or any settings change, so it never shows or saves anything out of date.",
            ),
            (
                "Top bar",
                "The same order in portrait and landscape: ☰ and the CPU readout at the left, the main buttons "
                "centred, RWKV to their right (then the time in landscape).",
            ),
            (
                "Remaining Time",
                "On the phone, its window's grey bar of seven buttons is now one row with the open section's name; tap "
                "it for the sections as the app's own menu.",
            ),
        ],
    ),
    (
        "-73 · December 20",
        [
            (
                "Top bar",
                "☰, RWKV, the CPU readout and the landscape time are all in the same grey as the main bar's buttons. "
                "RWKV's status dot keeps its colour.",
            ),
            (
                "Usage drop-down",
                "Smaller, and it stays open until you tap outside it. It shows the battery level, its use per hour and "
                "the time left, the heat and Kioku's memory, above the graphs you choose.",
            ),
            (
                "Live Usage",
                "New: Drop-Down Shows, to pick what the drop-down shows (CPU, Battery Use, Memory, Heat, Battery Level "
                "and the figures); a two-hour Memory graph; Time Left and Memory rows.",
            ),
        ],
    ),
    (
        "-72 · December 20",
        [
            (
                "Menus",
                "Swipe right on any list opened from ☰ or a deck's gear to go back to the list before it, as in iOS. "
                "The lift after the swipe taps nothing.",
            ),
            ("Deck screens", "The deck list and a deck's overview now move up and down only, never side to side."),
        ],
    ),
    (
        "-71 · December 20",
        [
            (
                "Sync icon",
                "The Sync icon in the top bar sits in line with the others again. -70 had moved its hidden spinner out "
                "of the line, which put the icon a few points low.",
            ),
        ],
    ),
    (
        "-70 · December 20",
        [
            (
                "Swipe back",
                "Swiping from the left edge goes back again: since -59 it stopped working 1.5 s after Kioku started. "
                "With its switch off, a touch at the left edge now reaches the card.",
            ),
            (
                "Fewer switches",
                "Five more rows are gone and stay on: Search Field, Number Pad Only When Tapped, Drag to Scroll in "
                "Lists, Status Bar Tap Scrolls to Top and Battery Savers. Sharp Settings and Menus is gone too: Anki "
                "sets its own scale at start, so it never took effect.",
            ),
            (
                "Settings",
                "Preferences opens about a third faster, and a closed one is cleared a few seconds later, so Dark Mode "
                "no longer slows down after visits to Settings. Choices beside their label show the value at the "
                "chevrons, notes sit under the card they explain, no page repeats its title, and the Add-ons list is "
                "16 px from both sides.",
            ),
            (
                "Review screen",
                "Each card asks Anki for less (7 calls for a question instead of 12, none for the Undo capsule), and "
                "taps and scrolls on the card do less work. The large counts show the review limit's “(/40)” too. "
                "Larger Text and Smaller Text end in their symbols like the other ⋯ rows, and the answer bar preview "
                "in Settings is drawn the way the bar is.",
            ),
            (
                "Menus",
                "☰'s lists and Back stay where ☰ is (they crept 20 points higher each time). No desktop shortcut "
                "underlines, and a deck's gear opens RWKV's list in place. Menus keep less memory and fade with less "
                "work.",
            ),
            (
                "Alerts and cards",
                "Reposition, Reset and the AnkiWeb sign-in are rounded cards over the dimmed screen, with the alerts' "
                "buttons and, in dark, their grey panel; their buttons follow the card when the phone turns. An alert "
                "open during a theme change takes the new colors, and the sync spinner redraws only itself.",
            ),
            (
                "Top bar and usage",
                "Sync's spinner no longer pushes the other links aside. The readout shows a figure as soon as you're "
                "back, the graphs redraw only when something changes, Live Usage's grid lines are sharp with one line "
                "between graphs, and the drop-down stops reading once it closes. In landscape the clock changes on the "
                "minute.",
            ),
            (
                "Deck list and overview",
                "The answer bar no longer flashes under the overview after a review. The congratulations page has the "
                "overview's look and buttons. The overview's buttons sit as close under the page as the deck list's, "
                "and both pages end clear of the home bar. In landscape the overview is as wide as the deck list's "
                "card and the heatmap is centred; zeros are grey, and the deck's name is iOS's large-title size.",
            ),
            (
                "Sync when back",
                "Coming back syncs once, never in the background, and no sync is lost when the quiet sync from leaving "
                "ends after you're back.",
            ),
            (
                "Browse",
                "Rows are 15 px from the start, the main column too, and the columns fit the screen without a sideways "
                "scroll bar.",
            ),
            (
                "Remaining Time",
                "Its work per card is cut by more than half, and its training and saving run off the main thread, so "
                "answering is smoother. A side's box always sits on the 8 px border (Distance from Edge is gone). Its "
                "settings follow a theme change, the dashboard is readable on a phone, and New session stays new after "
                "a restart. Update the add-on too.",
            ),
            (
                "Battery and builds",
                "Profiling costs nothing while off, and a tap runs about a tenth as many of Kioku's event checks. Each "
                "build is checked at 245 places (99 before), so a Kioku update that moved something is held back, and "
                "the start guard protects every new IPA.",
            ),
        ],
    ),
    (
        "-69 · December 20",
        [
            (
                "iOS alerts",
                "Syncing and other progress windows, messages, questions and name prompts (Add Deck, Rename) open as "
                "iOS 26 alerts: a rounded card over a dimmed screen, capsule buttons, a spinner while waiting. A long "
                "message stops at a whole line with OK still on screen. Phone › Look › iOS 26 Alerts switches back to "
                "Anki's boxes.",
            ),
            (
                "RWKV in Settings",
                "Preferences' main list has RWKV and Remaining Time under Anki's pages. Remaining Time's pages open as "
                "Settings pages, and its Settings… and the dashboard's Settings tab open them too.",
            ),
            (
                "Top bar taps",
                "Each button takes taps up to halfway to its neighbours, so there are no dead gaps, and no grey box "
                "flashes behind ☰ or RWKV. In portrait RWKV sits beside ☰ at any interface size, and everything sits "
                "on the bar's midline. In landscape the CPU readout is further from ☰.",
            ),
            (
                "Usage graphs",
                "The CPU graph's stuck blue line is gone: it draws only its 3 minutes and breaks where readings "
                "paused. The drop-down shows battery use per hour (Live Usage shows that and the level). The readout "
                "keeps its width as CPU passes 10%.",
            ),
            (
                "Time and battery",
                "In landscape they come straight back after you turn the phone, instead of at the next minute.",
            ),
            (
                "Review ⋯ menu",
                "Auto Advance flips in place like the other switches, even when it's off. No keyboard hints, so the "
                "menu fits the screen, and it no longer shifts after a flip. The Tools button's menu opens again after "
                "the answer bar's ⋯ was used.",
            ),
            (
                "Remaining Time",
                "A pinched size holds on every card. Landscape keeps its own place across cards and uses portrait's "
                "height until you drop it sideways. The box sits exactly 8 px from the edges, a wide strip wraps "
                "instead of running off, and its icons are easier to tap (update the add-on too).",
            ),
            (
                "Settings pages",
                "The blue back chevron is really drawn, numbers are grey, and headers, switches and chevrons line up "
                "with the rows. Long choices end in “…”, notes sit under the card they explain, buttons start at the "
                "inset, and Reset All to Defaults… is red.",
            ),
            (
                "Deck list and overview",
                "Today's Due waits for RWKV's counts instead of showing 0 and jumping. The overview's heatmap is as "
                "wide as the card. Pulling to sync does nothing while a sync is running.",
            ),
            (
                "Battery",
                "Anki's 10-minute refresh rests while Kioku is in the background and catches up once you're back. The "
                "sync when you come back waits for a busy Anki instead of being dropped.",
            ),
            (
                "Anki's windows",
                "Browse's title keeps its count, Find and Replace's fields no longer show code, Config forms fit the "
                "screen, and grey buttons show in light mode.",
            ),
            (
                "One look everywhere",
                "The deck list, overview and buttons use the same iOS 26 blue as Settings and the alerts, and every "
                "card has the same rounded corners. OK in Custom Study, Find and Replace, Filtered Deck and Export is "
                "blue like Add's. Windows, Browse included, line up 16 px from the sides. Menu rows that open a list "
                "end in a grey chevron, and drop-downs have no grey square in dark mode.",
            ),
        ],
    ),
    (
        "-68 · December 19",
        [
            (
                "Time and battery",
                "In landscape the top bar checks again a moment after turning, changing screens or coming back to "
                "Kioku, so the time and battery don't go missing when iOS hides its status bar late.",
            ),
        ],
    ),
    (
        "-67 · December 19",
        [
            (
                "Top bar back",
                "-66 measured the top bar before it was laid out and sized it to almost nothing; the bars are now "
                "measured against the screen's width.",
            ),
        ],
    ),
    (
        "-66 · December 19",
        [
            (
                "Landscape answer bar",
                "The review bar is sized by the page's own scale, so it isn't cut short; the rounded corners stay off "
                "in landscape.",
            ),
        ],
    ),
    (
        "-65 · December 19",
        [
            (
                "Remaining Time, sideways",
                "Portrait and landscape each remember where you dropped the bar, and in landscape it can go all the "
                "way to the screen's sides (update the add-on too).",
            ),
            ("Readout spacing", "The CPU readout is bold like RWKV and sits further from ☰ and RWKV."),
            (
                "Landscape answer bar",
                "The space under Show Answer is back in landscape; the rounded corners are for portrait, where the "
                "buttons reach them.",
            ),
        ],
    ),
    (
        "-64 · December 19",
        [
            (
                "No stray lines",
                "Preferences, menus and Anki's windows are drawn at 100% in whole screen pixels; your cards, deck list "
                "and bars keep your interface size. Phone › Look › Sharp Settings and Menus.",
            ),
            (
                "Usage graphs from the top bar",
                "Tap the CPU readout for a small drop-down of CPU and battery graphs; it samples only while open.",
            ),
            ("Readout size", "The CPU readout uses the top bar's own text size."),
            (
                "Into the corners",
                "The answer bar's outer buttons follow the screen's rounded corners. Phone › Answer Bar › Into the "
                "Rounded Corners.",
            ),
            (
                "Pinch Remaining Time",
                "Pinch its bar to make it bigger or smaller; the text follows (update the add-on too).",
            ),
        ],
    ),
    (
        "-63 · December 19",
        [
            (
                "Note ›",
                "The review ⋯ menu's note rows (Mark, Bury, Suspend, Create Copy, Delete Note) fold into one Note › "
                "row beside Card › and Audio ›: a shorter menu.",
            ),
            (
                "Overview buttons",
                "Options, Custom Study and Description are capsule buttons at the bottom, under the time estimate, "
                "like the deck list's.",
            ),
            ("Usage readout in white", "The top bar's CPU readout has RWKV's colour instead of a dimmed one."),
            (
                "Move Remaining Time",
                "Drag its bar anywhere on the card; it snaps to the nearest side, or into the card's corner when "
                "dropped near one (update the add-on too).",
            ),
        ],
    ),
    (
        "-62 · December 19",
        [
            ("Usage readout at the left", "The CPU and battery-use readout sits at the left beside ☰ and RWKV."),
        ],
    ),
    (
        "-61 · December 19",
        [
            (
                "☰ at the left",
                "☰ back at the left edge with RWKV beside it; the usage readout sits at the right. ☰'s menu opens at "
                "the left.",
            ),
            (
                "Links centred",
                "Anki's links stay in the middle of the screen whenever they fit, however wide the left and right "
                "sides are.",
            ),
            (
                "Battery percentage beside the icon",
                "Readable at every level (inside, the fill's edge split the digits).",
            ),
        ],
    ),
    (
        "-60 · December 19",
        [
            (
                "Live Usage",
                "Graphs of Kioku's CPU, memory, battery and heat, now and over the last two hours, and which part of "
                "Kioku the CPU goes to. Phone › Live Usage.",
            ),
            ("Usage in the top bar", "Optional: CPU and/or battery use per hour beside ☰. Top Bar › Usage."),
            (
                "Battery number readable",
                "The number in the landscape battery is two-tone, as iOS draws it: light over the empty part, cut out "
                "of the fill.",
            ),
            (
                "Remaining Time uses less",
                "Its bar ticks every 5 s instead of every second while nothing it shows changes, and no longer "
                "restyles itself each tick (update the add-on too).",
            ),
        ],
    ),
    (
        "-59 · December 19",
        [
            (
                "Swipe back",
                "Swipe right from the left edge to go back, in Settings and everywhere else. Gestures and Touch › "
                "Navigation.",
            ),
            ("Plain back chevron", "Back is a blue chevron, as in most apps, without the circle."),
            (
                "Top bar",
                "RWKV at the left and ☰ at the right, both on the bar's midline; in landscape RWKV sits centred "
                "between the links and the time.",
            ),
            (
                "Clear of the Dynamic Island",
                "Menus (the review ⋯ menu too) stay inside the safe area. The Remaining Time add-on's bar does too "
                "(its own update).",
            ),
            (
                "No number pad at once",
                "Settings pages like Review (and windows like Custom Study) open without the pad; tap a number to "
                "bring it up.",
            ),
            (
                "Settings stay put",
                "Going back to a settings list puts it where you left it; it no longer creeps up a little each time.",
            ),
            (
                "Dark Mode from the ⋯ menu",
                "Quick again: the menu closes first, then the theme changes (the other switches still keep it open).",
            ),
            (
                "Heatmap inset",
                "The Review Heatmap calendar lines up with the deck card and the buttons instead of running to the "
                "screen edges.",
            ),
        ],
    ),
    (
        "-58 · December 19",
        [
            (
                "Bar under Decks and the overview",
                "Really gone now: its page measures nothing, so Anki's own measuring can't open it again.",
            ),
        ],
    ),
    (
        "-57 · December 19",
        [
            (
                "Menus stay open for switches",
                "Keep Screen On, Dark Mode, Auto Advance and the other switches in the review ⋯ menu flip in place; "
                "the menu closes when you tap away or pick a row that opens something.",
            ),
            (
                "One set of buttons on Decks and the overview",
                "Their buttons are the capsules in the page; the slate bar under them no longer shows as well.",
            ),
            ("☰ › Settings…", "Opens Preferences on its main list. Phone is the first row there."),
            ("Change Notes", "This list, with every build."),
            (
                "Fewer settings",
                "Switches that only existed to compare a fix with Kioku's own are gone; those fixes stay on. Test "
                "Models is gone (upstream removed it).",
            ),
            (
                "Ready for Kioku build 20",
                "Kioku 0.2.14's redraw watcher joins the kit's one event filter, and its re-measure of a too-tall "
                "answer bar goes through.",
            ),
        ],
    ),
    (
        "-56 · December 17",
        [
            (
                "Kioku build 19",
                "On upstream's newest build (Anki fork build 126): Undo also undoes the answer in RWKV, faster RWKV "
                "rebuilds with much less memory, a daily review minimum in Deck Options, an RWKV dashboard (RWKV in "
                "the top bar), and a smaller app.",
            ),
            ("Kept working", "The RWKV saved-state fix follows the fork's new layout."),
        ],
    ),
    (
        "-55 · December 15",
        [
            (
                "No line over the answer bar",
                "The white line under a dark card is gone: the space behind the card takes the card's colour.",
            ),
        ],
    ),
    (
        "-54 · December 15",
        [
            ("Today", "Due, Learning and New only, the red Learning count in the middle."),
        ],
    ),
    (
        "-53 · December 15",
        [
            ("Text size", "The ⋯ menu stays open and still while you tap A+, A− or the size."),
            ("Dark Mode", "The card and bars turn at once; the rest follows."),
            ("Home screen", "Create Deck, Import and Get Shared are small buttons at the bottom."),
        ],
    ),
    (
        "-52 · December 15",
        [
            ("Deck list", "RWKV's counts start once the list is drawn, so it opens without waiting."),
            ("Sound", "A card's sound is checked near its end, not ten times a second."),
        ],
    ),
    (
        "-51 · December 15",
        [
            ("☰", "Back to plain three lines."),
            ("Smoother reviews", "No full memory clean-up in the middle of a review."),
        ],
    ),
    (
        "-50 · December 15",
        [
            ("iOS 26 menus", "Rounded panels with a shadow, symbols and a fade-in."),
            ("Capsule messages", "Anki's yellow tooltips as iOS capsules."),
        ],
    ),
    (
        "-49 · December 15",
        [
            ("Faster Dark Mode", "A light/dark change no longer rebuilds Qt's whole style."),
            ("No black lines", "Windows and menus are redrawn whole at 85% interface size."),
        ],
    ),
    (
        "-48 · December 15",
        [
            (
                "Sync when you leave and come back",
                "Reviews reach AnkiWeb when Kioku goes to the background; other devices' come down when you return.",
            ),
            ("Undo for a moment", "An Undo capsule after each answer."),
            ("Screen while reviewing", "Stays on while cards keep coming."),
        ],
    ),
    (
        "-47 · December 15",
        [
            ("Preferences", "Pages slide in as in iOS and are ready before you tap them."),
        ],
    ),
    (
        "-46 · December 15",
        [
            ("Search in Preferences", "A search field at the top of Preferences."),
            ("Deck list", "Today at the top, and pull down to sync."),
        ],
    ),
    (
        "-45 · December 14",
        [
            (
                "iOS deck list and overview",
                "Anki's deck list and overview as iOS lists; answer buttons to the screen's edges.",
            ),
        ],
    ),
    (
        "-44 · December 14",
        [
            ("Swipe to scroll", "Every menu and list scrolls by swipe; no side scroll bars."),
        ],
    ),
    (
        "-43 · December 14",
        [
            ("Anki's windows", "Custom Study, Choose Deck, prompts, Note Types and Browse in the iOS look."),
        ],
    ),
    (
        "-42 · December 14",
        [
            (
                "Updates",
                "The kit can follow each new Kioku RWKV build and publish it for SideStore; a start guard turns the "
                "kit off if a new build won't start.",
            ),
        ],
    ),
    (
        "-41 · December 13",
        [
            ("Review limit count", "The “(/40)” after the review count no longer reads every deck after each answer."),
        ],
    ),
    (
        "-40 · December 13",
        [
            ("No hot start after an install", "RWKV's saved state is used after a reinstall."),
        ],
    ),
    (
        "-39 · December 13",
        [
            ("iOS 26 look", "Settings, title bars, menus and Add-ons in the iOS 26 style."),
        ],
    ),
    (
        "-36 · December 9",
        [
            ("Review ⋯ menu", "Keep Screen On, Dark Mode, and Card › and Audio › lists."),
        ],
    ),
    (
        "-35 · December 9",
        [
            ("Cores for RWKV", "RWKV's loading can be held to fewer cores."),
        ],
    ),
    (
        "Up to -33 · December 8–9",
        [
            (
                "The phone layout",
                "AnkiMobile-style answer bar, one-row top bar with battery and time, Slate theme, gestures, drag "
                "scrolling, card text size, battery and speed savings.",
            ),
        ],
    ),
]
