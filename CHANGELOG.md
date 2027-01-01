# Changelog

What changed in each build, newest first. The app shows the short version in Settings › General › Change Notes, which goes
back further.

## -145 (2027-01-01)

Kioku Custom is called Kioku RWKV (bsk) now, and it is ready for build 128 of Anki with RWKV. All of this is also right with build 126.
At its first start with 128 RWKV builds its data from your reviews once more.

### Added

- **Controller in the top bar:** a small controller beside RWKV, before the time, for as long as one is connected. Settings › Top
  Bar › Controller Sign.
- **Include Top Bar and Answer Bar:** a switch in Copy to Another Device, off at first.
- **Build Kioku RWKV:** a workflow that builds mcgrizzz's Kioku RWKV, which this app is made from, with the newest release of
  JSchoreels/anki or another one, for when there is no build of it from mcgrizzz ([how](docs/BUILDING.md#kioku-rwkv-built-here)).

### Changed

- **The name:** Kioku RWKV (bsk), in the store, in the README and on the install page. The repository is `Kioku-RWKV-bsk`. On the Home
  Screen the app is Kioku, as before.
- **The version** says what is in the app: 128.145.22 is J128, the build of JSchoreels/anki, with -145 of the changes here. The last
  number is the run that made it. Up to now it was 26.11.19145.
- **Copy to Another Device** leaves the other device's top bar and answer bar as they are, unless the switch is on there.

### Fixed

- **The D-pad of controllers that send it as a right stick:** it only scrolled. It didn't zoom, and Controls… heard none of its four
  buttons. It does all that a D-pad does now, and a card still scrolls evenly while it is held.
- **Tools › Add-ons with 128:** an alert came at every opening, the list had only the left half of the screen, and a switch could
  turn a second add-on on or off as well.
- **Typing with 128:** Kioku ends a window above the keyboard now. In Browse the card had half the room it should have, and in
  Settings and an add-on's Config the field typed in could go out of sight.
- **RWKV's new Setup page:** what it changes in Anki's own settings stays, also when Settings is open under it.
- **Settings › RWKV › Last Saved:** the file of 128's workload forecast no longer counts as RWKV's saved data.
- **Back after a long time in another app:** the local web server's old connection is closed the way 128 expects.

## -144 (2027-01-01)

### Added

- **D-pad:** Settings › Gestures › Gamepad › D-pad Scrolls With chooses the two directions that scroll a card. The other two zoom.

### Fixed

- **Zoom on the D-pad:** scrolling moved to other directions in Controls… left the zoom without a button. It goes to the two
  directions that scrolling leaves now, also where that had happened already.

## -143 (2027-01-01)

### Added

- **Copy settings to another device:** Settings › General › Copy to Another Device saves this device's Kioku Custom settings in
  your collection, and the other device can use them after a sync. Undo takes it back. Light and dark, the space under the bar,
  the Remaining Time box's place, RWKV's settings and Anki's own stay as they are on each device.

## -142 (2027-01-01)

### Added

- **One bar on iPad:** the time, Wi-Fi and battery are in Kioku's top bar, upright and sideways, and the iPad's own status bar is
  hidden while Kioku fills the screen. Settings › Top Bar › Status › In the Top Bar turns that off.

## -141 (2027-01-01)

### Fixed

- **Sync in the top bar:** where a theme add-on draws icons for the links, the turning symbol sat below them and was smaller. It is
  level with them now, and as large.

## -140 (2027-01-01)

### Fixed

- **Studied today:** the line under the deck list stays visible when a theme add-on hides it. Only a gap was left there.

## -139 (2027-01-01)

### Changed

- **Heat map:** Today, the arrows and Show Cards are pills. A theme add-on no longer draws boxes around them.

## -138 (2026-12-31)

### Added

- **Text size on a game controller:** while you study, the two D-pad directions that don't scroll make the card's text and pictures
  larger and smaller: right and left as you hold the controller, or up and down where left and right scroll. Held down it goes on,
  and a short message says the size. It is the same setting as in the ⋯ menu, so it stays from card to card. General › Gamepad ›
  Controls… can change the buttons. A job that was on one of them and has no other button moves to the first free one of L2, R2, L3
  and R3.
- **Choosing cards in Browse:** hold one card, then tap the others to add them or take them away, until Done. Select All, the number
  chosen, and buttons for Suspend, Flag, Change Deck, Add Tags, Remove Tags, Set Due Date, Mark and Delete Notes stand where the
  editor is otherwise. Each is Anki's own action, so Undo works as before. Delete Notes asks first if it would also take cards you
  didn't choose, or more than 20 notes. It works in Cards and in Notes, on its side, on an iPad, and with a keyboard or a controller.
- **Undo** in the message after cards or notes are suspended, buried or deleted, in a review and in Browse. It takes back exactly
  that, also when the review ends with that card.
- **Remaining Time:** a finger that slides along a chart reads the value under it. Scrolling and a plain tap work as before.

### Changed

- **A deck's page** fits on one screen: To Review, Learning and New side by side as in the Today card, then Study Now, the time to
  finish, and Options, Custom Study and Description. The heat map comes last.
- **Deck list:** a name too long for its line takes two lines, in rows as high as before. Compact rows keep one line. The fold arrow
  answers over its whole row's height and out to the card's edge.
- **Remaining Time over the answer buttons** stands in columns where they fit, so that a number that changes doesn't move its
  neighbors there. The names are larger and easier to read on every bar color. They are no longer in capitals wherever the box is,
  also on its side, floating or stacked.
- **Remaining Time's dashboard:** 90 and 365 days are shown as weeks, each as an average per day; 30 days stay days, and Goal Met
  still counts days. Text is larger on every tab, the small buttons are easier to hit, and Days and Hours are added up in less time,
  with the same figures.
- **Sync:** at the start and on coming back, Kioku first asks in the background whether there is anything to sync. The sync window
  only appears if there is. When iOS has no connection there is no window and no warning, and the sync is made up for later. If you
  have just opened a review and answered nothing yet, the sync still comes first when AnkiWeb has something new, so you don't get
  cards you have already done on another device.
- **Speed:** the opening screen leaves as soon as the pages have drawn, about 0.4 seconds sooner. The code that a start needs is loaded
  from one file, which makes the app 17 MB larger and its download 6.6 MB. The heat map reads only new reviews.
- With a new text size, the line in the middle of the card stays where it is.
- With several cards chosen in Browse, Suspend and Mark, as buttons and in the ⋯ menu, and the Flag button go by all of them and not
  by the last one tapped.

### Fixed

- Browse stood still during a search, a sort or a change between Cards and Notes, up to about a second with a big collection.
- A card that was pinched larger left the next one zoomed, and swiping to grade stopped working.
- On a slow connection, the sync at the start could end in an error box.
- Late in the day the heat map could take tomorrow for today until the first figures were read.
- In larger text, Remaining Time's tables scrolled sideways and the first tab's name was cut.
- The heat map could stay one review off after an undo when a review had been synced from a device whose clock is ahead, and when
  cards were swapped between two decks.
- A second finger on the screen stopped the one that slides along the heat map's days.

## -137 (2026-12-31)

### Added

- **Heat map**, under the deck list and on a deck's page, built in where the add-on Review Heatmap was needed before. Every day has a
  square, stronger in color the more you reviewed, and the days ahead show the cards due. Tap a day, or slide along the days, to read
  its count, and Show Cards opens them in Browse. The arrows go to other years. The streak, the longest one, the daily average and
  the share of days learned stand below. The page of a deck you have finished for today stays without it.
- Settings › Decks › Heat Map has its color, a full year or six months, the days ahead, the figures, where it is shown, and decks
  to leave out.

### Changed

- The add-on **Review Heatmap** isn't loaded while the built-in heat map is on, and its settings are taken over once: color, span,
  decks left out, the figures and where it was shown. Its row in Tools › Add-ons says that it can be deleted. With both of the
  heat map's switches off, or All Changes off, it loads again at the next start, without the phone layout and the faster reading
  it had from Kioku Custom.
- The heat map counts in the background with the decks' counts, and reads only what is new since the last time.

### Fixed

- An error, "'AnkiQt' object is not callable", when the screen changed while an add-on's window was open that uses one of Qt's names
  for something of its own. Review Heatmap's settings window was one. The same error came with a tap on another tab in some of them,
  as the keyboard opened, or as a window's title changed, and Back didn't close one whose Close button has such a name.

## -136 (2026-12-31)

### Changed

- **Search Decks** is a magnifying glass beside the deck list's title. The field stands in the title's place only while you
  search, and the list stays where it is except in very large text. Results have the list's column names over their counts.
  At the largest text sizes they leave the counts out, so that the names can be read.
- **Due Only** stands beside it, larger, and is filled while it is on. The fill is your accent color, as dark as its white
  text needs.
- **Remaining Time's Speed tab:** each row has the time (or, sorted by Weakest, the retention) beside the name in larger text,
  and the other figures in a line below. Long questions show in full, up to about a hundred characters.
- Grey text on Remaining Time's light pages is darker, and the labels of the Today card are larger. On a dark deck
  list with a colored background and Background Strength at Soft, grey text is lighter.

### Fixed

- **Cards That Take the Most Time** showed the second line of a long question on top of the figures on an iPhone. The Next button
  of a finished deck, which was built the same way, is changed too.
- The dashboard's tabs could run under the gear in very large text. They scroll sideways instead.
- By Deck broke the names of nested decks in very large text.
- VoiceOver says how many decks a search has found. It said so only after the search was over.

## -135 (2026-12-31)

### Added

- **Search Decks**, over the deck list: finds a deck by words of its name or its parents, in any order and without regard to
  accents, also inside folded decks. Results show their counts, and a tap opens the deck.
- **Due Only**, beside the search field, hides the decks with nothing to do today and is remembered. Settings › Decks › Search and
  Due Only hides the line.
- **Next deck:** the page of a finished deck has a button for the next one with cards due, which goes straight to its first card,
  also with B on a controller. Settings › Decks › Next Deck When Finished turns it off.
- **Edit Previous Card:** the capsule after an answer has Edit beside Undo, and the review's ⋯ › Card has Edit Previous Card. Both
  open the answered card's note in Anki's Edit window. The grade stays, and Back returns to the card on the screen as it was; only
  a card of the same note is drawn again, with the new text.
- **Flags and Mark** in the menu of a held card: Anki's seven flags in one row, where a tap on the current one takes it off, and
  Mark Note or Unmark Note. With VoiceOver on, and where the screen is too low, the flags are a list.
- **Taps on the answer and swipes** can also be Red Flag, Mark Note, Edit Note, Bury Card, Replay Audio or Card Info, and swipes
  Show Answer. None is set until you choose it, except Swipe Right (see Changed).
- **Remaining Time:** the Speed tab shows Cards That Take the Most Time in the last 7, 30 or 90 days, ten or fifty of them, and
  what share of the study time they took. A tap opens a card in Browse, and Back returns to the dashboard as it was.
- **Backups in Settings › Sync and Backups:** when the last one was made and how large it is, in red with a short note when Kioku
  skipped the last automatic one for lack of memory or when there has been none for days although there were changes that AnkiWeb
  doesn't have either. Back Up Now makes one. A list of all of them shares one through iOS's share sheet or restores it in Anki's
  own way, with a question that says which changes will be lost.
- **Builds:** “Only build and test, publish nothing” in Run workflow, and a short result on the page of each run.

### Changed

- Coming back to the deck list, it opens where it was, with the deck just left in view. It starts at the top after a start of the
  app, for another profile and when Decks is tapped on the list itself.
- **A swipe to the right on the question shows the answer** while Swipe to Grade is on and nothing was chosen for Swipe Right. It
  went to the deck list before, so that a second swipe made a moment late left the review. A second swipe right behind the one
  that shows the answer grades nothing. A swipe from the left edge and the one on a deck's page still go back, and a choice made
  in Settings stays.
- The capsule after an answer stays while a finger is on it, and its buttons are 44 points high for the finger.
- Undo After Answering in Settings › Answer Bar is now Undo and Edit After Answering, and Edit Current in the menu of a held card
  is Edit Note.
- **Remaining Time:** Decks by Study Time is now By Deck. Subdecks are added up into their top decks, a tap opens a deck to its
  subdecks, and the list sorts by Time or by Weakest (lowest retention first, from 50 reviews on). It no longer stops at 12 decks,
  and a card studied in a filtered deck counts for its own deck.
- The dashboard's segmented controls have a larger touch area and tell VoiceOver which part is selected.
- The deck list beside the cards on an iPad follows Due Only and brings a newly opened deck into view.
- Back Up Every is with the backups in Start and Sync also when Settings isn't one list. It was in General.
- **Builds:** GitHub runs all of the tests on a new build before the stores are offered it, not seven of them. One that fails is
  tried with the build before as well, so that a real fault holds the update back and a hiccup of GitHub's machine doesn't.

### Fixed

- **Remaining Time's streak** counted days that held only Set Due Date, Forget or rescheduling. It counts days with an answer, so
  the number can be lower than before.
- RWKV Calibration no longer makes Review Heatmap read the whole review history again the next time it is shown.
- VoiceOver reads the current value of a row in the plain Settings when the value has changed since the page was made.
- Builds that were held back no longer push the last good ones out of the releases.

## -134 (2026-12-30)

### Changed

- **Remaining Time:** swiped off the screen from the bottom, its box leaves the arrow at the bottom as well, where the box's lower end
  was. Until now the arrow was level with the box's middle, as it still is for a box higher up. A tap on it puts the box back where it was.
- The arrow can be dragged down to the bottom on a screen of any height and stays there when the phone is turned.

### Fixed

- With the phone on its side, a box that is part of the answer bar can be flicked off the screen at either side, as it can upright.
- Pulled back in from the left edge within three seconds of being swiped off, the box stayed away.

## -133 (2026-12-30)

### Added

- **Updates through a store:** BariStore, SideStore, AltStore and LiveContainer can follow this project's source and offer each new
  build. [The install page](https://bsk498.github.io/Kioku-RWKV-bsk/) has a button for each.

### Changed

- Each build has a version of its own, such as 26.11.19133. Up to now all of them said 26.11, and BariStore goes by that number alone.
- With All Changes off, its switch is the first row of Tools › Preferences › Phone, so that it is easy to turn on again.
- **Game controllers** are taken as held upright in a new install. Where Kioku Custom is installed already, Controller
  With A at the Top stays as it is (Settings › Gestures › Gamepad).

## -132 (2026-12-29)

### Fixed

- The progress line of a filtered deck lost the first answer after Reset Session or a long break, and all of them once another deck had
  been looked into. This came with -131.
- On a computer, the open Session tab of the dashboard stayed one answer behind after a deck's last card.
- A graph that counts cards had quarters of a card on its axis when there were only one or two, as after a reset.
- **Adjusted to You** explained the column Right wrongly: it is how often the prediction was on the right side of 50%. A tap on its graph
  says Passed now, as the card does. The pale band is explained only when it is drawn.
- "1 cards", "1 days studied" and the like. The minus sign is the same everywhere. Today's time is written like the others (1h 05m).
- **Speed:** the red part is called Review, Again, as in the table: learning steps that were failed are under Learning.

### Changed

- New session is called **Reset Session** on the deck list's button, in Tools and in the settings, as on the dashboard.

## -131 (2026-12-29)

### Changed

- **Remaining Time…** in ⋯ and in ☰ › Review Settings opens the dashboard. The gear there opens the settings.
- **Reset is at the top:** Reset Session in the dashboard's Session tab, one Reset for all of the RWKV tab, one in the header of Past
  Sessions, and Reset Session… as the second row of the settings. Show All brings back what a chart's Reset has left out.
- **Save Data** (Settings › Remaining Time › Data, on). Off, no new predictions and no new sessions are kept for the dashboard, and the
  Predicted field learns nothing new. What is there stays, and Anki's review history isn't affected.
- **The dashboard is laid out anew:** larger graphs with round figures on their axes, fewer and plainer words, tables that fit the
  phone, and two cards in a row with the phone on its side. A tapped column or point is marked and says its figures. Accuracy is a third
  shorter, and your past sessions are its first graph.
- **The dashboard follows each answer** also while it stands beside the review on a computer, and a setting changed over it shows at once.
- **The number that stood still** on the Accuracy tab: it was the newest 15% of the 60,000 answers the time model learns from, held back
  to test it before it learns from them too, so it can't grow. Accuracy says now how many answers it learned from, and of how many.
- **RWKV › Calibration** is a page of Settings now: what you remembered at each R as a graph and a table, for the last 7, 30 or 90 days,
  a year or all reviews. Today's answers are in it at once. Kioku's own window is still the last row of RWKV, now named Files and Comparison.

### Fixed

- A session in which nothing was answered never ended by itself: the next morning began with ten hours elapsed.
- An answer undone on the deck list stayed in the session if another deck was opened next, and its prediction in the log.
- The streak was wrong after a sync brought reviews of other days. A filtered deck's progress line had only the cards that failed.
- The bar didn't take RWKV's new counts if the card had been turned by then, nor began anew when the app came back after a long break.
- Remaining Time learns each day, also when the app is never closed. It did so only as the app started.
- **Choose Deck** opens at the deck in use. With many decks it opened far from it. It takes a fifth less work to open, too.
- While the iPhone's own text field is up (Set Due Date…, a deck's name), a controller's buttons answered the card behind it.
- In a menu longer than the screen, the row chosen with a controller wasn't lit, nor scrolled to.
- The turn to dark or light at sunset or sunrise waits for the next card. If the review was left instead, it never came.
- A deck's menu, or a row slid aside, stayed where it was when the phone was turned.
- Settings: Theme, the slider and the colors follow each other. The timer's place follows the bars' style. The search finds the list's own
  rows and the slider.
- Anki's message boxes stayed in memory after they were answered. A backup that fell due in a review was put off to a later one.

## -130 (2026-12-29)

### Changed

- **Deck list:** a subdeck dragged to the top of the list moves out to the main list. "Move to the Main List" shows there while a
  subdeck is carried, and everything above it counts too. Anki keeps decks in the order of their names, so that is where it lands.
- **Undo on a game controller** works on every screen and for settings too. It takes back the newest change, be it a card, a deck or a
  switch in Settings, and says which. What is typed in a field goes first. The button is the one it has while studying (L1); Previous
  Item, which was there, is on L2. Saved buttons are changed once, and only where the button was free or had Previous Item;
  General › Gamepad › Controls… changes them.
- **Deck list colors** are deeper, in light and dark. Settings › Appearance › Decks › Background Strength has Soft (as before), Medium
  (the new default) and Deep.
- **Opening screen:** dark at any time of day. Settings › Appearance › Light and Dark › Dark Opening Screen turns that off. The first
  moment, which iOS shows before the app runs, is black in either case.
- **Full Screen** is gone from ☰ › View and Browse › View, with its swipe on every page.
- **Speed:** the app starts with less work, and the opening screen goes as soon as the deck list is drawn. The list no longer moves
  down for the Today card as it opens. Settings' pages, Anki's windows, Choose Deck and long menus open with less
  work, and so do Remaining Time's figures. In a review the answer bar is drawn anew only when something on it changes.

### Fixed

- Changing the timebox's length in Settings emptied Anki's list of what can be undone.
- The page of a finished deck has the deck list's background, and its text and links are easier to read on it.
- A deck's page showed the rough estimate of the remaining time until it was opened again, when RWKV's ranking came later.
- Remaining Time learned how well RWKV's R fits you only from sittings of 20 cards and more. Shorter ones add up now.
- A deck carried over the list as a sync redraws it is let go of. Its card stayed on the screen until the next touch.

## -129 (2026-12-29)

### Changed

- **Game controllers held with A at the top:** the D-pad and the sticks go by the hand. → on the controller is at the top then, so it is
  up: it scrolls the card up while studying, and moves up in lists and menus. ← is down, ↑ is left and ↓ is right. -128 had ↑ and ↓
  scroll, a quarter turn off. The other buttons stay, and so does what is saved in Controls…, but for scrolling that was put on ← and →: it
  goes to ↑ and ↓, which are those two in the hand. For a controller held upright, switch it off in Settings › Gestures › Gamepad.

## -128 (2026-12-28)

### Changed

- **Game controllers:** while studying, D-pad ↑ and ↓ scroll the card, and ← and → no longer do. Another job of ↑ or ↓ moves to the one
  that is freed; where that has a job of its own too, both stay as they are. Saved buttons are changed once; General › Gamepad ›
  Controls… › Studying shows and changes them.

### Fixed

- **Browse:** the sidebar was blank for a moment the first time it opened. Its page is drawn before that now. Opened sooner than
  that, the sidebar has Anki's own list, with the same rows, until it is.
- **Questions with long button names:** "Build State + Calibration Data" and "Build Deck Now in FSRS Order", which RWKV asks about, ran
  over the button's ends at Text Size 100 % and more. A name that doesn't fit is written a little smaller.
- **RWKV's drop-down:** its figures were cut when the line above them grew to two, as while RWKV gets ready.
- **Remaining Time:** with the phone on its side, "Show all" over a chart was on two lines, and "Sessions and Reminders" was cut short.

## -127 (2026-12-28)

The code behind the app, laid out anew: twelve packages with one subject to a module, one list that says in which order things
start, and a guide for whoever works on it next (docs/ARCHITECTURE.md). What the app does, its settings and their wording are
as they were. RWKV is untouched. About 60 faults were found on the way.

### Changed

- **Kioku Patch** is gone, with the copies of code it needed. It was for app versions -100 to -112.
- **Next card's pictures** are loaded ahead only when the next card is known, which with RWKV-Instant takes "Precompute next card
  before this card answer". Otherwise RWKV picks it after the grade, and pictures were loaded for a card that might not come.
- **Sync window:** it works out its size when something in it changes, not twelve times a second.
- **Remaining Time:** the Session and Predictions tabs read the history in the background.
- **Less work** at a return to the deck list, at Dark Mode, for the battery group while it is hidden, and for each row of Browse.

### Fixed

- **Closed by itself:** Kioku ended when light turned dark with the gamepad's Controls window open.
- **Reviews:** the answer bar's progress line and the card's timer began anew when the bar was drawn again. Due counts moved to the
  top bar showed "…" until the next card. Keep Screen On, switched on and off in a review, left While Reviewing working from old
  information. A finger held on another add-on's panel opened Kioku's menu. Messages could cover the Undo capsule.
- **Decks:** "Pull to Sync" stayed, and a deck's sheet stayed out of place, when iOS took the touch away. Deck covers changed size with
  Compact or Roomy rows. The top bar brightened under an open sheet. The bar of buttons on a deck's page could stay empty.
- **Top bar:** a second change of Dark Mode within 2.5 seconds jumped. The clock kept its format when the phone changed to 24 hours. The
  strip behind the clock lost its dimming under a sheet, and the time its color each minute.
- **Remaining Time:** undoing a bury or a note edit took the last answer off the session, and undoing two answers left both in it.
  Resetting the calibration chart hid two other parts. 24-Hour Time didn't reach the dashboard. After a change of profile a deck could
  be estimated from the other profile's.
- **Settings:** switching Redesigned Parts, All Changes, Reset All or VoiceOver Labels reaches the pages and bars already drawn.
  Animations off also stops the slide between pages of Settings. The General page opens when an update moved a field of the sync server.
- **Windows:** an add-on's Config lost Save's keyboard shortcut and the text of the field still being typed in. Colors of the theme before
  stayed on greyed-out add-ons, small cards and some symbols. A menu opened a second time stood lower and further right.
- **VoiceOver:** the switches on Anki's own pages have names.
- **Turning the phone:** after some time Kioku could stop noticing it until its next start, so the space under the bar, the battery group
  and the dimming behind an alert stayed as they were for the other way round.
- **Files and backups:** a deck opened from another app while one was being imported was never imported. The hours between backups
  carried over to another profile.

## -126 (2026-12-28)

A review of the whole app: about 30 faults fixed, about 430 lines of code fewer. RWKV is untouched.

### Fixed

- **Reviews:** holding a card already graded or buried could open its menu. Swipe to Grade kept the old button colors after a change. Switching
  Card Audio with an answer showing took the card's styling, flag and mark away. Pictures with an apostrophe in their name weren't loaded ahead.
- **Sync:** leaving Kioku during a sync took away its time in the background after about 10 seconds, so iOS could cut it off.
- **Text Size:** Decks didn't reach the page of a finished deck.
- **Light to Dark:** a flash behind the clock as the shade passed the middle. Follow Sunrise and Sunset did nothing for hours when switched off
  and on after Dark Mode by hand. Two quick shades across the middle could leave the app dark.
- **Top bar:** the CPU figure turned into a dash with Refresh at 30 seconds. The drop-down's Heat was always a dash. The 3-minute graphs opened
  empty at 30 seconds. After an error the cellular type was tried, and logged, at every update.
- **Settings:** Space Under the Bar changed the other bar style. A choice that wasn't taken stayed on the screen. With the redesigned Settings
  off, Reset All and the bar's sizes failed. Rows of the sync server stayed open under a switch that was off.
- **Remaining Time:** a card left open over a long break lost its time and prediction. A box dropped freely in portrait jumped to the middle in
  landscape, and Same as Portrait kept the old height. The Accuracy tab could stay on "Training…". Reset All brought a deleted add-on back.
- **Menus and windows:** switching Menus and Alerts, or Windows, now reaches the menus and windows already there. An alert takes the new theme's
  colors. A closed editor no longer stays in memory. A progress window always has a Cancel.
- **VoiceOver:** Custom Study and Fields say which choice is selected now, not the first one.

### Changed

- Less work before a card: the names of the next cards' pictures are worked out in the background.
- Helpers written out in up to eleven files are one each, and settings, styles, scripts and code that nothing used are gone.

## -125 (2026-12-27)

### Changed

- **Deck list:** the deck last opened is no longer shaded all the time. A row is shaded while it is pressed.

### Fixed

- The thin line above a deck could go after a tap on its ⋯ or its arrow.

## -124 (2026-12-27)

### Changed

- **Statistics:** the page has the whole screen. The deck is one row along the bottom, Save PDF is the share button at the top right, and Back
  closes. On a phone the deck and the buttons took the lower half of the screen, with the deck's name in the middle of it.
- **Card preview in Browse:** Replay Audio, Back Side Only, ‹ and › are one low row along the bottom. They stood on top of each other. An
  add-on's own buttons are behind ⋯ in that row.
- **Card Types:** Add Field, Flip and Save are one row too, and with the phone upright the preview is under the template, both as wide as the
  screen. They were side by side, with half the screen each. Add Field's own OK is along the bottom.
- **Card Info:** no Close button under the page (Back closes).
- **Tab bar:** Decks is no longer highlighted all the time on the deck list. A tab is while it is pressed.
- **Settings open:** a change of theme, or a step of the Light to Dark slider, no longer styles about 190 widgets that nobody sees. On a computer a
  theme change took 81 ms instead of 132, a step of the slider 3.5 instead of 32.
- **Browse** opens a little faster (10 to 15 ms of 80 to 90 on a computer): it was styled twice.
- **Remaining Time:** every 50th answer no longer holds up the next card (25 to 55 ms on a computer). The predictions kept are written once the card
  is up. The Accuracy tab is ready in about a third of the time, with the same numbers, and the RWKV tab opens faster.
- **Memory clean-up:** one that fell due while Kioku was away waits until it is left again. It ran just as Kioku came back (59 ms on an iPhone).
- Less work for the deck list's rows when one of them changes, and for Review Heatmap's check on a deck's page.
- Removed: about 85 lines that asked iOS for its status bar's data. It never gave any on the iPhone this is made for.

### Fixed

- An error window ("wrapped C/C++ object of type QListWidget has been deleted") as a window with a list closed: the deck and note type choosers,
  Fields, Note Types. Anything else of the kit's that comes a moment too late for a window is only logged now.

## -123 (2026-12-27)

A look through the whole kit for bugs and wasted time. RWKV's scoring, its order and its options are as they were.

### Changed

- **Browse opens at once.** Its first search runs in the background, and the cards follow when they are found. It used to stand still for 0.8 to
  1.5 seconds on an iPhone before the window came.
- **The opening screen** leaves as soon as the decks are there, no longer after two seconds at the least. The box of a sync at the start waits
  for it instead of ending it.
- **Battery:** no timer every five seconds while studying to make Settings' page ahead. It is made once the review is over.
- **Browse on its side** stays a list on a phone when several cards are chosen or none are found. It turned into the wide table then.

### Fixed

- **Studying:** the count beside the review limit held up every fifth card, and most cards after an undo, for 60 to 80 ms.
- **Browse opened for a card** (from a review): the list goes to that card. It was about 15 rows further down.
- **Delete in Browse** did nothing, and said nothing, after a search or after a tap on Sort or a column's name.
- After all the cards in the list were deleted, its head still said how many were selected.
- **Battery Use** counted the hours Kioku was closed, so it read far too low, and it stood still after a charge meanwhile. Its graph too.
- **Opening screen:** it shows Anki's icon when that is the one chosen.
- **Add-ons:** a switch no longer sends the list back to its top. Restore Defaults works with the settings shown as a form; it changed nothing
  there, or put the old values back with the next change.
- With Profiling on, the answer buttons were made twice for each card, and the log said they never came with the answer.

## -122 (2026-12-27)

### Added

- **Top bar pill:** up to three figures, any of nine in any order (Phone › Live Usage › First, Second and Third Figure, or tap the pill, then
  Settings). A pair chosen before is two figures now. When there isn't enough room, the text gets smaller first, then the third figure goes.
- **AM and PM** on the clock in the top bar when sideways, on a phone with a 12-hour clock. Top Bar › Status in Landscape › AM/PM turns it off.
- **Game controllers:** while studying, D-pad ← scrolls the card down and → scrolls it up, next to ↓ and ↑. Saved buttons get them once;
  Advanced › Gamepad › Controls… › Studying shows and changes them. Scroll up and Scroll down now come right after the answers there.

### Fixed

- **The editor keeps the screen's width** (Add, Edit and Browse): iOS can no longer zoom it in as the cursor goes into a field.
- In the editor, a long tag ends in "…" with its bin on the screen, and a table wider than its field moves inside the field.
- **Lists in the review ⋯ menu** (Note, Card, Audio) open in the corner ⋯ is in. The same goes for the lists of a deck's menu.
- **D-pads that did nothing:** with some controllers iOS may send the D-pad only as presses without a key, which the kit dropped. They count now.
- ☰ › Edit › More while studying: its second opening raised an error, and ⋯ after it took More away until the next start.
- With an icon add-on, the top bar's text was made smaller although there was room between the icons.

## -121 (2026-12-27)

### Added

- **Columns in Browse:** each column's name is over the list and its values are under it. A tap on a name sorts by it, another one turns the
  order round. The column the list is sorted by is always shown and stands out, also when it isn't one of the chosen columns.
- **Choosing columns:** hold a column's name, or use Columns in ⋯ or Sort. Columns that don't fit move sideways; the first one stays.
- **Sidebar in Browse:** it opens as wide as it was left, with a width each for upright and sideways.
- **Select All** is at the top of ⋯ in Browse, as well as in Edit.

### Changed

- **Menus** are narrower throughout. In the review ⋯ menu the Text Size row shows an arrow round for Reset instead of the word.
- **The editor in Browse** has room under the tags, so a short note scrolls too. Another note begins at its top.
- A new sort order starts at the top of the list.

### Fixed

- In Browse, a card added to the selection by a hold stays selected when the finger moves a little afterwards.
- Field names no longer show through the editor's toolbar and its menus as the fields scroll.
- The order in Browse is kept when the list becomes a table, as on a wide screen. It went back to the one Browse was opened with.
- The number of cards in Browse and Sort are as large as Text Size says; they were scaled twice.

## -120 (2026-12-26)

### Fixed

- **Typing in Browse:** the editor fills the room above the keyboard and stays there. It could be moved to the top of the screen, or past
  it, with no way to bring it back. The divider returns to its place when the keyboard goes.
- **Tags in Browse** no longer lag behind the divider: they come after the last field and scroll with the fields.

## -119 (2026-12-26)

### Added

- **Today's studying in the top bar's pill:** Cards Done Today, % Correct Today, Minutes Studied Today, Cards and % Correct Today. Counted
  as in Anki's Stats, over all decks.

## -118 (2026-12-26)

### Added

- **‹ and › in the editor's toolbar** (Add, Edit, Browse) move the cursor one character, also in the HTML view. Held, they go on.
- **More for the top bar's pill:** Battery Level, Battery Time Left, Battery Level and Use, Memory, CPU and Memory, Heat.

### Changed

- Menus are narrower: up to 56 points less where the rows are short.
- ⋯ in the answer bar answers taps in a wider area.

## -117 (2026-12-26)

### Fixed

- **The cursor no longer jumps to the end of the field while you edit in Browse.** It did each time the note was saved, about half a
  second after a change, and what was typed next went there.

## -116 (2026-12-25)

### Changed

- **A game controller's A and B have changed places outside a review.** On the deck list, in menus and in windows, B selects and A goes
  back. The buttons while studying are as before. Advanced › Gamepad › Controls… › Elsewhere shows and changes them.

## -115 (2026-12-25)

### Fixed

- **Sync's symbol turns in place when the tab bar is small.** With the bar scrolled small, without the names, the symbol also swung in a
  circle around a point above it.

## -114 (2026-12-25)

A review of the whole kit for wasted work, for what stays stuck after something goes wrong, and for code nothing uses. The times are from a
Linux computer, not from the phone.

### Fixed

- **Browse is freed when it closes.** Every Browse window ever opened stayed in memory, 3 to 7 MB each.
- **A sync is no longer skipped when you leave Kioku while it is busy.** The reviews of that session went up only the next time. Kioku now
  looks again 10 s after you leave.
- **Turning the phone in a review no longer upsets the answer bar.** Two scripts on the card's page used the same name. After a turn, cards
  with pictures or equations got their answer bar later than before, and Remaining Time's box could jump.

### Faster

- **Remaining Time.** The estimate is put together once a card instead of three or four times, and gives the same number. With 1,500 reviews
  due it takes 1.2 ms a card (was 3.1), with 6,000 due 3.4 ms (was 10.2). The cards' histories are read ahead on another thread. Three
  cards in four used to wait for that. For a moment after a review begins, the estimate can differ slightly until they are read.
- **Remaining Time's session** is saved every tenth answer and whenever you leave the review or Kioku, not after each answer. A crash can
  lose the times of up to nine answers in its charts. It never loses reviews.
- **Remaining Time learns from the review log 8 s after the start**, or after the review you began meanwhile, instead of with the first
  screen. Until then it goes by what it learned the last time.
- **A search in Browse after Select All** takes 0.1 to 0.2 s with 40,000 cards, was 0.5 s.
- **Review Heatmap on a deck's page** looks up only the new reviews, not every card of the deck.
- **Settings opened right after the start** no longer builds all its pages and throws them away.
- **The Hours chart** leaves out a read it didn't use.

### Removed

- Code that nothing used, and four checks for functions of Anki that the kit doesn't use. A change to one of those could have held back an
  app update for nothing.

## -113 (2026-12-25)

Also as an add-on, `Kioku_Patch-113.ankiaddon`, for -100 to -112 (it includes the fixes of -103 to -112).

### Changed

- **Turning the phone shows Remaining Time's box in its place at once.** Up to -112 it was drawn 69 px in from the side, stood there for
  0.7 s, and then went to the edge. iOS says which side the Dynamic Island is on only once its own turn is over, and the box waited for
  that. The box now asks iOS as the turn begins, stays out of sight while anything about its place still changes, and fades in where it
  belongs. The tab of a box swiped off the screen does the same.
- **The rest of the screen turns in one piece too.** The page's color lies over it from the start of the turn until every page has its new
  layout and holds still, then fades out. On a computer that takes 0.09 to 0.14 s, and it never lasts longer than 0.65 s.
- **The clock and battery in the top bar turn with the phone.** They came or went 0.35 s after it.
- **A review comes in as one.** The first card, the ⋯ button, Remaining Time's box and the answer bar fade in together, on the color of the
  last card you saw. Up to -112 an empty bar came first, then an empty page in another gray, then the card, then the box. The next cards
  come without a fade, as before.
- **A screen you leave fades out as the next one loads.** What is at its foot stays where it is. Remaining Time's box used to drop to the
  bottom of the screen as the answer bar closed.
- **Windows come and go softly.** What Statistics, Deck Options and the editor show fades in when it is ready, and a window fades out as it
  closes.
- Settings › Appearance › Animations turns all of this off, but for the box's place. Reduce Motion in iOS leaves out the fades in the pages.

### Checked

- The code added since -100 was timed against -97 and -112. A deck, a review, an answer, a grade and the way back take the same time in
  all three, and with the app standing still none of it runs.

## -112 (2026-12-25)

Also as an add-on, `Kioku_Patch-112.ankiaddon`, for -100 to -111 (it includes the fixes of -103 to -111).

### Changed

- **Browse in portrait has the card on top and the list under it.** The search field stays above both. The keyboard now comes up over the
  list instead of the field you type in. When you choose several cards, the list stays where it is, and the card's place says how many are
  chosen. Up to -111 the list grew over the editor. The bar between the two still moves, and Browse remembers where you left it. In
  landscape and on an iPad nothing changes. Settings › Cards and Review › Actions › Card on Top in Browse turns it off.
- **The sidebar's button is on the left of Browse's title bar**, beside Back, where the sidebar comes out. Back's own area ends before it.
- **The sidebar's rows are closer together.** A row is 28 points high instead of 40 at the default Text Size, and deeper rows start less
  far to the right, so more of a long name fits.
- **The sidebar moves sideways only when you mean it.** A slanted swipe scrolls up and down and nothing else. A level one moves the rows as
  far as the longest name in sight needs. When every name fits, nothing moves, and the rows go back by themselves once nothing in sight
  needs the room.
- **The line about today on the deck list is in a box** of the same color and width as the others, with round ends.

## -111 (2026-12-24)

Also as an add-on, `Kioku_Patch-111.ankiaddon`, for -100 to -110 (it includes the fixes of -103 to -110).

### Changed

- **Browse's sidebar opens at once and is scrolled by iOS.** Up to -110 each opening made a row for every tag and deck again, laid the
  cards and the editor out for the strip beside it, and each step of a longer swipe drew all rows in sight once more. The tree is made once
  now, a moment after Browse opens, and again only after a change. A row's own rows are made when it opens. What you see is a web page, as
  in Settings, so Kioku has nothing to do while it scrolls. With 25,600 tags on a computer, opening it takes about 10 ms of Kioku's time
  instead of 100, and it is drawn after 10 ms instead of 215 to 240.
- **The sidebar looks like the rest of Browse.** It has an iPhone search field, and what you type shows the matching rows only, under the
  ones they are in. Up to -110 all rows stayed and the matching ones were highlighted. A held row opens Anki's menu for it, and Rename
  asks in an iPhone prompt. The Select tool shows Anki's own list, for several rows at once.
- Settings › General › Redesigned Parts › Fast Sidebar in Browse turns it off. An iPad keeps Anki's list, where cards are dragged onto decks.

### Fixed

- **The cards studied today are back on the deck list**, right under the decks ("Studied 312 cards in 31 minutes today"). The kit had
  hidden Anki's line since -46, when the counts at the top came.

## -110 (2026-12-24)

Also as an add-on, `Kioku_Patch-110.ankiaddon`, for -100 to -109 (it includes the fixes of -103 to -109).

### Fixed

- **The answer bar stayed on the deck list after a review** (since -108). Pages pass behind the bars there since -108, and the kit took a
  closed bar's size from iOS, which keeps the last one. It asks Qt now, so the bar goes away as the review ends.
- **☰ on the deck list in portrait**. This looks like the cause of the dead ☰ of -88 and -104 as well: from the start until the
  first review, the closed answer bar's page lay over ☰, see-through, and took its taps. Found on a computer with iOS's own sizes and
  not yet confirmed on the phone. Kioku still presses the button if a tap is lost all the same, and says so in kioku.log.

### Changed

- **Notification Center and Control Center** open with one swipe again on the deck screens. -109 had asked iOS for a second one there,
  as a try against the dead ☰. In reviews and in landscape it stays as it was (Settings › Gestures › Kioku First at the Screen Edges).

## -109 (2026-12-24)

From a review of -100 to -108. Also as an add-on, `Kioku_Patch-109.ankiaddon`, for -100 to -108 (it includes the fixes of -103 to
-108).

### Added

- **A swipe from the left edge on the deck list opens ☰'s menu**, so Settings can be reached if ☰ doesn't answer. It did nothing
  there before. Settings › Gestures › Swipe From the Edge to Go Back turns it off with the other edge swipes.

### Changed

- **☰ in portrait while decks pass behind the top bar**. It always answered in reviews and in landscape, where iOS lets
  Kioku's touches go first at the edges of the screen, so the deck screens now ask for that too, at the top edge. Notification
  Center and Control Center then need a second swipe there. If a tap is lost all the same, iOS's swipes are as usual again until the
  next start and Kioku presses the button, as in -108. kioku.log now says whether taps reach the bar, and what stands in the way if not.

### Fixed

- **Kioku could close by itself as a window closed** (since -106): Browse, or any window with a drop-down menu or column headers.
  Python's memory cleaning could take away a function that Qt still called. Four more places with the same flaw are fixed.
- **Lists: the touch after the one that stopped them did nothing** (since -108) if it came at once and on the same spot. The next
  swipe scrolls now, and the next tap selects.
- A tap between two buttons of the top bar no longer counts as one that was lost.

## -108 (2026-12-24)

Also as an add-on, `Kioku_Patch-108.ankiaddon`, for -100 to -107 (it includes the fixes of -103 to -107).

### Changed

- **Decks pass behind the top bar in portrait**, as they do behind the bottom one, and so does a deck's own page. ☰ took no
  taps there in earlier tries (-88, -104), and what takes them is still not known. So Kioku now watches the taps on that bar itself:
  if the bar doesn't answer one, Kioku presses the button, and notes in kioku.log what was in the way. Without that watch, or when
  touches keep getting lost, the decks end at the bar as before.

### Fixed

- **Browse: lists coast evenly**, cards and sidebar, and the app's other lists. They moved by a timer of their own, 62.5 times a
  second and out of step with the screen, so some frames showed two steps and others none. Now each frame shows one, with the
  iPhone's own slowing down. With the new app file, an iPhone with a 120 Hz screen gets all of its frames; with the add-on, 60.

## -107 (2026-12-24)

From a recording of a review in portrait. Also as an add-on, `Kioku_Patch-107.ankiaddon`, for -100 to -106 (it includes the
fixes of -103 to -106).

### Fixed

- **Cards pass behind the top bar in portrait**, as they do behind the bottom one. They ended at the bar's upper edge and went
  pale in a band below it: the page's reach and the fade meant for the clock were both 59 points too low. The text now runs on behind
  the bar and shows above it, thinning out toward the clock so that the time and battery stay readable. Nothing fades below the bar.

## -106 (2026-12-24)

Also as an add-on, `Kioku_Patch-106.ankiaddon`, for -100 to -105 (it includes the fixes of -103 to -105).

### Added

- **Kioku's own add-on files install as you open them** with Kioku (Kioku Patch, Remaining Time), and Kioku says to close and
  open it again. Add-ons from anybody else keep Anki's question.

### Fixed

- **Browse: swiping selects nothing**, in the list of cards and in the sidebar: not a slow swipe, not a second one right
  after the first, and not a touch on a list that is still moving, which only stops it. The same holds for the app's other lists.
- **Browse's sidebar scrolls faster**: only the rows that come into sight are drawn, 0.3 ms a step instead of 4.1 ms here.
- **A file that starts Kioku** was lost. It is opened once your decks are there. This one needs the new app file.

## -105 (2026-12-24)

Also as an add-on, `Kioku_Patch-105.ankiaddon`, for -100 to -104 (it includes -103's and -104's fixes).

### Fixed

- **☰ was dead on the main screen in portrait** with -104 or its patch. While pages pass behind the capsules, that button takes no
  taps there, even with the top bar in its usual place. Up to -103 a safety check that misjudged hid this by turning the feature
  off after each start. The main screen and a deck's page are now laid out in portrait as with Pages Behind the Capsules off;
  cards still pass behind both bars in reviews, and everything does in landscape.
- The safety check counts a tap on a plain view inside a bar's page as the bar's, which it is.

## -104 (2026-12-24)

From the phone's logs of -101. Also as an add-on, `Kioku_Patch-104.ankiaddon`, for -100 to -103 (it includes -103's fix).

### Fixed

- **Pages Behind the Capsules** turned itself off for the whole session when Kioku synced at the start: a safety check asked
  where taps on the top bar go while the sync box was up. It waits for other windows to close now, and it no longer judges the top
  bar on the main screen, where that bar is in its usual place.
- **Browse** caused two errors in the kit each time its editor was given a note, because it uses Anki's new editor. They were
  caught, so nothing was lost.
- **Back to the deck list** after the first review of a session took 1.0 s, 0.5 s of it a second reading of the review history to
  check the kept one. The check runs once per build now, not at every start.

### Removed

- The reading of the screen's corner radius, which always failed on the phone. The capsules keep the shape they have had there.

## -103 (2026-12-24)

Also as a small add-on, `Kioku_Patch-103.ankiaddon`, for -100 to -102.

### Fixed

- **The area behind the clock** could stay in the deck list's near white over a gray card. It is a view of iOS's own now, in the
  color the card on screen reports. Not reproduced away from the phone, so still to be confirmed there.

## -102 (2026-12-24)

Also as an add-on file, `Remaining_Time_RWKV-102.ankiaddon`, for -100 and -101: the fix is all in the add-on.

### Fixed

- **Remaining Time's arrow** stood in line with the ends of the bars, 40 px from the edge in landscape and 12 px in portrait. It
  is at the very edge of the screen now, left and right. Level with the Dynamic Island it goes just above or below it, and it
  stays out of the screen's round corners.

## -101 (2026-12-24)

### Changed

- **RWKV's graph** shows the last 30 reviews. It counts up to 30 as the day begins and stays on the newest 30 from there. It
  showed as many as fitted its width before, which was 26 in the drop-down.

### Fixed

- **The heatmap's box** was plain white in light mode, beside a deck list in light gray. Both have the same color now.

## -100 (2026-12-24)

### New

- **Remaining Time goes off the screen.** Swipe its box over the left or right edge and a small tab with an arrow stays there,
  as with picture in picture. A tap on the arrow brings the box back to its place, and a drag moves the tab up or down. It
  stays away on the next cards and after a restart. The switch is Settings › Remaining Time › Position › Swipe Off Screen.
- **Browse's sidebar scrolls sideways**, so long decks and tags can be read to their end.

### Changed

- **Browse opens without the keyboard.** The search field takes it with a tap, and so does renaming a deck or tag.

### Fixed

- **The buttons on AnKing's cards** (Lecture Notes, First Aid, Sketchy and the others) had their text below the middle and
  corners that were only slightly rounded. The text is centered and the ends are round, as on a computer. The note types are
  not touched.

## -99 (2026-12-24)

### New

- **The previews in Settings fold away.** The picture over a page (Appearance, Answer Bar, its Sizes, and Remaining Time) has
  an arrow under it. A tap, or a drag, folds the picture up to that arrow and brings it back. It stays over the page while the
  page scrolls, so it works from anywhere on it, and every page keeps it as it was left. A folded picture isn't drawn. The
  Live Preview switch in Appearance is gone, as the arrow does the same.
- **Remaining Time comes with the app.** There is no add-on file to install any more. Kioku puts the version it brings in
  place at the start, when there is none or an older one, and leaves its sessions, its settings and its switch in Add-ons as
  they are. Switched off or deleted there, it stays so, and Settings › Remaining Time turns it on again.

### Changed

- **Review Heatmap** stands in a rounded card like the deck list's, in light and dark. Its empty days, the names of the months
  and its buttons have more contrast, and the buttons are as large as a finger needs.
- **Names** use the room there is. The one in the top bar was cut short with free space on both sides. In the deck list the New
  column was as wide as its title, and is now as wide as its numbers.

### Fixed

- **A white line under the top bar** in a review, most of all with the phone on its side.
- **A thin line** across the top of Due, Learning and New.

## -98 (2026-12-24)

### Fixed

- **Settings could open blank**, with every page empty until Kioku was started again (since -94). It happened when Settings had
  been open once and then a sync, a change of theme or a changed setting came before it was opened again.
- **Remaining Time's top bar** was cut off. Two of its six sections lay out of sight behind the gear. All of them and the gear
  now fit the screen's width, upright and sideways, and the page goes down to the screen's edge. The table under RWKV shows
  all five of its figures. Needs the add-on that comes with this build.
- **A media sync** hid the turning symbol under the number of files. The two now stand side by side in Sync's place, in the
  bar's own color, and the number has no arrow.

### New

- **A live graph of RWKV** in its drop-down (tap RWKV in the top bar). Each of the last reviews is a dot, as high as RWKV
  expected you to remember the card, and a card you forgot is a red ring. It follows each answer. Nothing in the
  drop-down waits for RWKV any more.
- **RWKV's page in Settings** is the phone layout's own. It shows how RWKV is, today's graph, the last 30 days (what RWKV
  predicted beside what you remembered) and Processor Cores, which was under General. It opens at once. Kioku's own RWKV
  window, which reads the whole review history each time, is its last row, Calibration and Files.
