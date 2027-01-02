# TFT Assistant

A personal second-monitor reference for Teamfight Tactics. It crawls ranked matches from
Riot's API, derives comps, item groups and early boards from the final boards, and builds one
self-contained page:

- **Comps** lists the comps of a patch beside one comp's page: its core, flex units, traits, items,
  positions, early boards and notes.
- **Items** has the slam grid, how each item does, and which units build alike.
- **Planner** is a board to fill, with units to add from what real boards play.
- **Tables** has the augments, the shop odds and the other numbers a game asks for.
- **Explorer** filters every stored board by units, items, traits and level.

A comp's **Game view** button opens that comp at a glance in a window of its own, for a second screen
beside the game. Pin the comps you may play, and the game view switches between them in one click.

Its **Float** button puts the same view in a small window that stays on top of the game. It needs the
page's https address, a game in windowed or borderless mode, and a browser with Document
Picture-in-Picture: Chrome or Edge from 116, or Firefox from 151. Any other browser shows no button.

[docs/design.md](docs/design.md) says how each part works and what Riot's data allows.

## Run it

The client reads the key from the `RIOT_API_KEY` environment variable, or from
`~/.config/tft-assistant/riot.env` as a line `RIOT_API_KEY=<key>`.

```sh
uv run tft probe      # one ladder, one match: report the rate limits and payload fields
uv run tft crawl      # store the matches of the NA, EUW and KR ladders, from the top
uv run tft comps --patch 18.7          # comps of a patch; --since, --until and --platform narrow it
uv run tft build --out site            # write site/index.html from the stored matches
uv run tft refresh --out site          # build, then crawl and build again every hour, until stopped
uv run tft serve --site site           # serve the page on port 8080, and keep the notes written on it
uv run playwright install --only-shell chromium     # once: the browser the page's tests drive
uv run pytest
```

## Work on the page

`tft dev` shows an edit to the page's files within a second, with no build, no release and no
reload by hand. To work on the page against real data, point it at a running `tft serve`:

```sh
uv run tft dev --source http://<serve-host>:8080     # then open http://127.0.0.1:8766
```

- **What reloads.** Every load renders the page from `src/tft_assistant/web/` as it is on disk,
  around the snapshots of the page the source serves. The page asks the dev server every half
  second whether those files changed. A changed `style.css` is swapped in without a reload, so
  the page keeps its scroll and selection. A changed `index.html` or script under `js/` reloads
  the page, which keeps its tab and toggles in the browser's storage.
- **What does not.** A change to the analysis, such as `snapshot.py` or `comp_detail.py`,
  changes the snapshots, and those come from the source. Run `tft build` for that.
- **Where the rest comes from.** The icons and the Explorer's board files come from the source.
  It needs no Riot key.
- **The notes stay here.** Notes written on the dev page go to a scratch store, which is gone
  when `tft dev` stops. The dev page starts with no notes, and the source's notes stay untouched.
- **It listens on 127.0.0.1 unless `--host` names another address.** Its API checks nobody's
  identity, so another address belongs behind a login or a firewall. To open a loopback one
  from another machine, forward the port: `ssh -L 8766:127.0.0.1:8766 <host>`.

### The page's script

The script is native modules under `src/tft_assistant/web/js/`, one for each part of the page.
The first lines of a file say what it owns. The build puts every module inside the page, in an
import map, so the page stays one file and needs no bundler.

- **To import from another module,** name it by its path under `web/`: `import { el } from
  "js/html.js"`. A relative path such as `./html.js` does not resolve inside the built page.
- **To add a part,** add a file under `js/`. If it listens to the page, export a `start…` function
  that adds the listeners, and call it from `app.js`.
- **Outside a function, use only `html.js`, `kept.js` and `state.js`.** The modules import each other in
  circles: a tab draws a comp, and a comp opens a tab. Code that runs as a module loads can run
  before the module it imports from.
- **`edits`, `naming` and other names a module reassigns** are read-only to the modules that
  import them. The module that declares one also holds the functions that change it.

### The page's tests

`tests/test_page_*.py` open the built page in headless Chrome, one file for each tab. They need no
key and no network: `tests/made_up_set.py` invents a set and runs its boards through the build's
own analysis. To watch a test, add `--headed --slowmo 500`, which needs the whole browser: `uv run
playwright install chromium`.

### The checks of a commit

