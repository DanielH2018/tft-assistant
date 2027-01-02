# Design

TFT Assistant is a personal second-monitor reference for live Teamfight Tactics games. It reads
ranked matches from Riot's API, derives everything it can from the final boards, and lets the
reader write the rest. This page says how it works, why, and what Riot's data allows.

- [What Riot's data allows](#what-riots-data-allows)
- [From a match to the page](#from-a-match-to-the-page)
- [Where a set's facts come from](#where-a-sets-facts-come-from)
- [Comps](#comps)
- [A comp's page](#a-comps-page)
- [Items](#items)
- [The reader's own changes](#the-readers-own-changes)
- [The planner](#the-planner)
- [The Explorer](#the-explorer)
- [The game view](#the-game-view)
- [How the page behaves](#how-the-page-behaves)
- [Ideas not built](#ideas-not-built)

## What Riot's data allows

A match holds eight final boards. What it leaves out decides most of the design.

| Fact | Consequence |
|---|---|
| A unit record holds `character_id`, `tier` and `itemNames`, and no position. | The page proposes positions, and the reader moves the units. |
| A participant record has no per-round data. | Stage plans and early boards are derived from final boards, or written by hand. |
| A match names no patch: `game_version` reads `TFT Unreal Version ?.?.?.?`. | A patch is a window of time between two patch notes. |
| No field names an augment, an encounter or a portal. | Augments come from published guides and from the reader. |
| A participant record carries Riot's own trait tally, with `num_units`, `style` and `tier_current`. | Comps and the Explorer show that tally. Only the planner counts traits itself. |
| `level` is the player's level, whatever Riot's schema text says. | Placements can be compared between boards of one level. |
| A player's history mixes queues. Ranked is 1100. | A set file names the ranked queue, and a selection reads only that one. |

Counting a board's traits from its units falls short of Riot's tally on many boards, because some
units count twice, grant a trait or take one on, and no static data says so. So the planner's count,
which has no tally to read, can be low.

### The rate limits

- A personal key gets 100 requests in 120 seconds and 20 in 1 second, for each routing value. That
  is 3,000 requests an hour. The limits of the single endpoints are far above it.
- League endpoints route by platform (`na1`, `euw1`, `kr`) and match endpoints by region
  (`americas`, `europe`, `asia`). `riot.py` maps one to the other.
- The regions share no budget, so the crawl reads the three platforms at once.
- A list of a player's match ids costs one request, and nearly every other request fetches a match.

### Riot's terms

A personal key is for private use, so a deployment stays private. Riot forbids showing the win rate
of an augment, so the page shows none. Win rates of items are allowed.

## From a match to the page

```text
Riot's API ─► crawl ─► SQLite: every match as Riot sent it
                          │
static data ─────────► analysis of each selection ─► snapshots ─► one HTML page
                          │                                          ▲
                          └─► board files, for the Explorer ─────────┤
tft serve: the reader's changes, in SQLite ──────────────────────────┘ merged in the browser
```

- **The store keeps each raw match.** A changed analysis needs no second crawl.
- **A snapshot is the contract** between the analysis and the page: one document for each selection.
  A change that removes or renames a field raises `web_page.SCHEMA`, and a command that reads the page
  of another release refuses it.
- **The page is one static file** with its snapshots inside. It works opened from disk, without the
  reader's changes and the Explorer's filters.

### Which players the crawl reads

A crawl walks a platform's ladder from the top: Challenger, Grandmaster, Master. It goes on below
Master, a page of players at a time, only while it has listed fewer than `crawl.MIN_PLAYERS`. A new
set starts with nobody in Master, so its first days read lower ranks, and those drop out as Master
fills. The rule counts players because a crawl learns how many matches they have only by spending
requests.

The store records the lowest rank of each platform's latest crawl (`Store.note_floor`). The line
under the comp list names the platforms that went below Master.

### Selections and patches

Every number on the page comes from a stated `Selection`: a set, a window of time, platforms and a
queue. A build makes five: the live patch, its last 3 days, its last 24 hours, the patch before it,
and every stored match of the set. One with fewer than `build.MIN_BOARDS` boards is skipped.

- `patch_notes.py` reads the dates of the patches from Riot's published notes, so a new patch needs
  no release of this tool.
- The regions get a patch hours apart. A patch ends when the next one's notes come out, and the next
  one starts 17.5 hours later (`sets.ROLLOUT`). Matches between the two count toward neither.
- The page moves to a new patch once that patch has 1,000 boards. Until then the old one is live.

### The unattended run

`tft refresh` builds from the stored matches, then crawls and builds once a cycle.

- **A failed crawl does not end the run.** It prints the failure, builds from what it has and tries
  again next cycle. One platform's failure stops no other. The line under the comp list gives the
  age of the newest match, which is how a reader learns of an expired key.
- **A failed download of static data does not end it either.** A build uses the last copy, however
  old (`downloads.kept`). A build with no copy leaves the last page in place. Any other failed build
  ends the run.
- **Memory is bounded.** A selection is analysed from its newest `build.MAX_MATCHES` matches, and its
  label says so.
- **Disk is bounded.** Each cycle deletes matches older than `--keep-days`.

Everything it writes is under `TFT_STATE_DIR`. The reader's changes and the comp ids they are keyed by
are the files no API gives back, so they sit apart, under `keep/`, for a backup.

## Where a set's facts come from

A set lasts about four months, and the next one replaces its units, traits and mechanics. So:

1. No code names a unit, trait, item or mechanic of one set.
1. A directory under `src/tft_assistant/data/sets/` holds what no API states: the static-data source,
   the ranked queue, the components that make a defensive or an offensive item, the traits that are
   origins, the traits that count star levels, and how an artifact's id starts.
1. A number or a text comes only from the data of the set it describes, and another set's is never
   shown in its place. `static_data.of_set` is the one reading of Community Dragon's document, which
   holds every set at once. A recipe is the exception, because components keep theirs.

To add a set, add its directory and crawl. The ids in a match are the ids in the static data.

### The roster

A set file's `source` names where the roster comes from:

- **Community Dragon** describes units with their traits, trait breakpoints, recipes and texts, but
  can come weeks after a set starts.
- **Data Dragon**, Riot's own export, has a set from its first day, with only ids, names, costs and
  pictures. `data_dragon.py` reads the rest from the stored boards:
  - A trait is a unit's when its tally is on 99% of the unit's boards and a least-squares fit gives
    the unit a weight of 0.5 or more in the trait's count. The first test alone would accept a trait
    that a mechanic puts on nearly every board. A unit whose traits change from board to board
    gets none.
  - A breakpoint is the fewest units a board counted at that tier. One no board has reached is
    missing until one does, or until Community Dragon's list holds every breakpoint the boards show.

A unit without a trait is shown, but does not count toward what a comp is (`comps.recognised_by`).

### Texts

`descriptions.py` fills in the game's own templates. A trait's variable can sit under a hash: the
32-bit FNV-1a of its lower-cased name. The data lacks the calculated numbers of most abilities, so
such a number reads `?` and the sentence stays. A line of an item's text that names a value the data
lacks is a counter the game fills in, and is left out.

An augment's tier and the picks that offer it are also hashes. The readings are inferred from their
structure, and the page says so. The guides' list fills in the tiers the data leaves out.

### Guides

A published site's guides give what no match can: the augments a comp wants, advice for each stage,
and the tables of a game's odds and rewards (`comp_guides.py`, `guide_tables.py`). The build reads each
page at most once in six hours and keeps its last copy. Without one, the comps are built all the same.

A comp takes the guide built around one of its key units whose board holds 75% of the comp's core. The
guide around the comp's main carry comes first, then the one that holds more of the core. A table of
another set is not read.

## Comps

### How comps are found

The *full* boards find the comps: those with 7 or more distinct units (`comps.MIN_UNITS`). Then
every board counts toward them.

1. Each full board becomes a vector over the set's units. A costly unit, or one holding three items,
   weighs more than a cheap filler.
1. Density clustering finds small, tight groups, and groups that are at least 0.7 alike merge. It
   needs no number of comps to be given, and leaves a board that is no comp out of every core. K-means
   and a Gaussian mixture place every board, which blurs the cores.
1. A second clustering of the boards that fit no comp finds small comps beside large ones. A group
   that is like a comp already found is that comp's variant, and is dropped.
1. A unit on at least 85% of a group's boards is core. The units that come and go together are *flex
   packages*.
1. A group needs a core of three units. A core of two is enough when the group is 0.4% of the full
   boards.
1. Every board, full or short, joins the comp it is most like, when it is at least 0.7 like it. The
   page shows the share that fits none, which is the health check on the method.

Both 0.7 thresholds trade coverage against tightness: a lower one places more boards and shrinks the
cores.

### What each figure counts

- **Every board:** a comp's boards, play rate, average placement, tier, top 4, win rate and trend; the
  item stats, the item groups and the Explorer.
- **Full boards:** all that says what a comp looks like, from its core and name to its subcomps and
  categories. Most short boards lose, so a comp must count them, but they do not show what it is.

### Names and ids

An id has to hold from build to build, because the reader's changes are keyed by it. `comp_ids.py`
remembers each comp's core. Two cores are one comp when they share at least 60% of the units either
has.

A comp is named after its main trait and its main carry. The main trait is its largest with four units
or more, or else the carry's largest. On a clash, one comp takes the trait its two carries share, or
adds its costliest unit that the other lacks. A name stays for the patch while one of five equal parts
of the comp's boards still gives it, and a plain name passes only to a comp with twice the boards. So
two comps of about one size do not swap names.

### Tiers, level-adjusted placement and trends

- **Tiers** follow the average placement: S to 4.15, A to 4.35, B to 4.60, C after that.
- **Level-adjusted placement** compares each board with the boards that ended at its level
  (`context.py`). A costly unit looks strong partly because only a winning player reaches it. The
  adjustment flatters a comp that stays at a low level by design.
- **A trend** compares the play rate of the last 3 days with the days before, or of the two halves
  of a shorter window. It names a direction when the two are 2 standard errors apart.

### Style, subcomps and categories

A comp's style comes from what it rolls for, not from the level its boards end at, because a winning
board levels past the point its comp was built at. A comp that three-stars a unit of cost 3 or less on
40% of its boards is a reroll comp. Any other plays at the level that finds its carry, which is four
above the carry's cost.

A *subcomp* is a whole board at the comp's level: its core and the units that fill the rest. Up to six
show, each on 3% of the comp's boards and ten or more.

`categories.py` groups comps that want the same from a game: `reroll`, `fast-9`, `items` for a carry
with a critical item, and one for each trait with four units or more.

## A comp's page

- **Flex slots.** Two packages share a slot when boards hold both less than 30% as often as chance
  would. A slot runs from its cheapest option to its costliest, because the cheaper one is played
  until the other arrives.
- **Key units.** A carry holds 1.5 or more finished items on an average board. Of carries nearly tied
  for the most, the costliest is the main one. The tank is the most itemised unit whose items are mostly
  defensive. An item is defensive when its recipe has a defensive component and no offensive one.
- **Critical items.** An item is critical when 70% of the unit's builds hold it, or when 40% do and
  builds without it place 0.4 worse.
- **Items that need each other.** An item needs a partner when it places 0.5 better beside that one
  than apart from it, and the gain is 0.25 more than the partner brings to builds without the item. Only builds of the unit's usual size are
  compared, because a build that holds two given items is otherwise simply a more finished one.
- **Holders and pivots.** Holders are the cheaper units of a carry's item group. Pivots are the
  carries of other comps in that group: where the items go if the comp is dropped.
- **Level-ups** compare the boards that end at one level with those a level below. A unit whose share
  moves by 15 points comes in or goes out.
- **Emblems and artifacts** list who holds the item and which units come and go with it. Each figure
  is a correlation: a player who was offered an emblem made other choices too.
- **Least-used components** list the two a comp builds with least, and what to make of them. A component
  that mostly makes emblems is never listed, because a player gets one by luck.
- **Positions.** A unit stands in the row of its attack range or role, or else of the items it holds.
  Tanks stand in the middle of the front and carries in a back corner.
- **Team code.** It is `02`, ten units of three hex digits each with `000` for an empty place, then the
  set's name. Riot documents none of it. Community Dragon's planner file gives the numbers, and a set it does
  not list has no code.

### Early boards

The page derives boards for levels 4 to 7, because no match records one. A *line* is a way through the
levels where each adds units to the one before, so nothing is sold. It has one holder for the damage items
and one for the tank items. It prefers units that share a trait with their own row and units of the final
board. A comp shows up to three lines. They show coherent boards, and do not measure how strong one is.

## Items

- **Item groups** are units that build alike. Each unit is a vector of how often it holds each item
  on the boards where it holds two or more, and similar vectors join by average linkage
  (`item_groups.py`). A unit joins a second group, as `also`, when a fifth of its builds fit it.
- **Thief's Gloves** put a unit in no group, because that item picks the unit's other items.
- **The slam grid** has the item two components build where they cross. Its number is how many comps
  of tier B or better build the item, and an item a third of them build is outlined as safe.
- **Item stats** say how the boards with an item did, not what the item did for them. A board holds a
  radiant item or an artifact partly because it was ahead. An item on fewer than 50 boards has no row.
- **Picking an item** lists the units that hold it and what it does to each one's placement. Picking
  two lists the boards that hold both, from the Explorer's file.

## The reader's own changes

`tft serve` keeps what the reader changes on a comp: its name, notes, categories, positions, augments
and saved boards (`edits.py`). A page that gets no answer from that API offers nothing to change.

- **Data proposes, the reader edits.** A derived value keeps following the data until the reader
  changes it, and a change can be undone back to the derived value.
- **A save never overwrites what the page has not seen.** It sends each text with the texts of that
  field the page knows, and the server compares and writes in one transaction. Otherwise it answers
  409 with what it holds, and the page shows that and keeps what the reader typed.
- **The API takes JSON only.** Another site can post a form with the reader's login, and cannot send
  JSON without the browser asking first. The server checks nobody's identity.

Notes hold lines derived from the comp's boards and its guide. The `plan` field stores only the
differences: `own` lines, `hidden` kinds, and `changed` words by kind. A `plan` of plain text and the
`notes` field are older forms, which the page reads as the reader's own lines.

The `board` field holds a place for each unit and not for each board, so a flex unit that is not
picked keeps its place.

## The planner

The planner is a board the reader fills from the units a player can buy. The browser keeps the working
board, and the page's address names it.

- With 20 or more stored boards that hold every unit on the planner, the suggestions are what those
  boards add. With fewer, they come from the comps close to the board and from the trait breakpoints
  one unit away.
- A comp is close when the board holds two of its core units or one of its key units, holds an early
  holder for its carry, or builds a selected item.
- A trait in the set file's `star_traits` counts star levels. The planner takes a unit as two stars until the
  reader says otherwise.
- Saved boards sit in the `boards` field of the comp they belong to. Those of no comp have the id
  `0000000000`.

## The Explorer

The Explorer filters every board of a selection, and says how units, items and traits do on the boards
that pass.

- **The query runs in the browser.** The build writes the boards as columns of numbers to
  `explorer/<digest>.gz`, with nothing about the players (`explorer.py`). A query on the server would put
  the match store's memory in a process that otherwise serves small files.
- **The tab opens at once** from tables the build counts, and loads the boards behind them.
- **The delta** compares the boards that hold a row's thing with the boards that pass without it.
  A thing on most boards is most of the average, so a delta from the average would be near zero.
- **Small samples are hidden** under a minimum the reader can change. When fewer boards pass than
  that, every row shows, under a warning.
- **The address holds the filters,** so a reload, a bookmark and the back button work.

## The game view

The game view shows one comp in a window of its own, beside a running game: the team with its items,
the components to take first, the flex units, the positions, the boards by level and the plan. It has no
tabs. A window that fills a screen shows all of it with little or no scrolling.

- **It follows nothing in the game.** Riot accepts a recommendation that was chosen before the game and
  stays on screen. It refuses an app that makes suggestions from the player's current game state, and
  one that tracks opponents ([TFT policy](https://developer.riotgames.com/docs/tft)). So the reader
  clicks the level and the stage, and nothing moves by itself.
- **It offers no way to enter a live board.** Riot's words do not settle whether that counts as the game
  state, so the planner and the Explorer stay out of it.
- **Pinned comps stand along its top,** one click or one number key each. The reader pins them on the list or
  on a comp's page, and the browser keeps the pins. "All comps" finds any other comp, in the list's own order.
- **The address names the comp,** so the window survives a reload. The browser keeps one such window, and
  the button on another comp's page changes what it shows.
- **A narrow window shows one level and one stage at a time.** A phone opens it in the page's place.
- **It can float over the game.** The Float button opens a window of the browser's own kind that stays above other
  programs (Document Picture-in-Picture), so nothing is installed and nothing touches the game. `js/floating.js`
  puts the game view in a frame there, so its clicks, keys, pins and notes are the page's own. At the size it opens
  with, 344 by 600, it shows the team, the items, the components, one level and one stage without scrolling. It closes when the
  tab that opened it closes or reloads, which is the browser's rule.
- **A note that opens on a stage,** such as `Stage 3: roll to 30 gold`, stands under that stage.

## How the page behaves

- **Height may overflow and width may not.** The content keeps its size and wraps to the pane. Only a part
  that cannot wrap makes the page draw smaller, so each new part has to wrap.
- **List columns never move.** A list too narrow for them drops whole columns from the right.
- **A phone has its own layout:** the list, then the page of what was tapped. `js/phone.js` and the
  last block of `style.css` hold the same size.
- **Figures that are not read during a game go in hover cards,** and so do explanations.
- **Every click also works by keyboard** (`js/keys.js`). The keys 1 to 5 open the tabs, and `/` goes to
  the search box. In the game view, 1 to 9 open the pinned comps.
- **Nothing is hidden without saying so.** Comps under 1% play rate are behind a switch that counts them.
- **The build copies icons beside the page,** named by their content, so a browser keeps them for a
  year. An icon it cannot download keeps its address at the source.

## Ideas not built

- Encounters, and how units are unlocked. No source that the build reads describes them.
- A chosen augment or encounter moving comps up the list.
- A window of time or a platform chosen in the page, which needs an analysis on request.
- A switch between sets, so that a finished set stays readable.
- The numbers in the texts of abilities.