- **The profile's name**, small, in the middle of the top bar on the deck screens. It makes room when a page's title scrolls up
  there. Settings › Top Bar › Profile Name turns it off.

### Changed

- **Battery use** in the top bar and in Live Usage is the number alone, without "~".
- **The graphs in the usage drop-down** take 56 points each with their titles, down from 72.

## -97 (2026-12-24)

What runs behind the screens is mostly new; the screens look and work as they did. Work that nobody saw is gone, and a
screen no longer waits for what it can fill in later. Measured with Anki's whole main window on a computer, 40,000 cards
in some 370 decks, from the tap to the screen in ms, -96 → -97:

| | with work like RWKV's beside it | with nothing beside it |
|---|---|---|
| the deck list → a deck | 346 → 62 | 66 → 50 |
| a deck → the deck list | 286 → 76 | 86 → 92 |
| a review → the deck list | 363 → 114 | 121 → 96 |
| a review → the deck's page | 386 → 84 | 63 → 56 |
| Study Now → the first card | 233 → 199 | 107 → 70 |
| Show Answer | 53 → 17 | 22 → 21 |
| a grade → the next card | 145 → 112 | 32 → 32 |

The app's own work for opening a deck, the first card, an answer and the next card is less than half of what it was.

### Changed

- **The deck list and a deck's page are there at the tap**, from what Kioku knows already: the last counts, less what was
  studied since. Anki's own drawing follows, and only what differs is put in, so the page doesn't blink and the list stays
  where it was scrolled to. Up to -96 both waited until Anki had counted every deck.
