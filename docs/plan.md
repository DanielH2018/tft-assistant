# Plan

TFT Assistant is a personal second-monitor reference for live Teamfight Tactics games. It puts
a comp's core, flex packages, items, item group, holder chain, unlock conditions and early plan
on one screen, from a crawl of Riot's API.

## What the reference sites show

Each site holds one piece of the target, and none groups units across comps by the items they
share.

| Site | What to copy | What it lacks |
|---|---|---|
| [TFT Academy](https://tftacademy.com/tierlist/comps) | One click gives board, positioning, early units, a stage plan and items on one screen. A filter by comp style. | Hand-curated. The list shows portraits only. |
| [tactics.tools](https://tactics.tools/team-compositions) | Computed rows with name, placement, play rate and tempo tags. Core and flex on every row. A grid of which unit holds which item. | No positioned board and no stage plan. About 2 rows on the first screen. |
| [tftable](https://tftable.cc/meta) | About 28 comps on one screen. A primary board plus variants, each with its share. Items per unit ranked Core / Important / Optional. A "contested by" list. | No early game. No positions. |
| [datatft](https://www.datatft.com/kai#detail) | Real final boards from top lobbies. A per-unit placement delta inside a comp. | About 5 comps per screen. No early game. |

Early game and positioning exist only where a person wrote them. That is why the rule for every
manual field is: data proposes, the user edits.

## Constraints

| Fact | Consequence |
|---|---|
| A unit record in a match holds `character_id`, `tier` and `itemNames`, and nothing about position. | Positions come only from boards saved in the board editor. |
| A participant record has no per-round data. | Stage plans and strong early boards are hand-written, with suggestions. |
| A match payload names no patch. | A patch is a time window from the set's calendar, which Riot's published patch notes extend. |
| A participant record carries Riot's own trait tally. | A comp and the explorer show that tally. Only the planner counts traits itself, for boards a user builds. |
| Riot enforces the rate limit per routing value. | Three regions crawl in parallel, each with 100 requests per 2 minutes. |
| League endpoints route by platform (`na1`, `euw1`, `kr`). Match endpoints route by region (`americas`, `europe`, `asia`). | `riot.py` maps one to the other. |
| A personal key is for a private project. Riot forbids public use of it and forbids showing augment win rates. | A deployment stays private, and it shows no augment win rates. |
| No source records unlock conditions for Set 18. | A hand-kept file per set holds them. See *Data Dragon from Set 19.1* for what replaces it. |
| A set lasts about four months and replaces the roster and at least one mechanic. | See *Built to take a new set*. |

### Data Dragon from Set 19.1

Riot's [developer page](https://developer.riotgames.com/docs/tft#data-dragon) announces a
Data Dragon export from a different pipeline, starting with 19.1 on 2026-12-01. The tool reads
Community Dragon, and the page says nothing about it. Read on 2026-11-26, the page lists these
changes that bear on the plan:

- **Unlock conditions are in the export.** They lose `traitId`, `traitName`, `traits`,
  `requiredContributionCount` and `requiredTotalStarLevels`. Check the export before seeding
  the Set 19 unlock file by hand: it may fill the file, or replace it.
- **Encounter data is added**, in `tft-encounters.json`. The augment and encounter categories
  of a later slice can start from it.
- **Identifiers change shape.** The page's example is `TFT16_Ahri` becoming `DA_19_Ahri`. No
  code here names a set's prefix, but the first Set 19 crawl is the check that a match's
  `character_id` still joins to the static data's unit ids.
- **Description markup changes.** The deferred unit and trait descriptions (*Hover cards*)
  were blocked on Community Dragon's calculated values. Read the 19.1 export before resuming.
- **Champion square icons are added**, and the sprite sheets are removed.

The page states that further, smaller changes may follow.

#### What the 19.1 export holds, read on 2026-12-02

Community Dragon published no Set 19 by 2026-12-02: its `latest` and `pbe` documents and its
team planner file stop at `TFTSet18`. Data Dragon 16.23.1 has Set 19, and the set file's
`source = "data-dragon"` builds the roster from it (`data_dragon.py`).

- **The ids join.** 9,658 ranked Set 19 matches named 94 units, 49 traits and 146 items. Each
  unit and trait is in the export under the same id, and 145 of the items are. The set's
  `tft_set_core_name` is `TFTSet19`, and the components keep their Set 18 ids.
- **The export holds less than the page announced.** A unit has an id, a name, a cost and a
  picture. A trait and an item have an id, a name and a picture, and an augment adds a text.
  No unit lists its traits, no trait its breakpoints and no item its recipe. Unlock conditions
  are not in it.
- **A unit's traits come from the boards.** A trait is a unit's when the trait's tally is on
  99% of the unit's boards and a least-squares fit of each board's count of the trait to its
  units gives the unit a weight of 0.5 or more. The first test alone gives a trait that a
  mechanic puts on nearly every board, such as Set 19's band traits on Lulu's. Against
  Community Dragon's Set 18 roster, the two together gave no unit a trait it lacks and got 59
  of 65 units exact. The six misses are Set 18's summoned Riftbeast creatures. A unit whose
  traits change from board to board, such as Seraphine (Indie), gets none.
- **A breakpoint is the fewest units a board counted at its tier.** Several tiers can start at
  one count, as a trait's tiers 1, 2, 4 and 5 do at 3, 5, 3 and 5 units. Each count is then one
  breakpoint, with the style of its lowest tier, and the counts rise. A tier no board has
  reached is left out until one does. Against Set 18, 35 of 36 traits matched.
- **An item Community Dragon knows keeps its recipe.** 123 of the 171 items are there under the
  same id. The others are mostly Set 19 emblems, whose trait comes from their name.
- **No item has stats or text, and no unit a range or role, until Community Dragon describes the
  set.** Each would be an older set's (rule 7 under *Built to take a new set*). An emblem keeps
  the line that names its trait, and a unit takes its row from the set's own boards (*Default
  positions*). The next build after the set is described fills them in.
- **Community Dragon describes Set 19 since December 2026, and the roster stays Data Dragon's.**
  Read on 2026-12-29, it has a text for the ability of each of the 94 units and for 45 of the 50
  traits, and the build puts them on the hover cards. Its costs are wrong for the four 7-cost
  units, and it has a placeholder for the tiers of one trait. So a trait's breakpoints are
  Community Dragon's only where they hold every breakpoint the boards show, which adds a tier no
  stored board reached. A trait with a list of tiers for each of its forms has them in its text.
- **No team code.** The team planner lists no Set 19, so the planner offers every unit of the
  export and the page hides "Copy team code". The export lists only the units a player buys, so
  a unit counts whether or not a trait was read for it (`Unit.playable`).
- **Encounters are named, not described.** `tft-encounters.json` lists 25, each with a name
  only, and a match payload names none of them.

## Pipeline

```text
Riot API ──► crawl ──► SQLite (raw matches, indexed by set, patch, start time, region, queue)
                           │
Community Dragon ──► static data (units, traits, items, roles, icons)
                           │
          Selection ──► analyse ──► snapshot.json ──► build ──► static pages
                                                                    ▲
                              api (SQLite: edits, saved boards) ────┘ merged in the browser
```

- `snapshot.json` is the contract. Analysis writes one document per selection, and the pages read
  only that.
- The store keeps each raw payload. Re-clustering with a changed method costs no API requests,
  and a field Riot adds for a set is available without a second crawl.
- Edits merge in the browser. The pages stay static, and an edit shows without a rebuild.

### Which ranks the crawl reads

A crawl walks one platform's ladder from the top: Challenger, Grandmaster, Master. Those are
the ranks the page is meant to show. It goes on below Master, Diamond I first and a page of
players at a time, only while it has listed fewer than `--min-players` players, 1,000 unless
told otherwise (`crawl.MIN_PLAYERS`).

A new set starts with nobody in Master, and Challenger and Grandmaster stay empty for its first
weeks. Without the lower tiers a crawl then lists no player and the page has no comps. With
them, the first days read Diamond and whatever tier it takes to list 1,000 players, and the
lower tiers drop out by themselves as Master fills: late in Set 18 an hour's crawl listed about
2,800 Master-and-above players per platform and never reached Diamond.

The rule counts players, not matches, because a crawl learns how many matches it has only
after it has spent the requests. A crawl's report line says how far down it went: `down to
diamond II`.

The page says so too. A crawl records the lowest tier it listed on its platform
(`Store.note_floor`), and a snapshot names the platforms of its selection whose latest crawl
went below Master (`below_master`). The line under the list then ends `ranks down to Diamond II
on KR`, and says nothing when every platform stayed in Master and above. It describes the
latest crawl, not each match: the store does not record which rank a match came from, and a
match holds eight players of mixed ranks. Matches from an earlier, deeper crawl stay in a
selection until they age out of it.

### The unattended run

`tft refresh` keeps a deployment current. It builds the page from the matches the store holds,
then crawls and builds again once a cycle. The first build comes before any crawl, so a
restarted run has a page within seconds. A crawl that walks the whole ladder before its cycle
ends waits out the cycle.

The run is one process with one directory. `TFT_STATE_DIR` names the directory, which holds the
match store, the static-data cache and the built page. The run serves nothing: a static file
server reads the page from the same directory. A crawl that fails does not end the run: the run
prints the failure, builds from what the crawl stored, and crawls again next cycle. One
platform's failure stops neither the other platforms nor the deletion of old matches. The page
that was built last stays up meanwhile, and its footer states the age of its newest match, which
is how a reader learns of an expired key.

A failed download of static data does not end the run either. The cache keeps each file's last
copy, and a build uses that copy, however old, when its download fails or cannot be read
(`downloads.kept`). A build with no copy to
fall back on, such as the first one after a new Data Dragon version, prints the failure, leaves
the last page in place, and builds again next cycle. Any other failed build ends the run.

Until release 0.2.7 a failed crawl ended the run. A development key expires after 24 hours, so
on 2026-11-27 the crawler container of the deployment restarted in a loop, its pod read as not
ready, and the deployment read as unavailable while the page itself was up. A container that
shares a pod with the page must not exit over a condition that outlasts a restart.

Two bounds keep a run that never stops inside a fixed budget:

- **Memory.** A build holds every board of a selection in memory, so a selection is analysed
  from its newest 20,000 matches at most (`cli.MAX_MATCHES`). The snapshot's label and its
  recorded window say so when the cap applies.
- **Disk.** After each crawl the run deletes matches that started more than `--keep-days` ago,
  30 unless told otherwise. That covers the live patch and the one before it. SQLite reuses
  the freed pages, so the store's file stops growing.

CI builds and proves the image on every commit and publishes it when a version tag is pushed.
A deployment follows releases, so it moves when a release is cut and not on every merge. A
set's calendar opens in the image, and the notes of each later patch reach a deployment within six
hours of Riot publishing them, without a release (`patch_notes`).

## Selecting data

A `Selection` names a set, a time window, regions and a queue. It is the only way an analysis
reads boards, so every number on a page comes from a stated selection. A patch resolves to a
time window through the set's calendar, because a payload names no patch.

A patch ends when the next one's notes come out, and the next one starts 17.5 hours later
(`sets.ROLLOUT`). The regions get a patch hours apart, North America last, about 36 hours after
midnight UTC of the day the notes come out. The matches between the two moments mix both patches,
so they count toward neither. They stay in the store and in the selection of every stored match.

The page moves to a new patch once that patch has started and has 1,000 boards
(`sets.GameSet.live_patch`). Until then the live patch is the old one: the menu and
every figure name it, and its last 24 hours and 3 days are the ones before its end. Until 0.2.56
a patch started at midnight UTC of the day of its notes. In a replay of patch 19.2, 98% of the
boards counted as the new patch were the old one's at first, and 43% a day after North America
got it.

- The store indexes each match by set, start time, region and queue.
- A snapshot records its selection, its board count and the age of its newest match.
- The build job produces a fixed list of selections: the live patch, its last 24 hours, its last
  3 days, and the previous patch. A switcher on the page moves between them.
- `tft analyse` takes any selection on the command line. A custom range in the page arrives with
  the API in slice 4, which runs the analysis on request and caches the snapshot.
- A time window matters inside one patch: Riot ships balance changes that keep the patch number,
  and the first day of a patch differs from its settled state.

## The model

```text
unit                        cost, traits, role, stats (static data, keyed by set)
  └─ unlock                 absent for a shop unit (hand-kept file, per set)
      ├─ condition text     as the game states it
      ├─ requires           predicates: units, traits and counts, items, level; or free text
      └─ checked at         the patch the entry was verified against

item group                  units whose item distributions are similar
  └─ unit ── holder chain   cheaper units → carry, by item overlap and role

comp core                   units present in nearly every board of a cluster
  ├─ flex packages          non-core units that co-occur, each package with a share
  ├─ unlocks                per unlockable unit: condition, met by the board or not,
  │                         share of boards holding it, placement with and without
  ├─ item priority          ordered (item → holder) pairs, plus components to take
  ├─ carries ──► item group
  ├─ key units              carry, 2nd carry and tank, each with its build and item group
  ├─ tempo                  final-level and star-level distribution
  ├─ level-ups              per level above the usual one: units that come in, units that go out
  ├─ early plan             derived proposal + edits
  └─ saved boards           final or early (stage tag), with positions

board                       any set of units and emblems
  ├─ active traits          count, breakpoint tier, count for the next tier
  └─ unit suggestions       trait fit, pairing, item fit, where it leads

category                    reroll · XP · econ · items · one per trait · any the user adds
  ├─ comps                  derived by predicates, plus overrides
  ├─ augments               proposed from augment text, plus edits
  └─ encounters             proposed from encounter text, else by hand

condition                   an augment or an encounter
  ├─ categories             selecting the condition boosts the comps in them
  └─ direct links           one-off links to a unit's or a trait's comps
```

### How comps are derived

Finding the comps and counting them are two steps. Steps 1 to 7 find them, from the full boards
alone: the ones with 7 or more distinct units that have a trait in the data (`comps.MIN_UNITS`).
Step 8 counts every board.

1. Each full board becomes a vector over the set's units. A costly unit or a unit holding three
   items counts for more than a cheap trait filler.
2. The job clusters the vectors. Slice 0 compares a rule (main carry plus its two largest traits)
   with density clustering, and the simpler one wins unless the other is visibly better.
3. Inside a cluster, a unit present in at least 85% of boards is core. The job groups the
   non-core units that co-occur into flex packages.
4. Two flex packages share a slot when the comp's boards hold both less than 30% as often as
   chance would put them together: one is played in the other's place. The page shows a slot
   cheapest option first, with an arrow to a costlier option, which is what the cheaper one is
   played until. The comparison needs 10 boards expected to hold both, so two rare packages that
   never met stay apart. A comp's default board takes the commonest option of each slot.
5. Each analysis matches its cores to the cores a file remembers, by overlap, so a comp keeps its
   id from run to run and has one id in every snapshot of a page (`comp_ids.py`). Two cores are
   one comp when they share at least 60% of the units either has: a core of five that swaps one
   unit keeps its id, and one that swaps two does not. The file is `keep/comp-ids.json` beside the
   match store, with one table per set. The same file remembers the name each id was last given on
   each patch ([Comp names](#comp-names)). A unit with no trait read for it is shown in
   the core and left out of the core that is matched and remembered, and it does not count toward
   the units a board or a comp needs (`comps.recognised_by`). On 108,760 stored boards the patch snapshot
   and the 3-day snapshot share 24 of 26 ids; ids made from the core alone shared 17.
6. The job clusters a second time, over the boards that fit no comp of the first clustering. A
   small comp beside a large one is not dense enough for the first clustering to separate, and
   among the leftover boards it is. A centre the second clustering finds that is alike a comp
   of the first is that comp's variant and is dropped. On 21,393 boards of patch 18.7 the second
   clustering takes the comps from 26 to 37 and the boards that fit none from 17.7% to 11.3%.
7. A group whose boards share only two units is a comp when it holds 0.4% of the full boards: two
   units that many boards are built around, with no third unit they agree on. A smaller group
   that shares two units is not a comp.
8. Every board then counts toward the comp it is most like, when it is at least as like that comp
   as a full board must be. A short board joins by the same rule as a full one and fits no comp
   otherwise. On patch 18.7, 975 of 22,368 boards are short: 752 join a comp and 223 join none.
   The short boards that join none place better than the ones that join, 5.78 against 6.61 on 160,000
   boards of patch 19.2, which is accepted: they are 1% of all boards, they hold too little of any comp
   to be called one, and the unclassified share still counts them.
9. The page shows the share of boards that fit no comp.

Until 0.2.56 a short board counted nowhere. Most short boards lose, so a comp kept its wins and
dropped its losses, and a reroll comp dropped the most: its players lose at level 6 or 7. A unit
with no trait read for it is not one of the 7, so a board of 6 units and Seraphine is short. On
those boards of patch 19.2, 38% of the short ones hold 7 units or more of any kind.

What each figure counts:

| Figure | Boards |
|---|---|
| a comp's boards, play rate, average placement, tier, top 4, win rate, level-adjusted average, trend | every board |
| the selection's board count and unclassified share, item stats, item groups, the explorer | every board |
| everything else read from a comp's boards, from its core and its name to its subcomps and its categories | full boards |

The figures of the last row say what the comp looks like, and a board that is not full does not
show that. They also decide a comp's name and id, which a losing board must not move. Their
placements compare with the average of the comp's full boards, the snapshot's `full_avg`, and the
comp's page says so on the "i" beside its figures. A subcomp's play rate is its full boards out of every board.

A comp is tier S when it averages 4.15 or better, A to 4.35, B to 4.60 and C after that
(`snapshot._TIERS`). S ended at 4.10 until every board counted, which left one S comp on patch 19.2.
The operator loosened it on 2026-12-23.

Density clustering was compared with k-means and with a Gaussian mixture fitted by EM, each
told the number of comps density clustering found (26). Each method was fitted on two random
samples of 15,000 boards and compared on where every board lands.

| | density | k-means | EM |
|---|---|---|---|
| groups with a core of three units | 26 of 26 | 20 of 26 | 18 of 26 |
| boards in those groups | 82.3% | 75.8% | 72.9% |
| agreement between two samples (adjusted Rand) | 0.997 to 0.999 | 0.916 | 0.835 |

k-means and EM place every board, so the boards that are no comp are spread over the comps and
blur their cores. EM's soft assignment has little to say here: it gives 97% of boards a
probability above 0.99 for one group, and 1.7% of the boards density clustering places also fit
a second comp. EM cannot choose the number of comps, because its BIC still improves at 80 groups.

### Level-adjusted placement

An average placement carries how its boards came to be. A board holds a five-cost unit because
its player reached level 8 or 9, and a board that ends at level 9 places 3.81 on average
whatever it holds, against 5.67 at level 7. On patch 18.7 the five-cost units average 3.89 and
the one-cost units 4.56.

The adjusted average compares each board with the boards that ended at its level: it is the
average of every board, plus the mean of each board's placement less the average placement at
its level (`context.py`). Adjusted, the five-cost units average 4.73 and the one-cost units
4.29. A comp and an item carry both figures in the snapshot. The explorer computes the adjusted
figure in the browser, against the boards of its file.

The header's "level-adjusted" switch adds a column, Adj, beside the Avg column of the comp
list, the item stats, the two-item table and the explorer's tables. Avg is always the measured average, and each
table sorts by either. A comp's page shows both. The switch replaced the Avg column's figure
for eight releases, until the owner asked to keep the measured average in view. Tiers, top 4 and win rates stay as measured. A subcomp, a flex package and an item of a
comp's priority have no adjusted figure.

The adjustment corrects for the level alone, and a level is in part a choice. A reroll comp
that stays at level 7 by design is compared with boards that were stuck there, so it reads
better adjusted than it is, and a comp that needs level 9 reads worse.

### Trends

A comp's trend compares its share of the boards of the selection's last days with its share
of the boards before them, both from one clustering (`context.py`). The last days are 3, or
half the span of the selection's boards when that is shorter (`context.recent_days`). A
selection capped to its newest 20,000 matches spans about 42 hours on Patch 19.1, so its trend
compares the last 21 hours with the 21 before. A fixed 3 days found no earlier board there,
and the Trend column stayed empty. The window ends at the selection's newest match, not at
the build, so a stale store still has a trend. A selection needs 1,000 boards on each side. The trend names a direction when the two shares are 2
standard errors apart, and otherwise the change is within noise.

The comp list has a Trend column, in points of play rate, with an arrow for a clear direction,
and it sorts by that change. A comp's page shows the same figure and a line of its play rate
by day, for each day with 200 boards.

### How item groups are derived

1. Each unit gets a vector of how often it holds each item, counted over boards where it holds
   two or more.
2. Units with similar vectors form a group: average linkage on cosine distance, cut at 0.36. The
   cut was 0.45 until 77,496 live boards merged the ability power assassins with the attack
   damage fighters, whose average distance was 0.44 with Akali between them. It was 0.42 until
   the Patch 19.1 boards put every marksman in one group: Infinity Edge and Last Whisper are on
   nearly all of them, and at 0.42 that hid the split between the ones that build Guinsoo's
   Rageblade and Kraken's Fury and the ones that build Spear of Shojin and Blue Buff. The split
   appears at 0.36. The only other change at 0.36 is that Nunu and Rakan leave the ability power
   casters as a pair. Weighting each item by how few units build it did not split them. The
   static `role` places cheap units that final boards rarely show with items.
3. A unit that builds two ways is in two groups. Each of its builds is given to the group whose
   units hold its items most, its own group read without it. A group that a fifth of its builds
   fit, on 30 boards or more, lists it as `also`, counted over those builds only. On the live
   Patch 18.7 boards Akali is with Kennen and Kha'Zix by her Jeweled Gauntlet builds and also
   with the attack damage fighters by her Infinity Edge builds, 29% of them.
4. Pivots are other carries in the same group. A holder chain is the cheaper units of a carry's
   group in cost order. A safe slam is an item that many strong cores use.
5. A hero augment can turn a tank into a carry, as Axe Crescendo does Olaf, and the item groups
   cannot tell those boards apart. A match payload carries no augments
   (`docs/slice-0-findings.md`), and Data Dragon lists no item or trait a hero augment adds. A
   hero's carry builds show only as the unit's second group, under `also`, once a fifth of its
   builds are carry builds.

### The Items tab

The side panel has three tabs, and the browser keeps the open one across a reload. *Planner* has its own section below. *Comps* is the
list beside one comp's page. *Items* puts the slam grid in the side panel and, in the pane beside it, a card for each unit with
the three items it holds most, or the item groups. *By unit* and *By group* switch between the two,
and the browser keeps the choice. A card shows no share beside an item, because the operator asked
for the pictures alone; the item's hover card has it. Shares and placements count the boards where the
unit holds two or more finished items. With an item picked the pane shows the item groups whichever
is chosen, because they answer who holds it. The groups tanks build in come last (`snapshot.tank_groups_last`): a
group is one of those when more of its units are some comp's tank than some comp's carry.

The slam grid has a row and a column for each component, and the item two components build
stands where they cross. The components run in the owner's order, across and down: sword, bow,
chain vest, negatron cloak, rod, tear, belt, glove, spatula, pan. `snapshot.COMPONENT_ORDER`
holds it as id endings, because a set changes an id's prefix and keeps its ending, and the
snapshot's `components` field carries the ordered list to the page. The snapshot's `recipes` field lists every item of the components in
play, whether or not a comp builds it. The static data also holds earlier sets' recipes under
other component names, so the components in play are the ones the comps' own items are made of.
The number on an item is how many comps of tier B or better build it, counted from each comp's
item priority, its key units' builds and its emblems. An item a third of those comps build is
outlined as safe. An item none builds is dimmed. An item's hover card, here and wherever an item is drawn, opens on its picture, its name and
the stats it adds, each as a small picture in the stat's colour with its number, then what it does and the pictures of its components. The card
also draws the six units that hold the item on the largest share of their itemised boards,
under "Recommended holders" on every item's card, an emblem's included. A trait's card opens
on its picture and name, then what it does, a line for each breakpoint with the one reached
in full and the others dimmed, and the pictures of the units that have the trait, with the
ones on this board or in this comp lit. A unit's card opens on its picture, name, cost and
traits, each trait with its picture. The Items tab's stats list draws each item's four commonest holders beside it, except for the
items under Other. A stat's name in an item's text or a unit's ability takes the
stat's colour: attack damage orange, ability power purple, health green, mana a darker blue and
magic resist a lighter one. It names no comp: the operator asked for holders alone on 2026-11-28.

A click on a component lights its row and column. A click on an item picks it, which orders
the item groups for it and stays on the tab; a second click, or *Clear*, undoes it.

Each item group is one row: the items its units hold most, then its units, the best placed
first. A group's `held` field gives each unit its average placement over the boards where it
holds two or more finished items, and for each item it holds on a tenth of them or more, the
share of those boards and its placement there (`item_groups.Held`). With an item picked, the
groups whose units hold it come first and are marked, and within every group the units that
hold it lead, by share and then by their placement with it. A comp's main carry had an outline
until the owner asked what the extra border was; the hover card names the comp. A click on a unit or an item of a group opens the comps tab with its name as the
filter. The group's `units` stay cheapest first in the snapshot, which is the order a holder
chain reads in.

With the list hidden, the comp page has the whole window and the tabs are out of reach until
the list is back.

A switch above the grid hides the numbers on its items, and the browser keeps the choice.

### Item stats

Under the grid, the Items tab lists how the boards that hold each item place: average
placement, top 4 rate, win rate and play rate (`item_stats.py`). A board that holds two copies
counts once, and an item on fewer than 50 boards has no row. A column sorts both ways, as in the
comp list, and a click on a row picks that item (see *Picking items*).

A row of buttons lists one kind of item: Craftable, Artifact, Emblem, Radiant or Other. An item
has one kind. An emblem is under Emblem whether two components make it or a game hands it out,
so Craftable holds no emblem, and a second row of buttons under Emblem tells the craftable from
the uncraftable. Other holds whatever fits no kind, and the Tactician's items: an item made of two of
the components that make emblems, a Spatula or a Frying Pan, is no unit's build. A loose
component has no row under any kind.

The figures say how boards with an item did, not what the item did for them. A board holds an
artifact or a radiant item because it was ahead or was offered one. Riot's policy forbids
showing win rates of augments, not of items.

### Picking items

A click on an item in the grid or in the stats table picks it, up to two; a third pick replaces
the older one. The pane's header then names the picked items and nothing else. A radiant item
is picked as its base.

With one item picked, a group lists only the units that hold it often enough, which is the
floor the snapshot keeps a unit's items at: a tenth of the unit's itemised boards for an item a
player builds. A tank leaves when a carry's item is picked, and a group with no unit left is not
drawn. Each unit that stays is a card with two figures, which are all the operator wants on it. The first
is what the item does to the unit: the unit's placement with the item less its placement over all
its itemised boards. The second is the placement with the item. The card's hover text holds the
share of boards. The unit the item helps most comes first, which is the order of the first figure. A card draws the item only when two are picked, to tell its two lines apart.

An emblem or an artifact is on few boards of any unit, so a tenth is a bar it never clears. It
is kept at a hundredth of the unit's itemised boards, on ten boards or more, which keeps out an
item a unit held once or twice (`item_groups._RARE_FLOOR`). An emblem
counts toward no item group, as before; it is only listed for the units that wear it.

With two items picked, the pane lists the boards that hold both, from the explorer's board
file, as a table. A row is a pair of holders: one unit that holds both items, or two units that
hold one each, both drawn. Its columns are the pair's share of the boards with both items, its
placement, the delta from all those boards, its top 4 and win rates and its boards. The
"level-adjusted" switch adds Adj after the placement, as in the explorer's tables. A column
sorts both ways, as the comp list's do, and the pane's filter box narrows the rows. A pair needs
ten boards and 1% of the boards with both. The rows were cards until the owner asked for a table. The owner asked for both
items on a board, not either, on 2026-11-28. A page opened from a file has no board file, so
there the pane lists the units that hold either item.

### Completing a filter

The filter box suggests names as the reader types: up to eight, each with its picture, its name
and its kind. The names that start with the typed text come first, then the ones with a word
that starts with it, then the ones that hold it.

A view offers the kinds its filter can match: units, traits, items and augments in the comp
list, units and traits on the Items tab, augments and traits among the augments, and units,
traits and items in the explorer. In the comp list a name is offered only when a comp the kept
filters leave holds it, so taking a suggestion never empties the list.

The arrow keys move through the suggestions, Enter or Tab takes the marked one as a kept
filter, a click takes any, and Escape closes them. Enter with none marked keeps the typed text,
as before. In the explorer a kept text that names nothing is struck through and ignored, and a line
under the number of boards says so. A click in the explorer's empty box lists every name it can take. While names are suggested the arrow keys leave the comp list alone, and a focused menu,
such as the patch menu, keeps them too.

### Filtering the item groups

On the Items tab the filter box filters the units of the cards and the item groups, by name, trait or cost:
`4`, `4 cost` and `cost 4` all list the 4-cost units. Enter keeps a filter and starts another, a
unit has to pass every one, and a group with no unit left is not drawn. The comps view and the
Items tab each keep their own filters.

A unit that holds Thief's Gloves counts toward no item group. The item fills the unit's other
slots with items of its own choosing, so that unit's items say nothing of how the unit is built.
The rule reads the item's API name, `ThiefsGloves`, which is the same in every set, plain and
radiant.

### What the data supports

| Want | From final boards |
|---|---|
| Core, flex packages, item priority and holders, safe slams, pivots, tempo, active traits | Yes |
| Filter by artifact or emblem | Yes, with thin samples for rare artifacts |
| Holder chains, opener to comp | Partly: overlap, not a record of real openers |
| Strong early boards, positioning, unlock conditions | No: by hand, with suggestions |
| Filter by augment, re-rank by encounter | No: categories kept by hand, proposed from text |

### Key units and level-ups

A carry holds 1.5 or more finished items on an average full board of its comp. The main carry is the one
that holds the most. Carries within 0.05 items a board of that one are nearly tied
(`comp_detail._NEAR_TIE`), and the costliest of them comes first, then the first by unit id. On patch
19.2 Evelynn and Qiyana of K/DA Renegade were 0.007 apart or closer over 20 hours, and changed
places. The tank is the most
itemised unit whose items are mostly defensive. The static data marks no item as defensive, so
the set file names the defensive and the offensive components, and an item is defensive when its
recipe has a defensive component and no offensive one. Counting an item with one defensive
component as defensive labelled a carry holding Edge of Night and Quicksilver as a tank.

Each key unit carries build notes from the comp's full boards. An item is critical when 70% of
the unit's builds hold it, or when 40% do and builds without it place 0.4 worse. An item needs a
partner when it places 0.5 better beside that item than apart from it, and by 0.25 more than the
partner helps without it. A critical item is never named as a partner: the unit builds it anyway,
so the mark would say nothing. A fixed template such as "a mana item, a damage item and an amplifier"
was rejected, because it does not always hold; the data decides. Only builds of the unit's usual
size are compared: a build holding both of two items is otherwise a more finished build than one
holding either, which made nearly every item appear to need a partner.

A level-up compares the comp's full boards that end at one level with those that end a level below:
a unit whose share rises by 15 points comes in, and one whose share falls by 15 goes out. A level
is reported once 20 full boards and 5% of the comp's full boards end there. The placement at a higher level is
better partly because only a winning player reaches it.

### Emblems and artifacts

The section is a grid with a line for each item, in five columns that line up down the
section and are labelled once at the top: the item and how its boards place, the unit that
holds it, the items beside it, and the units that come in and go out. The names switch hides the item's and
the holder's names. A comp lists the emblems and the artifacts its full boards hold: up to three emblems, then up to two
artifacts, commonest first. An item is listed once 20 full boards and 3% of the comp's full boards hold it. Each
row gives the unit that most often holds it, the finished items that unit builds beside it, and
the units that come in and go out: those whose share differs by 15 points between the full
boards with the item and the full boards without. A Fae Emblem on Kayle brings Lillia in and pushes Ornn
out. Each figure is a correlation, because a player who was offered an emblem made other choices
too.

The static data marks no item as an artifact, so the set file gives the starts of an artifact's
API name. It takes several: every Set 18 artifact starts `DA_Artifact_` but Talisman of
Ascension, which starts `DA_Item_Artifact_` and was listed under Other until the owner saw it. The list's filter box searches item names as well: the items of the item priority, of
the key units' builds and of this section. A filter that is part of one name, such as
`fae emblem`, lists the comps with that name; any other filter lists the comps that hold every
one of its words.

### Team codes

Each comp has a "Copy team code" button, which copies a code Riot's in-game team planner
accepts. The code holds the comp's core and the flex packages picked on the page. A click on a
flex package picks it or drops it, and picking one option of a shared slot drops the others. A
comp opens with the packages its default board holds.

The format is `02`, then ten units as three lower-case hex digits each with `000` for an empty
place, then the set's name, such as `TFTSet18`. Riot documents none of it. The format comes from
the README of [nkhoit/tftkit](https://github.com/nkhoit/tftkit), and two of its example
numbers match Community Dragon's `tftchampions-teamplanner.json`, which holds each unit's
number. The planner lists one unit where the roster has a variant per origin, named
`Unit (Origin)`, so a variant takes the number of the unit it is a variant of. A code carries
units only: no positions, stars or items.

The picks are kept in the page's memory and are gone on a reload. Saved picks arrive with the
saved boards of slice 5.

### Least-used components

The Items section ends with the two components a comp uses least and the items its full boards
build with each: the two most built, of those the boards hold 0.05 times per board or more. A
comp that uses few Rods shows Crownguard. The section names no holder. A component's use is
counted over the recipes of every finished item on the comp's full boards. A component more than
half of whose recipes make an emblem is never listed, which leaves out the Spatula and the
Frying Pan: a player holds one by luck and does not choose where its like goes.

A share threshold for "unwanted" was tried and dropped. A comp's finished boards use every
component, at shares between 6% and 25% on patch 18.7, so half the even share marked nothing in
any of 26 comps.

### Comp style

A comp's style is the name players give its tempo, and it comes from what the comp rolls for.
The level a comp's boards end at is not used, because a winning board levels past the point at
which its comp was built: a comp carried by 4-cost units is a level 8 comp even when half its
boards end at level 9.

- A comp that takes a unit of cost 3 or less to three stars on 40% of its full boards is a reroll
  comp: `1-cost reroll`. The cost is the main carry's when the carry is one of those units, and
  otherwise the costliest of them.
- Any other comp plays at the level that finds its main carry: `Level 8` for a 4-cost carry and
  `Fast 9` for a 5-cost one.
- A comp whose carry is cheap and not three-starred takes the level most of its full boards end at.

A player finds a unit four levels above its cost, so a 1-cost reroll comp rolls at level 5 and a
3-cost one at level 7. The snapshot carries that level as `roll_level`.

The comp list shows the roll level as its Level column, and the detail pane's heading shows the
style. The list sorts by a click on a column header and opens sorted by tier. A column's own order
puts the best or the most first, and the header shows a down arrow for it. A second click on
the sorted column reverses the order and the arrow.

The filter box holds several filters at once. Enter keeps the typed filter as a chip and starts
another, Backspace in the empty box removes the last chip, and each chip has an X. The list
shows the comps that pass every chip and the text being typed.

A "names" checkbox beside the filter box shows or hides each unit's name under its picture on
the comp page, and the browser keeps the choice. A unit's traits are in its tooltip, not under
its picture.

### How the page fits a screen

The detail content keeps one size. It is laid out at the pane's width and wraps to it, and the
pane scrolls down when the content is taller. Nothing reaches past the pane's right edge: every
row wraps, and only a pane too narrow for the widest thing that cannot wrap draws the content
smaller.

A phone gets its own layout, for looking something up. The page scrolls as one, and its text
keeps its size. Comps and the augments show the list, then the page of the one that was tapped, with
a Back button that the phone's back gesture matches. The other tabs stack their two panes. A tap
opens a hover card at the bottom of the screen, but a tap on a thing that acts, such as a unit of
the planner's roster, acts and opens no card. The planner's board takes no drag from a finger.
The Comps list leaves out the level, win and trend columns and puts the core units and the carry's
items on a second line, and the item table leaves out the
holders, which the item's card names. `js/phone.js` holds the size that counts as a phone, and
the last block of `style.css` holds the same one.

Sections share a row while their widths fit it, then start the next row. A section is as wide as
its content laid on one line, so a section with little content leaves room for its neighbour,
and one with a lot takes a row and wraps inside it. Four sections wrap by nature and ask for a
fixed width instead: Traits asks for 300 pixels, and Key units, Items, and Emblems
and artifacts ask for 480 each. The rows form in two groups, so Key units always starts a row:
Core, Traits, Flex and Level up, then Key units, Items, and Emblems and artifacts. Positioning
has the full width under them. A click on a section's heading folds the section to its heading
or opens it again, and the browser keeps the folds. A folded section keeps a row to itself, so
a fold changes the page's height and moves no other section sideways.

Figures the operator does not read during a game are in hover cards, not on the page: a level's
share of boards and placement, a unit's share at a level, and an emblem's or artifact's share
of boards.

A part that cannot wrap sets the size of the whole page, because the page is drawn smaller
until its widest part fits. Three parts did that from 0.2.34 to 0.2.38 and drew every comp's
page at 63% in a 1700 pixel window: the header's line of figures, the emblems grid and the
early boards. Each wraps. The emblems section sits beside Items only where its whole width
fits there, and otherwise takes a line of its own.

### Icons

A build copies every icon its snapshots name into `icons/` beside the page (`icons.mirror`), and
the snapshots name the copies. The page's own server then serves them, over the connection the
page came on. Community Dragon serves an icon with an hour's cache life, so a browser asked a
second host about every icon again each hour: 188 icons, about 2.7 MB, for the 26 comps of
patch 18.7.

A copy is named by a digest of its picture, so its address changes when the picture does. The
server tells a browser to keep an icon for a year, and to ask whether the page changed each time
it loads it: a kept page would in time name icons a later build removed. A build downloads an icon at
most once a week, keeps the download in the cache directory, and removes the copies no build has
named for a day, so a page opened before the last build still finds its icons. An icon that cannot be downloaded keeps its Community Dragon address, so the page still
shows it.

The sources serve pictures of up to 256 pixels, 15 MB of them for Set 19. The page draws them at
16 to 48 pixels, so the copies are WebP pictures of at most 144 pixels, which the sharpest phones
draw 48 pixels with. They come to 2.3 MB, and look the same. The build takes an image library, Pillow,
for this.

### Low play rates and subcomps

Two switches sit under the filter box, and the browser keeps both.

**Show low play rate comps.** The list leaves out a comp that under 1% of boards play, until the
switch asks for it. On the 18.7 matches that is 6 of 26 comps, and the switch's label counts
them. The smallest, 68 boards, read as an A tier comp on the default list. The switch changes
the list only: a filter, the Items tab and the planner still read every comp, and a comp opened
from another tab opens although the list leaves it out. The arrow keys pass over the comps the
list leaves out, and the page opens on the first comp the list shows. A list that a filter empties
says which it is: no comp matches, or only comps the switch would list.

**Expand all subcomps.** A subcomp is a whole board of a comp: its core and the units that fill
the places the core leaves at the comp's level. A level 8 comp with a core of four has subcomps
of four units. The level is the one the list shows, the level the comp rolls at. A reroll comp
rolls below its core's size, so its board is the level its full boards most often end at. The build
counts every set of that many units on each of the comp's full boards and keeps up to six, each on
3% of the comp's full boards and on ten boards or more (`comps._subcomps`). A board that fields one
unit more than the level counts toward several sets, so two subcomps of a comp can share boards.
A subcomp counts full boards alone, so it usually places better than its comp, whose averages and
rates count every board. A line under the switches says so while a comp is open to its subcomps.

A subcomp's row sits under the comp's row, set in, with its units and its own average
placement, top 4 rate, win rate and play rate. The switch opens every comp, and the mark before
a comp's name opens or closes that comp alone. A click on a subcomp row opens its comp. A
column sorts the comps, and each comp's subcomps follow it, most played first.

A subcomp was first a comp with one of its flex packages. The owner asked on 2026-11-27 for
subcomps that fill the board, which is what a reference site's subcomp is.

### Hover cards

One box is the hover card of the whole page. It shows at once, under the thing the pointer is
on, and the page sets no native tooltip on its content.

- A unit's card names the unit, its cost and its traits, then what that place on the page says
  about it, such as its share of boards at a level.
- A trait's card gives the count on a usual board, the tier, the trait's breakpoints, and the
  comp's core units that have the trait.
- An item's card names the item and the components it is built from.
- An "i" beside a section's heading explains how to read the section. Explanations that stood
  on the page as sentences live there, including the thresholds for "critical" and "needs".

A trait's card and an item's card say what the thing does, in the game's own words
(`descriptions.py`). The operator asked for descriptions on 2026-11-26, deferred them, and on
2026-11-28 asked for whatever could be built, units included. What Set 18's data holds:

- **A unit's card gives its ability's text.** The data holds the numbers of two abilities in
  74, so a number it lacks reads `?` and the sentence stays: "deals ? (Attack Damage + Ability
  Power) physical damage". What the ability does and what it grows with is worth reading
  without the number. The card opens whole, with no wait. It gives no health, damage or other
  base stat: the operator ruled them out on 2026-11-28. The ability is added when the card
  opens, so it is not written into every tile of the page.
- **Items are filled in from their own values.** 605 of the set's 776 items have a text. An
  emblem has none in the data and gets "The holder gains the X trait." A line that names a value
  the data lacks is left out: those are counters a game fills in, such as damage dealt. A
  keyword such as Precision is named and not explained, because the data holds no definition.
- **Traits can be filled in from the summary document.** A trait has a `desc` template and one
  `effects` entry per breakpoint, each with a table of variables. 92 of the 239 variables the
  templates name sit under a hashed key such as `{2c61751d}`. The key is the 32-bit FNV-1a hash
  of the variable's lower-cased name, written in hex between braces. Matching by that hash
  resolves 239 of 239. The n-th `<row>` of a template reads the n-th breakpoint's variables.
  One trait of 36, Rapidfire, names a value the data lacks in its rows, so its card has the
  opening text and the bare breakpoints.
- **An ability's numbers cannot be filled in.** The summary gives an ability's name and its template, but its
  `variables` list is empty for 72 of the 74 Set 18 units. Older sets have the list. The
  templates name calculated values such as `@MagicDamageCalc1@`, which no list of raw values
  holds: they come from the spell's calculations and the unit's stats at each star level.
- **A unit's own file does not hold them either.** `game/characters/da_18_sivir.cdtb.bin.json`
  has a spell object with two placeholder values, `DataValue` and `OtherValue`, and none of the
  names the template asks for. Read on 2026-11-28.
- **Where the spell data lives is open.** Community Dragon's raw map file
  (`game/data/maps/shipping/map22/map22.bin.json`, 70 MB) holds a `TftCharacter` record per unit
  and 638 spell objects, and none under a Set 18 unit's name.

A layout of two fixed columns was built on 2026-11-26 and replaced the same day. It put Level up
and Flex in columns too narrow to lay their content on one line, and left the rest of each
column empty.

Two designs that scaled the content to the pane's height were built and dropped on 2026-11-26.
One laid the content out at a fixed width and scaled it down, which left an empty band beside
it. The other searched for the largest scale that fit the height, which drew a one-column page
at 0.78 of full size with half the pane's width unused. The operator's rule is that the height
may overflow and the width may not.

The list's columns never move. Every column has a fixed width but Comp, which is as wide as the
longest name in the snapshot, between 90 and 360 pixels: a comp renamed to a longer name widens
it. Carry items holds the comp's main carry and the three items its boards build on it most. A list
too narrow for every column leaves Carry items out first, then drops whole columns from the right:
Trend, Play, Win, Top 4, Avg, Core, then Level. A row wraps and shows its first line only, which is what drops them. Win is
the share of a comp's boards that place first. The list opens at the width that shows every
column, wherever that leaves the comp page 520 pixels. In a narrower window it opens narrower. The
border between the list and the detail pane drags right until the list shows every column and
no further, because a wider list only adds empty space. In a narrow window it also stops where
the comp page is 300 pixels wide, so the list reaches every column in any window 1,024 pixels
wide or more. The stylesheet's `--full-list` adds the Comp column's width, which the script measures, to the
width of the rest. The browser keeps the width that was asked for, and a double-click on the border resets it. The detail pane marks the
three-starred units on their pictures.

A button in the comp page's top left corner maximizes the page: the list goes to no width and
the page has the whole window. The button then restores the width the list had. A drag of the
border past the middle of the narrowest list, 130 pixels, maximizes the page too, and a drag
back out brings the list back. The button's face follows the list's width, so it reads the same
after a click and after a drag. The arrow keys still move through the list while it is hidden,
and the browser keeps a maximized page across a reload.

The page works by keyboard. `js/keys.js` gives every row, unit and item a click works on a place in the
Tab order, and Enter or Space presses it. The keys 1 to 5 open the tabs, and `/` goes to the open tab's
search box. Each tab keeps how far down its right-hand pane was scrolled.

The planner's roster has a search box of its own: it takes a name, a trait or a cost, and Enter puts the
first unit it leaves on the board. Undo, or Ctrl+Z, takes back one change at a time until the page is left.
The hexes of a board grow with the pane, up to 56 pixels, and carry the unit's name and the colour of its cost.

The odds and the trait rewards of the Tables tab have no list to stand beside, so they take the whole
width in as many columns as fit. A table keeps its column whichever others are open, so a click moves no
heading sideways. A cell of the shop odds is tinted by its share, in the colour of its cost.

### Edits

`tft serve` serves the built page and an API over the edit store (`serve.py`, `edits.py`). The
page asks `api/edits/<set>` once when it opens, and a comp page can then be changed where it is
read: its name, its notes, its categories and its board. Each change is saved at once with
`PUT api/edits/<set>/<comp id>`, and a field set to nothing removes it. A page that gets no
answer, such as one opened from a file or served by a plain file server, shows nothing to
change, so the page still works as a static file.

A page can stay open while the reader edits on another device. So a save sends, with each text,
the texts of that field the page has seen, and the server writes only over one of those, comparing
and writing in one transaction (`Edits.put`). Over any other text it answers 409 with what it
holds. The page then shows that, says "not saved: another page changed this first", and keeps
what the reader typed in its box. It does not merge the two texts, because a note and a saved
board are named by their place in a list. A page of a release before 0.2.55 sends the text alone,
and the server writes that over any text.

A change shows at once and is saved behind that. The saves of one comp run one at a time. A save
that waited behind a conflict is dropped when it writes the same field. A page that closes sends
what still waits, and a request with no answer ends after 15 seconds.

A click on the name in a comp's heading turns it into a box. Enter or leaving the box keeps the
name, Escape drops the change, and an empty box goes back to the derived name.

An edit is keyed by set, comp id and field, which is why a comp's id has to hold between runs
(*How comps are derived*, step 5). The store takes the fields `edits.FIELDS` names, each with a
longest text: `name`, `plan`, `categories`, `board` and `notes`. The API takes JSON only: another site's page can post a
form with the reader's login, and cannot send JSON without the browser asking the server first.

The edit store and the comp ids its rows are keyed by are the files no API gives back. Both sit
under `keep/` in the state directory, and a deployment keeps that directory on storage that is
backed up, apart from the match store.

### Notes

A comp page has a *Notes* section, called *Plan* until 2026-11-27. Its lines are derived in the page from the snapshot, one for
each thing the comp's boards can say:

- the components to take first, from the item priority;
- the cheaper units of the main carry's item group, which hold its items until it arrives;
- the level to roll at and the units to three-star, or the level to reach before rolling;
- the levels its full boards end at, for each level 15% of them or more end at.

The derived lines need no server, so a page opened from a file shows them. With `tft serve`, a
box above the list adds a line of the reader's own on Enter, at the top. Every line, derived or
not, has a button to reword it and one to remove it.

The `plan` field of the comp's edit holds only what the reader changed, as JSON: `own`, their
lines; `hidden`, the kinds of the derived lines they removed; and `changed`, their words for a
derived line by its kind. A derived line has a kind (`take`, `holders`, `roll`, `ends`) because
its words change with every build. A derived line the reader left alone therefore keeps
following the data, and one they reworded keeps their words. *Restore the derived lines* clears
`hidden` and `changed`, and a plan with no change left is stored as nothing.

Two older forms are read as lines of the reader's own: a `plan` of plain text, and the free text
of the `notes` field, which a separate *Notes* box wrote until 2026-11-27. The next save of the
comp's notes moves that text into `plan` and clears `notes`.

A match records no per-round data, so nothing here is a stage-by-stage plan from the data: the
lines say what the final boards imply, and the stages are the reader's to write.

### Comp categories

A category groups comps that want the same thing from a game. `categories.py` derives each
comp's categories from its full boards, and the snapshot carries them as the comp's `categories`:

| Category | The comp is in it when |
|---|---|
| `reroll` | 40% of its full boards take the same unit to three stars |
| `fast-9` | it takes no unit to three stars and rolls at level 9 or later |
| `items` | its carry has an item marked critical |
| `trait:<id>` | a trait with more than one breakpoint has 4 or more units on its usual full board |

The rules name no unit, trait or item of one set. On the 18.7 matches the 26 comps give 12
`reroll`, 2 `fast-9`, 21 `items` and 9 traits. `items` holds four comps in five, so it separates
little on this patch.

The filter box finds comps by category, as it does by unit or item: `reroll` lists the reroll
comps. A row of chips above the list did the same until the owner asked for it to go on
2026-11-27. A comp page shows its categories under its statistics as tags, each word
capitalised: `Reroll`, `Fast 9`, `Item Dependent` for `items`, and the trait's name. With `tft serve`, each has a button that
takes the comp out, and a box puts the comp in a category by name. A name no category has starts
one of the reader's own. The changes are the `categories` field of the comp's edit: a
comma-separated list where `-reroll` takes the comp out of a derived category and any other
entry puts it in one. Putting back what was taken out removes the entry, so the field holds only
what differs from the rules.

### Augments

Read on 2026-11-28, Riot's match API says nothing about augments: 3,193 boards of 400 matches
hold none, and no field of a match or a board names an augment, an encounter or a portal. So
the page derives nothing about them, and Riot's policy forbids showing an augment's win rate in
any case. What the page shows comes from two places:

- **The static data lists the set's augments**, with a name, a text, the numbers for the text
  and a picture (`static_data.Augment`). An augment's tags are hashes of hidden names. Three of
  them are on one augment each and agree with the tier in the name of the picture's file for
  511 of 527 augments: they give the tier. Three more have the hashes of names that end in
  consecutive characters, and an augment has any number of them whatever its tier: they are
  read as the picks that offer it, at stages 2-1, 3-2 and 4-2. That reading is inferred from
  the structure, since the names could not be recovered, and the page says so. The data lists an augment a set brought back twice,
  under the set's id and under the id of the set it came from, and either record may lack the
  text or the picture: the two are merged into one. Set 18 has 410 augments after the merge, 365
  with a picture, and 17 tied to a trait.
- **The reader says which augments a comp wants.** A comp's edit holds their ids in its
  `augments` field, in the order they were added.

The *Tables* tab lists the augments under its *Augments* button, with a filter box that reads a name, a text, a trait or a
tier, and buttons for the three tiers. An augment's page gives what it does, the comps it is on
with a box that adds it to another, and the comps of a trait the data ties it to, each with a
button that adds it. A comp's page has an *Augments* section with the same chips and a button that
opens the picker: every augment as a picture with its name, over the page, with a search box,
tier buttons and pick buttons. A click in the picker puts an augment on the comp or takes it
off. The comp list's filter box reads a comp's augments, so an augment's name lists the comps
it is on. The planner shows that section for the comp its board was built from, for as
long as it shows the comp's button. The three places write the same field.

An augment does not yet re-rank the comp list, and encounters have no data: the file Riot's
notice names, `tft-encounters.json`, is not published, and the static data holds no Set 18
encounter. Encounters take the same shape once it is: a list from the static data, and a comp's
edit that names the ones it wants.

### Augments from TFT Academy's guides

No match records an augment, so the build takes a comp's augments from TFT Academy, which
publishes a guide for each comp of its tier list (`academy.py`). The tier list's page carries
every guide as data, and a guide names its augments, its final board and the unit it is built
around by Riot's own ids, which are the ids the set's data uses.

- The build reads `https://tftacademy.com/tierlist/comps` at most once in six hours and keeps
  a copy beside the static data. A fetch that fails, or a page with no guides in it, leaves
  the last copy in use. A build with no copy has no guides and builds its comps all the same.
- It keeps the published guides of the set: tiers S, A, B and C. A guide marked not public or
  of another tier is a draft.
- A comp takes the guide built around one of its key units whose final board holds 75% of the
  comp's core. Among those, the guide built around the comp's own carry wins, then the one
  whose board holds more of the core, then the better tier. On patch 18.7, 31 of 37 comps
  have a guide. One guide can serve two comps.
- The snapshot carries the guide's title, tier, link, augments, the order it takes the
  kinds of augment in, its advice on the comp and its advice for each stage (`comp.guide`). An augment is listed under the id the page lists it by:
  the set's data names 181 of its 411 augments under a second id, which `Augment.aliases`
  holds. An augment the set's data does not list is left out, which drops 8 of about 250.

On the page a comp shows its guide's augments until the reader chooses their own. The first
change copies the guide's list into the reader's edit with that change made, so the reader's
list starts from the guide's. A reader who takes every augment off has none there, and only "Use the
guide's", beside the augments, drops the reader's list. The comp list's
filter and the augments of the Tables tab read whichever list shows.

The guide's advice is the first of the comp's notes: its tips, a line for each of Stage 2, 3
and 4, and a line with the order it takes the kinds of augment in, "Take Items, then Econ,
then Combat augments." They are derived lines like the ones from the comp's boards, so the
reader rewords or removes one and the rest keep following the guide. The advice was a section
of its own for one release, 0.2.40, until the owner asked for it among the notes.

The build writes no edit: the guide's augments are part of the snapshot, and the reader's
list stays the reader's. The crawler therefore calls one more host, `tftacademy.com`, whose
`robots.txt` allows the tier list. The guides are TFT Academy's work, which is one more
reason the page stays private.

### Augment tiers from TFT Academy

Neither Data Dragon nor Community Dragon says which Set 19 augments are silver, gold or prismatic,
or which picks offer them. The build reads both from the list TFT Academy's own page loads,
`https://tftacademy.com/api/assets/augments?set=19` (`academy.offers`), which its `robots.txt`
allows. It names an augment by Riot's id. On 2026-12-29, 335 of the page's 346 augments were in it
under the same id, and the other 11 under the same name with one tier. An augment whose tier the
set's own data states keeps it. The site's rating of each augment is not read.

### Tables from TFT Academy

The *Tables* tab holds what a reader looks up in a game and no match can give. *Game* has the shop
odds, the experience of each level, the augment tiers, the champion pool, the encounters and the
orb of one encounter. *Trait rewards* has what each trait that pays out gives. *Augments* has the
set's augments. Every table starts folded to its heading, because a reader comes for one
of them; the browser keeps the ones they open. The filter box belongs to the augments, so the other two hide it.

No file the build reads holds these numbers for Set 19: Data Dragon lists the encounters by name
alone, and Community Dragon has none of them. The build takes them from
`https://tftacademy.com/tools/tables` (`academy_tables.py`), whose `robots.txt` allows it:

- The tables page carries some tables and an index of all of them. The build follows the index's
  *Game systems* and *Traits* groups, one page a table, so no code names a table of one set. The
  *Augments* group, a table for each of 22 single augments, is left out.
- A table is read as columns and rows. A page of cards, such as a trait's rewards, gives a row for
  each card, from the label the site gives each reward.
- A page names its patch. A page of another set gives no table, so an earlier set's odds never show.
- Each page is read at most once in six hours, and its last copy stays in use when a fetch fails, as
  with the guides. A table that cannot be read is left out, and the build's log names it.
- The page draws a unit's or an item's own picture beside a reward it knows by name. Under each
  table is the patch its numbers are of. A cell that gives an augment tier's chance has the tier's
  colour.

### Comp names

A comp is named `<main trait> <main carry>`. The main trait is the comp's largest vertical, a
tiered trait with four or more units. Without a vertical it is the main carry's largest active
trait. An earlier rule took the trait closest to its top tier, which named a board of seven
Elderwood units after a two-unit trait.

When two comps would share a name, one has it and the other takes the trait its two carries share
in place of the carry: `Elderwood Executioners` beside `Elderwood Ezreal`. If that is no help, it
adds the costliest core unit that the other comp lacks. The carry trait is used only on a clash,
because a carry's name identifies a comp better than a second trait does.

A comp has one name in every list of a page that covers the same patch. The first list of the patch
settles it. From build to build, one rule decides:

- A comp keeps the name it was last given on the patch while that name fits. The name fits while one
  of five equal parts of the comp's boards, taken alone, still gives it. So a carry, a second carry
  or a named unit has to be past its limit in every part before the name goes.
- A comp takes the plain name, without the second trait or the unit, when no comp in the list holds
  it, or when it has at least twice the boards of the one that does. Of two comps that may have it,
  the one with more boards does. The factor stops two comps of about one size from swapping names.

`comp_ids.py` holds the names beside the ids, in a table that release 0.2.57 and earlier leave as it
is. Before names were remembered, a comp in 7% of boards had two names on one page, because a comp in
0.6% of boards was in one list and not in the other.

A reader can name a comp by hand, in the box above its notes. The name is an edit, so it
needs `tft serve`. It replaces the derived name in the list, in the page's heading and in the
hover cards that name the comp, and the filter box finds the comp by either name. Clearing
the box goes back to the derived name.

A key unit lists the units of its item group that cost less than it does, cheapest first, as the
units that can hold its items.

A carry and a 2nd carry also list their pivots: the main carries of other comps that are in the
same item group and outside this comp's core. A pivot is where the carry's items go if the comp
is dropped. The row runs from the best average placement, a hover card names the comp a pivot
carries, and a click opens that comp. A unit that carries several comps opens the most played
one. A tank lists none, because a tank's items fit most front lines.

### Default positions

A match payload records no positions. Until a board is edited by hand, each unit stands in the
row it usually takes: the row of its attack range, or of its role where the range is missing.
A unit with neither stands in front when half or more of the finished items it holds on the
selection's boards are defensive, and at the back otherwise. A unit that holds a finished item on
fewer than 20 of those boards is not judged, and stands at the back. Items cannot tell a melee
unit from a ranged one, so a melee unit that holds offensive items stands at the back.
Tanks stand central in the front row, and carries take a back corner. The board is the comp
page's last section, Positioning, at full width under the others.

The board holds the comp's core and the flex units picked on the page, so it changes with a
pick. That splits the work in two. `positioning.usual_row` gives each unit its row, and the
snapshot's unit table carries it. The page's `standing` places the units within the rows,
because only the page knows which flex units are picked. A comp's `fielded` units are the picks
a page opens with: its core, then the commonest option of each flex slot, up to its usual
level.

### Saved positions

With `tft serve`, the reader drags a unit on a comp's board to another hex, and dropping it on
a unit swaps the two. The page then saves the place of every unit on the board as the `board`
field of the comp's edit: a JSON object from unit id to `row,column`. Saving every unit, and not
only the one that moved, keeps the board as the reader left it when a later crawl changes the
derived places.

The places are kept per unit, not per board. A comp's board changes with the flex units picked,
so a place is remembered for a flex unit that is not picked just now, and a unit with no place
takes its derived hex, or the nearest free one when the reader put something there. *Derived
positions* under the board clears the field.

### The planner

The *Planner* tab is a board the reader fills from the roster. The side panel lists the units a
player can buy by cost: the playable ones Riot's team planner lists (`snapshot.roster`). A unit
is playable when it has a trait or the set's data lists it as one a player buys, which leaves
out a training dummy or an anvil. The snapshot's unit and trait tables carry the
whole roster for it, where they used to carry only the units some comp fields.

A group of the roster is as wide as its units. The next group stands on the same row when it fits
there whole, and otherwise starts the next one.

A click on a roster unit puts it on the board, in the free hex of its usual row nearest the
centre, and a second click takes it off. On the board a unit drags to another hex, and a drop on a
unit swaps the two.

A click on a unit of the board picks it. A line under the board then sets its star level, lists its
items and the ones it holds most on real boards, and takes the unit off the board, as the Delete key
does. With a unit picked, a click on an item or an emblem gives it to that unit; without one, an item
drags onto a unit. A unit holds three items, and takes no emblem of a trait it has. An item that a unit
cannot take is dimmed, and its hover card says why. The board draws a unit's items under its picture and
its stars above it. A unit at two stars shows none, because that is the level the page assumes.

What a unit has goes by the unit and not by its hex (`plannerKit` in `js/planner-board.js`), so a unit
keeps it when it moves and loses it when it leaves the board. A comp opened in the planner brings the
three items each of its key units holds most and the units it three-stars. A unit added with its comp
brings them too; a unit already on the board keeps what the reader gave it.

The page's address names the board: each unit with its hex, star level and items, and the emblems on no
unit. A reload or a bookmark keeps the board, and *Copy link* copies the address for someone else. A board
opened from an address replaces the working one, and *Undo* brings that back until the page is left. An
address that names no unit of the page's set leaves the working board alone.

The pane shows:

- the traits the units field, each with its count and next breakpoint, the ones that reach a
  breakpoint first;
- a team code for the board, the first ten units;
- the comps whose core the board holds most of, each with the core units still missing, and a
  click opens the comp.
- the units worth adding next: a comp the board is close to has the unit in its core or plays
  it often, or the unit takes a trait on the board to its next breakpoint. A click adds one,
  and its hover card gives the reasons. The reasons come from the snapshot's comps and traits,
  so no pairing table is built for them;
- groups of units worth adding together: the rest of a close comp's core, and one whole board
  of that comp, its most played subcomp. A group lists only the units the board lacks, and a
  click adds them all;
- each unit on the board, with the four items it holds most on real boards, from its item
  group, and up to three comps it is the main carry, a carry or the main tank of, or holds
  priority items in. Then up to three comps it is an early holder for: comps whose main carry
  is a costlier unit of its item group, so a board with Karma alone lists the Ahri comps. A
  click on a comp opens it.

A comp is close to the board when the board holds two of its core units or one of its key
units, when a unit on the board is an early holder for its main carry, or when it builds a
selected item. The suggested units and the suggested groups read the same list.

The planner has one section for groups and close comps, because a close comp's missing core is
a group. Each row of *Suggested groups* is a set of units to add, with the comp it makes beside
it. The first rows are the sets the real boards add; a comp is named beside one when the board
and the set hold three quarters of its core. The other rows are the close comps, each with its
missing core units, and for the two closest a whole board. The operator asked for the two
sections to be combined on 2026-11-28.

A click on a comp in the planner puts its core on the board and stays on the planner. The
planner keeps that comp, and its header shows a button that opens the comp's page for as long as
the board holds three quarters of its core. Below that the planner forgets the comp and the
button goes. *Open in planner* on a comp's page sets the same comp.

The page shows the version of the package that built it in its top right corner, from the
snapshot's `version` field.

The suggestions follow what is on the board. The page loads the explorer's boards and takes the
ones that hold every unit on the planner. With 20 of them or more, the suggested units are the
units those boards add on a twentieth of them or more, each with its share. The units wrap
onto more rows where the section is narrow. The suggested groups lead with the
sets of two or more units those boards add exactly, on five boards and 2% of them. Such a group
has no label: the owner asked for the share line to go, and the hover card keeps the figures. The room left
is the most units a tenth of those boards add. A comp's group is kept only when it fits in the
room, and a comp's units fill the list only while the room is more than two: with seven units
of a level 8 comp on the board, a unit from another comp's core is noise. The owner asked for
this with a screenshot of such a board. With fewer than 20 boards, or before the boards load,
the comps decide as before.

A comp's page has an *Open in planner* button. It puts the comp's board on the planner, the
core and the picked flex units where the page draws them, the reader's own places included, and
sets the save form to the comp. It replaces the planner's working board.

A selected item is drawn under each suggested unit that holds it on real boards, at the floor
the Items tab uses: with Sivir on the board and three attack items selected, Nidalee shows the
ones she takes. The craftable items sit above the emblems in two rows, a carry's items first and a tank's
under them. A tank's item is one whose recipe has a defensive component and no offensive one,
as the set file lists them. A click selects one: an item the reader has or
expects, on no unit in particular. A selected item brings forward the comps that build it and
suggests the units that hold it on real boards. The selection is kept in the browser with the
board.

A row of the set's emblems sits under the board. Each is a toggle: a click adds the emblem and a
second click takes it off, so the board holds one of a trait's emblem or none. An emblem counts
toward its trait only on a unit that lacks the trait. This row is for an emblem on no unit in
particular; one given to a unit is an item of that unit. A board saved with two of one emblem loads with one.

A trait the set file lists under `star_traits` counts each unit's star level and not the unit.
The planner takes a unit as two stars until the reader sets its level, and says so under the traits. The
holder of an emblem on no unit in particular counts as two stars, and so does every unit of an early
board.

The working board, what its units have and its emblems are kept in the browser, one for each set, so they need no
server and a page opened from a file has them too.

With `tft serve`, the planner saves boards. A saved board has a name, a stage (Stage 2, 3, 4,
Late or none) and the comp it is attached to, if any. It is kept in the `boards` field of that
comp's edit, and a board attached to no comp is kept under the id `0000000000`. A board saved
under the name and stage of another board of its comp replaces it. Its `kit` holds what the units have; a
board saved before 0.2.76 has none and opens with bare units. The planner lists every
saved board; a click puts one back on the working board, and a button deletes one. A comp's
page shows the boards saved for it, and a click opens one in the planner.

### Early boards

A comp's page proposes ways through the early levels: level 4 and 5 for Stage 2, level 6 and 7
for Stage 3. The page derives them, because a match records only the board a player ends on.
Of 20,000 stored boards, none ended in Stage 2 and 36 ended in Stage 3, and those are losing
boards.

A way through the levels is a line. A level buys units up to a cost: 2 at level 4, 3 at level
5 and 6, 4 at level 7. Each level of a line is the level before it with units added, so nothing
is sold on the way.

1. A line has one holder of the damage items and one holder of the tank items. The holder is
   the comp's carry or its tank when level 4 buys it, or else a cheaper unit of the same item
   group, a unit of the final board first. A holder joins at the first level that buys it.
2. Each row keeps at least 30% of a level's units: two of four, five or six, and three of
   seven. A row that needs every place left to reach that takes the next unit, and otherwise
   the next unit comes from either row. A unit's row is the row it usually stands in.
3. The unit taken is the one with the highest score: 2 for each unit of its own row it shares a
   trait with, 0.5 for each unit of the other row, an amount for being on the final board, 4
   for being the carry or the tank itself, and 0.5 for a trait the final board has active.

A comp gets up to three lines, the likeliest first. There is a line for each pairing of the
two cheapest damage holders and the two cheapest tank holders, built with the final board
counting 3 and then counting 1. Two lines with the same units at level 5 are one line. A comp
that still has fewer than three gets more, each built without the units the line before it
starts with. On patch 18.7, 36 of 37 comps get three lines and one gets two, and at level 7 a
row's unit shares a trait with another unit of its row 94% of the time.

The page draws a line as a row of unit pictures for each level, the front row's units first,
with no board and no text. A ring marks a holder, and its card says whose items it holds. Each stage is a grid of its own, so a pane too narrow for four levels puts Stage 3 under Stage 2, and a level's front and back rows stack before the page is drawn smaller. The
derivation does not measure how strong a board is.

A click on a level opens it in the planner, named `Level N` under its stage and attached to
the comp. A board saved there shows in a row of its own, "yours", above the lines: a saved
board stands for a level when it has the level's stage and either that name or that many
units, and it is not listed again under Saved boards. Deleting it removes the row.

### The explorer

The *Explorer* tab filters every board of the selection and says how units, items and traits do
on the boards that pass. It answers what the comp list cannot, such as how a unit does with one
item.

The query runs in the browser. A build writes each selection's boards to
`explorer/<digest>.gz` beside the page (`explorer.py`): a column of numbers for each of placement,
level, units, stars, items and active traits, about 13 bytes a board, and nothing about the player.
160,000 boards are 2.1 MB. The page holds the tables of every board, which the build counts, so the tab
opens at once. It loads the file behind them, and a filter waits for it. The file is named by its content, so
two selections of the same matches share one and a browser keeps it. A file goes a day after the
last build that named it, so a page opened before a newer build still loads its boards. When the file
does not load, the tab says so above the tables of every board, and the page asks for it again when a
tab opens. A page opened from a file cannot load it. The other choice was a query in the API. It would have put the
match store's memory in the server that otherwise serves files and a small edit store.

A filter is a unit, an item, a trait (`4 elderwood` asks for that count), `level 8`, or
`unit: item` for a unit that holds an item. A unit takes a star level, `3 star yunara` or
`yunara 3*`, also before a colon. With one unit in the filters a fourth table lists that
unit's star levels. A kept filter shows its picture and a menu for each thing it can narrow: a
unit's star level, the unit that holds an item, and a trait's count (`js/explorer-chips.js`). The holder menu lists the
units that are filters of their own, and "any unit". A picked item starts on the one of those units whose row in the
items table has the best delta (`js/explorer-holders.js`). A unit under the minimum sample size comes after the others,
and equal deltas go to the unit on more boards. An item picked first gets its holder with the first unit. When its unit's
filter goes, the item moves to the best of the units left, or back to any unit. The page moves only a holder it set: one the reader
chose or typed stays, and so does an address. The owner chose this delta over the Items tab's on 2026-12-31, because it is the
one the Explorer shows. The
page's address holds the filters (`js/address.js`), so a reload and a bookmark keep them and the
back button takes back the last one. There is no filter for boards without a thing: the owner declined one on
2026-11-28. Two units can share a name, as Set 19's two Akalis do. The explorer then names each with
a trait only it has, `Akali (True Damage)`, in its rows, its filters and its suggestions. The bare
name still finds one of them. A text that is the whole name of a unit, an item or a trait finds
that one, a unit before an item before a trait when two have the name. Any other text finds the
first of the three, in that order, whose name holds it. A filter that names nothing is struck through and
ignored. The Explorer has no list, so its filters and figures lie across the top of the page and the
tables take its whole width. The figures are the number of boards that pass, their average placement, and
their top 4 and win rates. With a filter, each stands beside its distance from every board of the
selection, and eight bars show how often the boards finish at each place. A phone leaves the bars out. The page has three tables, Units, Items and Traits, and a row of buttons that choose between them. A row gives its play rate under the
filter, its placement, its delta, top 4, win and the number of boards. The delta compares the
boards that hold the row's thing with the boards that pass without it. A thing on most boards is
most of the average, so a delta from that average would come out near zero.
The names switch hides a row's name and leaves its picture, here and in the Items tab's table of
holders; the hover card still names it. A trait keeps its name: its picture alone does not tell one trait from another. The items table has the kind buttons of the Items tab's stats, and an item too rare for a row there is under Other. Both tables open on Craftable, the items a player chooses to build. All three stand side by side in a page with room for them, and the buttons go. With room for two, the
units and the items do and both their buttons are lit, and the Traits button puts the traits table in their
place. A narrower page shows the one table its button names. The star levels table is short, so it sits
beside the figures. Tables side by side share the height of their titles, headings and rows. The room a
table needs is counted in the digits the browser draws, because a reader's browser can enlarge small text.
Where a table is still short of room, a name ends in an ellipsis and every figure stays whole.
A phone shows one table of the four, under a button for each. A click on a row adds it as a filter, and a column sorts both ways. The units table leaves out a unit
the filters name: it is on every board that passes, so its row would say nothing. With units in
the filters, a switch limits the items table to the items those units hold. Two or more units each
have a row of their own for an item, so an item that both hold shows how it does on each. The least
number of boards applies to each row.

A switch splits the units table by star level, a row for each. A search box above the tables finds
their rows by name. A table shows its first 40 rows and a last row that opens the rest.

A row needs 300 boards, unless the reader picks another number in the "Minimum sample size" menu,
which the browser keeps. The last row of a table says how many rows that hides. When fewer boards than
the minimum pass, no row could reach it, so every row shows and a line above the tables says that the
numbers are weak. A row has no hover card of its own: the cards on its pictures stay. A board's active traits come from
Riot's own tally, so they include what an emblem, a unit's own rule or an augment adds. The step
is the last breakpoint the tally's unit count reaches. A radiant item counts as its base, and an
item the snapshot's item table lacks, one on fewer than 50 boards that no comp names, is left out.

### Assistance for the manual parts

Every manual field starts from a derived proposal. The board editor scores candidate units on
four signals and names the signals beside each suggestion: trait fit, pairing in real boards,
item fit for the target carry, and whether strong cores keep the unit. The data shows that an
early board is coherent. It does not show that the board wins stage 2.

## Built to take a new set

```text
core: the same every set        per set: data, no code          per mechanic: one module
────────────────────────        ───────────────────────         ────────────────────────
match, board, unit on board     static data (the roster)        unlocks
comp core, flex package         set file: source, mechanics     encounters (a condition kind)
item group, pairing table       hand-kept files (unlocks)       augments   (a condition kind)
category, condition             edits, saved boards,            a later set's mechanic
trait counting, predicates      category assignments
selection, snapshot schema
```

1. The core names no unit, trait, item or mechanic.
2. A set is a directory under `src/tft_assistant/data/sets/`: a set file that names the
   static-data source, the ranked queue, the patch calendar and the set's mechanics, plus the
   hand-kept files.
3. A mechanic is a module behind one interface. It reads its own data file and the raw payload,
   and returns annotations, pane sections, condition kinds and suggestion signals.
4. The detail pane renders sections generically, so a mechanic changes neither the snapshot
   schema nor the pages.
5. One predicate vocabulary serves every hand-kept file: unlock conditions, category membership
   and any later mechanic.
6. `tft new-set` scaffolds a set directory and reports what the set needs: payload fields and
   static-data fields the tool has not met, unlockable units with no entry, and augments with no
   category.
7. A number or a text that a set defines is read only from that set's data, and another set's is
   never shown in its place. `static_data.of_set` is the one reading of Community Dragon's
   document, which holds every set at once. A recipe is neither, and is read from any set.

Category definitions, predicates, methods and mechanic modules carry across sets. Category
assignments, the unlock file, edits and saved boards are per set. A finished set stays readable
behind a set switcher.

A mechanic that changes what a board is, such as two boards per player, needs a core change.

## The main view

```text
+---------------------------+--------------------------------------------------+
| [unit/trait] [item]       | Comp name     avg 4.02   play 14%   n=3,812      |
| [augment]    [encounter]  | fast 9  ·  contested by: Comp B, Comp C          |
| patch [v]  window [v]     | core   [u][u][u][u*]                             |
| S  Comp A     4.02  14%   | flex   [A C] 41% 3.9 · [B* D] 33% 4.2 · [E]/[F]  |
| S  Comp B     4.10  17%   | unlocks u* field 3 Trait A · met by the core     |
| A  Comp C  ^  4.21   6%   | traits 6 Trait A (8 next) · 4 Trait B · 2 Trait C |
| A  Comp D     4.30   5%   | items  1. X → carry 1   2. Y → carry 1           |
| ...  about 25 rows        |        take: bow, rod, belt                      |
|                           | group  AD backline  →  pivots: U, V              |
| data 3h old · 81k boards  | holders  1-cost → 2-cost → 3-cost → carry        |
| 9% unclassified           | early  derived units + notes · saved board       |
+---------------------------+--------------------------------------------------+
```

The default view needs no input. A unit, trait, artifact or emblem narrows the list. An augment
or encounter re-ranks it and marks each row that moved. Nothing is hidden by a condition.

## Slices

Each slice ends with something to use.

| # | Slice | Exercised by | Needs |
|---|---|---|---|
| 0 | Spike: crawl one region for a few hours, cluster, write a report. | Reading the report. | Development key |
| 1 | Comps view: list and detail pane from a real snapshot, with traits, item priority, unlocks and the patch and window switcher. | Using it on the second monitor in a game. | Slice 0's data |
| 2 | Unattended: image, k3s role, three regions, stable comp IDs, `new-set`, set switcher. | Loading the site and reading data a few hours old. | Registered personal key |
| 3 | Item groups: groups view, pivots, holder chains, safe-slam grid, artifact and emblem filter. | Checking a slam decision in a game. | |
| 4 | Edits and conditions: notes, stage plans, categories, augments and encounters, custom selections. | Putting an encounter in `reroll` and watching reroll comps move up. | |
| 5 | Board editor: planner, early boards, unit suggestions, saved boards that replace a comp's default board. | Building a stage 2 board from the suggestions. | |
| 6 | Explorer: filter boards by units, items, traits and level, and read the stats of units, items and traits under that filter, as [tactics.tools' explorer](https://tactics.tools/explorer) does. | Asking a question the comp list cannot answer, such as how a unit does with one item. | The API from slice 4, or the boards shipped to the browser |

[slice-0-findings.md](slice-0-findings.md) records what slice 0 has measured. Slice 0's report answers: requests and matches per hour, whether the comps and item groups are
recognisable, the first-day sample size, which core threshold reads best, whether the flex
packages match real play, which fields a real payload fills, how often a count of the units
disagrees with the payload's own trait tally, and where a set's static data comes from at
launch.

## Decisions

- The repository is public. A deployment stays private, because Riot forbids public use of an
  app on a personal key. The key, crawled data, personal notes and deployment hostnames stay out
  of the repository. Icons are fetched at build time.
- The crawl covers NA, EUW and KR, Master and above, and lower ranks while fewer than 1,000 players are listed there.
- SQLite holds the matches and the edits.
- The unlock file is seeded from a guide once per set and then corrected by hand. It lives in
  the repository, because unlock conditions are facts about the game.
- The list sorts by average placement, with a play-rate floor.
- A condition re-ranks and never hides.