`prek.toml` lists the checks: ruff formats and lints the Python, pyright checks its types, vulture
finds names nothing uses, and others read the Markdown, the workflows and the staged files for
secrets. CI runs them over every file. To run them on each commit, install
[prek](https://prek.j178.dev) and add them to the clone once:

```sh
uv tool install prek && prek install
prek run --all-files     # every check, without a commit
```

### The page's speed

`tests/test_page_speed.py` holds a limit on what each common action costs a reader: how much of the
script runs, and how many requests, bytes and page elements it takes. Those counts are the same on
every run, so a change that goes past a limit fails the tests. To see the counts, and the times that go
with them, run `tests/page_speed.py`:

```sh
uv run python tests/page_speed.py                                    # the invented set, as the tests read it
uv run python tests/page_speed.py --source http://<serve-host>:8080  # a real page
uv run python tests/page_speed.py --source http://<serve-host>:8080 --slow   # the same on a slow phone
```

- **The Explorer opens from tables the build counts.** The page fetches its board file, of up to
  160,000 boards, behind the open tab, and reads it for a filter. The file is columns of numbers that
  the page reads as typed arrays: `explorer.py` has the layout.
- **Icons are WebP copies at three times the size the page draws them.** An icon drawn larger than
  48 pixels needs a larger `_LARGEST_SIDE` in `icons.py`.
- **`tft serve` sends the page's Brotli copy,** `index.html.br`, to a browser that reads it. Another
  file server works too, and sends the page as it compresses it.

## Scout a tournament lobby

`tft scout` writes one HTML report on the players of your lobby on a tournament stage. It
reads each player's newest ranked games of the set from Riot's API. It names every board after
the comps of a running `tft serve`, so the report uses the page's comp names.

```sh
uv run tft scout <the stage page's address> \
  --me "<your display name>" --riot-id "<your display name>=<name>#<tag>" \
  --source http://<serve-host>:8080 --out scout.html
```

- **Each opponent's card** shows their rank and LP, the games read, their average placement,
  top-4 and win rates, and their last ten placements. It lists the comps they played, with each
  comp's average on the ladder beside theirs. It also lists the traits they took past the first
  breakpoint and the units they gave three items.
- **Forces, leans or flexes.** A player who plays one comp in half their games forces it. A
  player who plays one comp in 30% of their games leans on it. Anyone else flexes.
- **Contested comps.** A comp is in a player's pool when it is at least 20% of their games and
  two or more games. The report lists every comp in more than one pool, and every comp in yours.
- **The site shows display names, not Riot IDs, so the scout guesses.** It first asks
  a statistics site's player search, which finds a name without its tag on your own platform. The
  search matches loosely, and its API is undocumented, so the scout goes on without a failed one.
  When the search finds no ranked account, the scout tries each name, and the name without a
  leading team tag, with common tags. It passes over accounts unranked this set, then keeps the
  one in your own region, then the highest ranked.
- **A guess is marked.** A card marks a guessed ID and lists the other accounts the guess
  found. A player with no ranked game this set gets a card that says no one was found. To give
  an ID, pass `--riot-id "<display name>=<name>#<tag>"`, once per player. An in-person lobby
  shows every Riot ID once the first game loads, so a rerun between games can use them.
- **The scout needs your own account first,** because the search runs on your account's
  platform. Pass your own `--riot-id` too. When your account is not found, or its lookup fails,
  the scout stops before it looks for anyone else, and a rerun with the right ID starts clean.
- **A rerun is cheap.** The chosen accounts and every match read stay under
  `~/.cache/tft-assistant/scout`, or `$TFT_STATE_DIR/scout`, so a rerun reads only new players
  and new games. A kept account costs one request for its rank and one for its match list. A
  name nothing found stays not found until you pass its `--riot-id`. When a lookup failed on the
  way, the name is not kept as not found, and the next run looks again. Riot's API answers 500
  for some accounts on every try, so a name whose guesses found only such accounts is guessed
  again after a day. A first run on a personal key takes several minutes: a player costs up to 26
  account lookups and `--games` match reads, 30 unless told otherwise.
- **The report names real players.** It runs on a personal key, which Riot's terms bar from
  public use, so keep the report private, as the page is.

### Fetch the whole field ahead of time

To make every later lobby scout quick, run `tft prefetch` on the first stage once its lobbies
are drawn. It reads every player the stage seats into the scout's cache.

```sh
uv run tft prefetch <the stage page's address> \
  --me "<your display name>" --riot-id "<your display name>=<name>#<tag>"
```

- **A field takes hours.** A personal key reads about 3,000 requests an hour on one region, and
  a player costs up to 31. The run prints its upper bound first.
- **It reads breadth-first.** It searches every name, then reads each found player's newest 10
  games, highest ranked first. It then guesses tags for the names the search missed, and reads
  everyone's games up to `--games`. A run stopped at any point leaves every player partly read.
- **A stopped run resumes.** Run the same command again, and it skips every account, match list
  and match the cache holds.
- **It ends with two lists.** The first names each player nothing found, whose `--riot-id` the
  scout then needs. The second names each player whose name search, account or matches failed to
  load, which a rerun retries. It guesses a name that met a failing account again after a day.
- **Stop it before you scout.** Two processes on one key push each other into 429 responses.

## Run it unattended

`tft refresh` is the unattended run. It builds the page from the matches the store holds, then
crawls and builds again once a cycle. A cycle lasts `--minutes`, an hour unless told otherwise.
After each crawl it deletes matches that started more than `--keep-days` ago, 30 unless told
otherwise, so the store stops growing.

The image runs it. CI builds and proves the image on every commit, and publishes
`ghcr.io/danielh2018/tft-assistant` when a version tag such as `v0.2.0` is pushed, tagged
`0.2.0` and `latest`.

```sh
docker run -e RIOT_API_KEY -v tft-data:/data ghcr.io/danielh2018/tft-assistant
```

| | |
|---|---|
| `/data` | The one directory the run writes: the match store, the static-data cache and the page under `site/`. `TFT_STATE_DIR` names it. |
| `RIOT_API_KEY` | The key, given at run time. The image holds none. |
| User | The image runs as user 10001 and works as any other user that can write `/data`. |
| Serving | The run serves nothing. Any static file server pointed at `/data/site` serves the page. `tft serve --site /data/site` serves it too, and keeps the notes a reader writes on it under `/data/keep`, beside the comp ids the notes are keyed by. That directory is the one thing here no API gives back, so back it up. The server checks nobody's identity: put it behind a login. |

## Riot's terms

This project runs on a personal API key, which Riot issues for private use. The source is
public; a deployment of it is not open to the public.

TFT Assistant isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot
Games or anyone officially involved in producing or managing Riot Games properties. Riot Games,
and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