- **A review opens in one step.** The answer bar comes whole, with its button and counts, at its final height. It used to
  open in two steps with the card already there, and each moved the card. The first review after a start, or after coming back
  to Kioku, opens sooner too: a deck's page gets the review's script ready before the tap.
- **Flipping and grading.** The answer bar changes with the card, no longer two or three frames after it. Show Answer no longer
  waits while RWKV sorts the queue. Each page gets one script per step, where the next card took thirteen. A graded card is
  saved without a progress window being made first.
- **Statistics, Deck Options, Card Info, Add, Browse and Settings** run in a web process that is already up. Each used to
  start one of its own, with nothing in its cache, and to keep it for up to a quarter of an hour after closing. Opened a second
  time: Statistics 333 → 134 ms, Deck Options 786 → 415, Card Info 465 → 121, the editor in Browse 618 → 243.
- **Add, Edit and Browse:** once an editor has been open, the next one's page is loaded ahead, empty, and kept for ten minutes.
  A note that was only opened isn't saved any more; Anki saved it once for each of its fields.
- **Start:** about a fifth less work. What only a window you haven't opened needs is loaded when you open it, and the short
  pause about four seconds after a start is gone.
- **Settings** is read from small lists. Behind the page that came with -94 there were still about 1,300 widgets nobody saw.
- **After a sync, an undo, a change of theme, a turn of the phone or a review**, only what changed is drawn or saved again.
- **Between Kioku and iOS**, each call, script and page costs less, and nothing is drawn any more under the pages, where
  it couldn't be seen.
