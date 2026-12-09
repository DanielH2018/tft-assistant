# TFT Assistant

A personal second-monitor reference for Teamfight Tactics. It crawls ranked matches from
Riot's API, derives comps, item groups and early-game plans from the final boards, and builds
static pages that put one comp's core, flex packages, items and unlock conditions on one
screen.

[docs/plan.md](docs/plan.md) holds the design and the slice order.

## Status

Slice 1, the comps view. `tft build` writes one self-contained page: a comp list beside a detail
pane with the comp's core, flex packages, traits, item priority and default board. The Meta
tab reads the live patch: its strongest comps, and the comps whose play rate moved against the
previous patch, or over the patch's last 3 days when the calendar has no previous patch.
[docs/slice-0-findings.md](docs/slice-0-findings.md) records what the feasibility spike measured.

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
  the page keeps its scroll and selection. A changed `app.js` or `index.html` reloads the page,
  which keeps its tab and toggles in the browser's storage.
- **What does not.** A change to the analysis, such as `snapshot.py` or `comp_detail.py`,
  changes the snapshots, and those come from the source. Run `tft build` for that.
- **Where the rest comes from.** The icons and the Explorer's board files come from the source.
  It needs no Riot key.
- **The notes stay here.** Notes written on the dev page go to a scratch store, which is gone
  when `tft dev` stops. The dev page starts with no notes, and the source's notes stay untouched.
- **It listens on 127.0.0.1 unless `--host` names another address.** Its API checks nobody's
  identity, so another address belongs behind a login or a firewall. To open a loopback one
  from another machine, forward the port: `ssh -L 8766:127.0.0.1:8766 <host>`.

## Scout a tournament lobby

`tft scout` writes one HTML report on the players of your lobby on a competetft.com stage. It
reads each player's newest ranked games of the set from Riot's API. It names every board after
the comps of a running `tft serve`, so the report uses the page's comp names.

```sh
uv run tft scout https://competetft.com/en-US/tournament/<id>/stage/<id> \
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
  tactics.tools' player search, which finds a name without its tag on your own platform. The
  search matches loosely, and its API is undocumented, so a failed search counts as no answer.
  When the search finds no ranked account, the scout tries each name, and the name without a
  leading team tag, with common tags. It passes over accounts unranked this set, then keeps the
  one in your own region, then the highest ranked.
- **A guess is marked.** A card marks a guessed ID and lists the other accounts the guess
  found. A player with no ranked game this set gets a card that says no one was found. To give
  an ID, pass `--riot-id "<display name>=<name>#<tag>"`, once per player. Pass your own the
  same way, because the search runs on your account's platform. An in-person lobby shows
  every Riot ID once the first game loads, so a rerun between games can use them.
- **A rerun is cheap.** The chosen IDs and every match read stay under
  `~/.cache/tft-assistant/scout`, or `$TFT_STATE_DIR/scout`, so a rerun reads only new players
  and new games. A first run on a personal key takes several minutes: each player costs about
  15 account lookups and up to 60 match reads.
- **The report names real players.** It runs on a personal key, which Riot's terms bar from
  public use, so keep the report private, as the page is.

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