- **A review count that RWKV works out anew** keeps its last number until the new one is there, in place of "…".

### Fixed

- **A card that was flagged, marked or edited and then graded** could lose its grade in a deck that RWKV orders: "not at top
  of queue", nothing saved, the next card. The same after an edit of the answer, when a card was flipped while RWKV was
  sorting for another change, or when another deck had been chosen in Statistics during the review. The kit did this since
  -84. To load the next cards' pictures it asks for the queue, and when there was none just then, Anki made one that didn't
  know the card on the screen. In a rig that plays RWKV's part, 8 of 20 and 11 of 20 grades were lost, and none are now.
- **A review left open overnight.** If its card was turned the moment Kioku was back, before RWKV had sorted for the new
  day, the grade was refused ("card was modified"), and so was any grade of a card that an undo had just brought back.
  Anki's own fault, in every build. The card now stays on screen without doing anything until the new day's first card is
  there.
- **Hide in Reviews** (Settings › Cards and Review) did nothing, whatever was chosen, but for a small gray line at the top of
  each card. It works now, and is at Nothing until you choose: no line, and the card starts a little higher.
- **Settings (-94):** Live Usage's graphs were missing, some names stood there without their switch, and the last card lay
  under the home indicator at the first opening.
- **A tap or swipe counts only for the side it began on.** One that began on a card's answer, or before the next question was there,
  and ended on that question showed its answer. With an action set for taps on the answer it could grade a card unseen.
- **An open editor whose page iOS ends** comes back with its note and what was typed, but for the last half second or so. It came
  back without its fields.
- **A quick sync** no longer dims the screen for a moment.
- **The guard for new builds** (after two starts in a row that didn't finish, Kioku starts without the phone layout and asks) most
  likely took every start on an iPhone for a finished one as soon as the profile was open. It waits its five seconds now.
- **Auto Advance** could bury a card nobody had seen: its time ran out while the grade just given was being saved.
- **While a grade is being saved**, an edit, a reset or RWKV's sorting for another change could bring the graded card back, and its
  second grade was an error. A card just buried, suspended or rescheduled could still be flipped until RWKV had sorted, with
  the same end.
- **A card suspended, buried or deleted in Browse while it was on screen** stayed there if another card was flagged or edited after
  it. Its grade was an error, or, once deleted, no change made in a window was noticed until the next start.
- **An error in one add-on or a note saved while a review was opening** could leave every screen without news of any change until
  the next start: old counts, and an answer bar that did nothing after an undo.
- **A review opened within a moment of another screen** could stay blank, with an answer bar that did nothing. A page broken off
  by the next one was also loaded twice, 0.2 seconds apart.
- **Undo on the capsule after a grade** took back whatever was done last. A flag, a mark or an edit of the next card in those 3.5
  seconds was undone, and the grade stayed. The capsule goes away now when something else can be undone.
- **The review count** stayed "…" on the answer of a card that was flipped before RWKV had counted.
- **A finished deck's page** left as soon as it was up could show a box with "TypeError: Load failed", or close the next deck's
  review.
- **Answering cards** left two of Anki's timers behind for each card, about 1 MB for every 200, until the app was closed.

### Looked at and left

- After a sync that brought and sent nothing, Anki still says that everything may have changed, so RWKV checks what it keeps
  against the review history and works out its numbers again. That is RWKV's part.
- Leaving a review waits for one check of RWKV's own.

### If something is wrong

- General › Redesigned Parts has Fast Deck Pages for the deck list and a deck's page. The other parts give way to Kioku's own by
  themselves when iOS or a newer Kioku answers otherwise than expected, and two starts in a row that don't finish bring Kioku up
  without the phone layout.

### Not checked on a device

- All of it, and above all what only iOS can show: windows in a web process that is already up, the calls between Kioku and iOS,
  and how long a start takes.
- The Remaining Time add-on has to be updated for its part.

## -96 (2026-12-24)

Less work on the deck list, above all while RWKV's counts come in. Measured in Chromium with the processor slowed four
times, Kioku's own page scripts and style included, on a list of 408 open rows; each page looks the same as before.

### Changed

- **RWKV's counts on the deck list:** Anki writes every deck's counts again each time one more is worked out, and each
  one written had the whole list laid out again. A count that hasn't changed is left alone now.
- **The list's style:** the kit's rules, and Kioku's own on that page, found the list with a question about the whole
  page (`:has`), asked again at every change. The list's table has a name now. With both, one update takes about
  27 ms where it took 193. With the decks closed it is about 4 ms, from 19.
- **The top bar** measured and fitted its links also on the deck list and a deck's page, where the tab bar stands in for
  them: 5 or 6 style passes a page now, from 17.
- **The rows' chevron and ⋯, the soft light behind the cards, and the fade under the bars** are drawn without masks.

### Looked at and left

- Loading a page takes about what it did: a tenth less for a list with many decks open, no clear change elsewhere.
- Card pages gain nothing from the same change to Kioku's style, so they keep it as it is.
- Scrolling costs the same as before on a computer. Whether the masks made a difference on the phone isn't known.
- The kit's own code in the app takes about 10 ms for deck list, deck, card and back together, measured with a profiler
  that slows it down.

## -95 (2026-12-24)

Less work for the processor. Measured with Anki's whole main window on a computer, 40,000 cards in some 370 decks, with the kit
and without it.

### Changed

- **Opening Settings** built every page in the background, right after it opened: about 460 ms of processor time and
  1,100 widgets that stayed in memory. A page is built when it is tapped now, and the search's list when a search begins.
- **Going back to Decks** after a review also loaded the page of Anki's bottom bar, which isn't shown there. That is one
  page load of two less.
- **Start:** one import less (12 ms).

### Fixed

- **Settings search (-94):** after a sync or a change of theme, the results were those of the Settings before, and a tap
  on one could do nothing.

### Looked at and left

- With the kit, a card costs the same as without it, and a change of screen about 10 ms more. Nothing runs while Kioku
  sits idle, and memory levels off: the same after 85 rounds of Decks, deck and review as after 45.
- Statistics, Deck Options, Add and Browse take the same work with the kit as without. Nearly all of it is Anki's own pages.

## -94 (2026-12-24)

Settings rebuilt, one list in place of two, and text sizes by screen in place of "Zoom for Anki".

### Changed

- **Settings is one web page** that iOS scrolls and slides, in place of about 1,300 Qt widgets drawn by the processor.
  Off the phone, going to a page that is ready costs the app 1 to 2 ms of processor time, where the same test drew the
  old slide for about 200. A choice opens iOS's own menu, a number its number pad, a color its color picker.
- **One list by subject.** Anki's Appearance is on Appearance, Review on Cards and Review, Syncing and Backups on Sync
  and Backups, Advanced on General. The Phone page in between is gone. Anki's cards are moved whole, so Anki reads and
  saves them as before.
- **New Kioku and RWKV builds:** nothing in the new page knows a setting by name. A switch that a build adds to one of
  Anki's pages is a row there by itself, and a page it adds is a row in the list.

### Added

- **Text Size** (Settings › Appearance): the whole app's, the cards', and new ones for Decks, Statistics and Editor.
  WebKit scales the text before the page is first drawn. "Zoom for Anki" (1923741581) can be removed.

### Removed from view, because they were there twice

- Timebox Limit and Show Remaining Count on Anki's Review page (Answer Bar has both), and Interface Size while it is at
  100% (Text Size does it without stray lines). Short Anki Settings off brings them back.

### If something is wrong

- General › Redesigned Parts has Fast Settings and One Settings List. The widgets also take over by themselves when the
  page doesn't start or stops answering. Anki's Experiments page is always shown by its own.

### Not checked on a device

- All of it: the page in Kioku's own web view, the keyboard over a field, the menus and the color picker, and the text
  sizes on Statistics and in the editor.

## -93 (2026-12-24)

Speed and smoothness in Settings and the other windows that aren't web pages.

### Changed

- **Scrolling:** a flick runs out as in the iPhone's own lists. Up to -92 a gentle one (400 points a second) went 64
  points and stopped, where iOS goes 200, and a fast one ran on too far. Settings, Browse, Add-ons and the other lists.
- **Slide between settings pages:** iOS moves the two pages itself. Up to -92 the kit drew the whole window about 16 times
  in a quarter of a second. Measured off the phone, a page change takes about a third of the processor time it did
  (48 to 72 ms in place of 156 to 272 for a page opened before). If iOS refuses, the kit draws it as before.

### Fixed

- **Settings:** a card scrolled part of the way under the title or under a page's preview was cut off flat, like a bar
  with square corners. It fades out there.
- **Settings:** the first time Review slid in, its rows were a little too short and then grew by 8 points.
- **Remaining Time:** its settings scroll and slide the same way.

### Not checked on a device

- The slide moved by iOS, and how a flick feels under a finger.
- The Remaining Time add-on has to be updated for its part.

## -92 (2026-12-23)

Clean-up after the review: code that no longer did anything, and the smaller bugs.

### Fixed

- **Swipe to Grade:** a swipe right on an answer wider than the screen went back to the deck list.
- **Dark Mode** from the review menu had no fade, because the picture of the old screen was taken too late.
- **Settings:** a Classic button height of 42 went back to 28 at every start.
- **Settings:** after Reset, the next start could change two settings again, and Processor Cores showed its old value.
- **Settings** opened again with the last search, and stopped getting its pages ready if it was closed early.
- **Back:** a swipe from the edge could move the screen behind the iPhone's text prompt.
- **Review menu:** Card and Note rows left open over a card could act on the next one.
- **Undo capsule:** turned on in a review, it did nothing until the review was opened again.
- **Decks:** deleting a filtered deck said its cards would be deleted. They go back to their own decks.
- **iPad sidebar:** deck covers follow Match Background.
- **Light to Dark with the sun:** the shade no longer disappears while the change of theme waits for the next card.
- **Backups:** the hours between them count from a backup that was made, not from a look that made none.
- **kioku.log** keeps its last lines if Kioku ends suddenly.
- **Start guard:** counts anew after an iOS update.
- **Remaining Time:** answers in winter were filed an hour off, a failed read replaced the daily averages, and up to 49
  answers' predictions were lost if iOS ended Kioku.

### Removed

- The AnkiMobile home screen, whole-window redraws, the switch to RWKV's test models, large counts on the question side,
  buttons in the screen's rounded corners, and Sharp Settings and Menus. None of these had a row in Settings any more, or
  an effect.

### Not checked on a device

- The Dark Mode fade and the swipe behind the text prompt.
- The Remaining Time add-on has to be updated for its fixes.

## -91 (2026-12-23)

Fixes from a review of the whole project.

### Fixed

- **Undo** was gone after a glance at another app in a review, because the sync on leaving started at once and any sync
  empties Anki's undo history. It now waits 10 seconds, and coming back sooner calls it off.
- **Coming back while that sync ran** froze the screen until it ended. The sync is stopped instead, and what it was
  sending goes up with the next one.
- **Sync after 5 minutes away** could be left out, because the time the phone slept was not counted.
- **Settings** left open during a sync could come back later with the old values and save them over the new ones.
- **Decks:** a tap held for a third of a second did nothing. It opens the deck.
- **Decks:** dragging a deck's ⋯ sheet down could also start a sync.
- **Deck list:** when light turned to dark with the list on screen, it kept its light background under white text.
- **Cards:** a tap on `[...]` did not show the answer.
- **Smaller Gaps in Cards** could leave out a `<` typed as HTML ("pH < 7.0"), and broke equations with blank lines.
- **Session Progress** jumped to nearly full and back while RWKV counted.
- **Light to Dark:** a scroll that began on the slider set it to full light.
- **Number boxes:** a tap should open the number pad on iOS, where the focus comes as the finger lifts.
- **Remaining Time:** more than 400 reviews due read too long, by about a fifth at 1,000.
- **Remaining Time:** a session whose last card was answered is marked Finished. Older ones stay Partial.

### Not checked on a device

- The number pad, the time counted while the phone sleeps, and the 10 seconds iOS has to leave Kioku before the sync.
- The Remaining Time add-on has to be updated for its two fixes.

## -90 (2026-12-22)

Comments after trying -89 on the phone.

### Fixed

- **The review ⋯ menu did not scroll** when it was longer than the screen. The list's position followed the finger but the
  picture stayed. Every menu of Anki's own had this at its first opening, since -85, and the review ⋯ menu is a new one
  each time.
- **Top bar:** the capsule's ends are half circles at every bar height. They were flat in the middle on a bar taller than
  the default.
- **Top bar:** its view follows the capsule's height at every change. When the phone was turned, the view could keep its
  old height and cut the capsule's bottom edge straight.

### Not checked on a device

- The cut bottom edge could not be seen in the test setup. The two top bar changes cover the causes that were found.

## -89 (2026-12-22)

Comments after trying -88 on the phone.

### Added

- **Drag a deck onto another** (Phone › Decks, on): hold a deck and move it. Dropped on a deck, it becomes its subdeck. A
  subdeck can also be dropped on "Move to Top Level" at the top of the screen. Undo takes it back. The list stays sorted
  by name, as Anki keeps it.
- **iPhone Text Prompts** (Phone › General › Redesigned Parts, on): a deck's new name, Create Deck, Set Due Date and other
  short texts are typed in the iPhone's own alert, with its keyboard.
- **Smaller Gaps in Cards** (Phone › Cards, on): blank lines between question, answer and extra text take a third of a
  line. Only on this device: the note types are not changed.
- **Remaining Time › Settings Button:** a switch to take the button off the box.
- **Remaining Time…** in the review ⋯ menu and in ☰ › Review Settings.

### Changed

- **Cover Color** shows each color beside its name.
- **Live Usage drop-down** gets wider as things are added, up to the screen's width.
- **Remaining Time box:** the Settings button is half as high.
- **Answer bar** a little higher in portrait, just above the home indicator.
- **Settings:** pages are prepared only when the list has been still for a second, and a drag starts sooner.

### Fixed

- ☰ did not react on the main screen with the phone upright and Pages Behind the Capsules on. On the deck list and a
  deck's page the top bar is back in its own place in portrait. In reviews both bars still float.
- Text ran out of the Live Usage drop-down when many figures were on, and its settings could not be reached.
- The deck list's start ended in a script error on a phone, since -84. It had no visible effect.

### Not checked on a device

- Why ☰ did not react could not be reproduced in the test setup. The fix puts back the arrangement that worked in
  a test by hand.
- The iPhone's own text alert was tested with a stand-in. If iOS doesn't show it, Anki's window opens as before.

## -88 (2026-12-22)

Comments after trying -87: capsules that really float, a bottom bar that stays put, a calmer card, and the
Remaining Time box and its settings.

### Added

- **Pages Behind the Capsules** (Phone › Appearance): cards and lists pass behind both bars and show around them, up to
  the edges of the screen. If the phone's web view can't do it, the pages go back to -87's layout and the log says why.
- **Each style keeps its own look:** colors, layout, sizes and the Remaining Time box are saved for Capsule and for
  Classic, and come back when the style is switched. Switch: Phone › Appearance.
- **Remaining Time › Join the Answer Bar** now works in any color. Off, the box stays its own block.
- **Hide AnkiHub's View Note button** (Phone › Cards, on). The note types are not changed.
- **Timebox** length and **Timer Size** in Phone › Answer Bar, each beside its switch.

### Changed

- **Space around the capsules:** hardly any above and below. The answer bar sits lower.
- **No blur above the answer bar.**
- **Remaining Time box:** one long Settings button under the figures. Resetting is inside the settings.
- **Remaining Time settings:** a sliding row of sections and a gear in place of the drop-down at the left.
- **Live Usage drop-down:** smaller, with its settings in it.
- **Change Notes** is in Settings only, no longer in ☰.
- **Card Fade** starts off.

### Fixed

- The answer bar could sit higher or lower from one card to the next, until a turn of the phone or a visit to the deck list.
- Cards flashed when the next one loaded.
- A long list opened from ☰ was cut off at the bottom of the screen.
- Taps on the rows and buttons of Remaining Time's settings were often missed.
- Some cards in Settings had square corners, and a page ended in a straight cut above the bottom of the screen.

### Not checked on a device

- Pages passing behind the capsules uses the phone's own web view. The arithmetic and the way back are tested with a
  stand-in, but the real thing only runs on an iPhone or iPad.
- Everything else was measured in the test setup.

## -87 (2026-12-22)

Comments and screenshots after trying -86: a top bar that really floats, straight bars in Classic, the size
settings back, and Remaining Time as part of the answer bar.

### Added

- **Sizes** (Phone › Answer Bar): button height and spacing, interval and label text, and the height, counts, timer and
  icons of the line above them. Capsule and Classic each keep their own. Standard, Large and Extra Large set the main ones.
- **Remaining Time joins the answer bar:** at the bottom of the screen in Capsule, the box is one shape with the bar. One
  line spans the whole bar, and the stacked box rises from its left or right end. Switch: Settings › Remaining Time ›
  Join the Answer Bar.
- **Remaining Time color:** Automatic (as the bars), Always Light or Always Dark. A box in another color than the bar stays separate.

### Changed

- **Capsule:** pages and cards fade into their own color under the bars. There is no shadow or line any more.
- **Classic:** the bars meet the page in a straight edge. The rounded inner corners are gone.
- **Cards** start closer to the top bar in Capsule (8 px instead of 20).

### Fixed

- In landscape the ends of the top capsule were cut off by the screen's round corners.
- The area behind the clock could keep the deck page's color while a card was on screen.
- A pale band showed at the bottom when a deck page was pulled past its end.

### Not checked on a device

- Everything here was measured in the test setup, not on an iPhone or iPad. The wrong color behind the clock could not be
  reproduced there: its color was already set correctly, so -87 draws that area again after each change and checks it with
  every question.

## -86 (2026-12-22)

Asked for after trying -85: choose where the card counts go, keep the answer buttons centered, squarer buttons.

### Added

- **Layout** (Phone › Answer Bar): the due counts can be left, right, above the buttons or in the top bar, and the card
  timer left, right or above. Portrait and landscape each have their own. Drag them on a picture of the bars, or use the
  rows under it.
- **Counts in the top bar:** the top bar then stays visible during a review. If it gets too narrow for everything, the
  usage readout makes room.
- **Button Shape:** Round, Slightly Square or Square. The capsule's own corners follow.

### Changed

- **Centered buttons:** in landscape and on iPad the four answer buttons sit in the middle of the bar, with the counts at
  the left and the timer at the right. Center the Buttons in Layout turns it off.

### Fixed

- The buttons moved a little each time a count lost a digit.
- The landscape bar kept a small gap where the counts or the timer were turned off.

## -85 (2026-12-22)

Comments on -84: faster everywhere, one look for both bars, simpler settings.

### Faster

- **Scrolling in Settings:** a scroll step drew every row on the page again. It now draws only the strip that came in:
  about 5 ms a step down to under 1 ms in the test setup. Browse's list went from 5.9 to 1.1 ms.
- **Menus** follow the finger. Long ones used to jump a whole row at a time.
- **Remaining Time's settings** are kept between openings, and opening them no longer makes the rest of Settings load again.

### Changed

- **Bar Style:** Capsule or Classic, always the same at the top and the bottom. In Capsule the card counts, timer and
  buttons are all inside, in dark gray glass. Slate and the other colors are choices.
- **Appearance** holds bar style, bar color, background color and accent on one page, with a live preview.
- **Background color:** pick one color for the background behind the decks. The light that changes with the time of day is now one of the choices.
- **Landscape:** bars, deck list, deck page and settings use the full width. A deck's three counts sit side by side.
- **Remaining Time** is out of the answer bar. The add-on's own box has eight places, can be dropped anywhere on the
  card, and has a new settings page and field list.
- **Live Usage** has the top bar readout's settings, with its refresh rate first.
- **Previews** draw the look in use and disappear when their feature is off.
- **Fewer adjusters** in Phone. The Answer Bar's page is below the Top Bar's.

### Added

- **RWKV drop-down** in the top bar: this card's recall, recall today, answers today and the queue's average.
- **An early battery number:** the last session's rate at once, marked with ~, then the measured one.
- **Answer Bar:** button size, and a left-handed layout.
- **The round ⋯** on the card again, as well as the one in the answer bar.

### Fixed

- A second tap in the same place in a menu, such as Back, was ignored.
- A tap on a page that was still sliding in was lost.
- Parts of a menu's rows were left on the screen under it while scrolling in landscape.
- The round ⋯ could sit under the Remaining Time box.
- In landscape the tab bar covered a deck's Options and Custom Study.

### Removed

- Check Battery Reading, and Remaining Time inside the answer bar.

## -84 (2026-12-22)

A redesign of the whole app. Every new feature has its own switch in Preferences › Phone.

### Added

- **Design:** accent color, a light-to-dark slider with shades in between, a switch that follows sunrise and sunset,
  a background light that follows the time of day, dark and tinted app icons, page transitions.
- **Decks:** glass tab bar and large titles that collapse, deck covers, row spacing, clearer due counts, swipe actions,
  hold for a preview and menu, options in a sheet, "All Caught Up" when nothing is due.
- **Cards:** fonts, flip and slide animations, tilt, hold a card to edit, bury or suspend it, Card Audio switch (off).
- **Answer bar:** a slim floating bar, session progress, Remaining Time inside the bar.
- **Reviews:** the bars can hide, swipe to grade (the first swipe asks before it grades), haptics as cards flip and are graded, Kioku's taps before iOS's
  gestures at the screen edges, Review Settings from the main screen.
- **Files:** `.apkg`, `.colpkg` and `.ankiaddon` files open in Kioku from the share sheet.
- **Start:** Kioku can open on the last deck.
- **iPad:** decks beside the card in landscape, cards dragged onto a deck in Browse.
- **Accessibility:** VoiceOver labels, the iPhone's own text size.

### Changed

- Settings are regrouped into Design, Decks, Cards, Answer Bar, Top Bar, Gestures, Start and Sync, Battery and Speed,
  Live Usage and General. Related switches are merged, and explanations are shorter.
- Anki's own settings pages leave out rows that do nothing on a phone.
- Browse is a list on narrow screens: one row a card, with the count and the sort above it.
- The usage readout is one figure in a pill, with a refresh rate.
- Change Notes shows the last five builds, with older ones behind View Older.

### Faster

- The deck list page is 61% smaller (402 KB to 156 KB) and loads about a third faster in a slowed-down test browser.
- The next card's pictures load while the answer is read.
- RWKV's scoring between cards starts once the next card is on screen. Its results are the same.

### Fixed

- Opening Kioku stopped music from other apps.
- The opening screen did not fill an iPad.
- Two ⋯ buttons on the review screen did the same thing.
- The style sheets' comments were sent to every page.

### Not possible in this kind of build

- A Home Screen widget and a Focus filter. Both need parts compiled with Xcode, which a patched IPA can't add.
