"""The scout report as one self-contained HTML page: no script, no request beyond the file."""

from __future__ import annotations

from html import escape

from tft_assistant.scout.report import (
    POOL_SHARE,
    Contest,
    Profile,
    Report,
    Seat,
    rank_text,
)

_STYLE = """
:root { --bg:#f7f7f5; --card:#fff; --ink:#1d1d1f; --muted:#6b6b70; --line:#e2e2e0; --accent:#2f6fde;
  --good:#1f8a4c; --mid:#b7791f; --bad:#c0392b; --chip:#eef1f6; }
@media (prefers-color-scheme: dark) { :root { --bg:#141416; --card:#1e1e22; --ink:#ececef; --muted:#9a9aa2;
  --line:#2f2f35; --accent:#7aa7ff; --good:#4cc38a; --mid:#e0b050; --bad:#ef6b5b; --chip:#2a2d36; } }
* { box-sizing:border-box; }
body { margin:0; padding:24px 16px 48px; background:var(--bg); color:var(--ink);
  font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:1180px; margin:0 auto; }
h1 { font-size:24px; margin:0 0 4px; } h2 { font-size:18px; margin:32px 0 12px; }
h3 { font-size:17px; margin:0; } .muted { color:var(--muted); } .small { font-size:13px; }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(340px, 1fr)); gap:16px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }
.card.me { border-color:var(--accent); }
.style { font-weight:600; margin:8px 0; }
.stats { display:flex; flex-wrap:wrap; gap:6px 16px; margin:8px 0; font-size:14px; }
.stats b { font-variant-numeric:tabular-nums; }
.recent { display:flex; gap:4px; margin:6px 0 10px; }
.p { width:22px; height:22px; border-radius:5px; display:grid; place-items:center; font-size:12px;
  font-weight:700; color:#fff; }
.p1, .p2 { background:var(--good); } .p3, .p4 { background:#5b9e6f; } .p5, .p6 { background:var(--mid); }
.p7, .p8 { background:var(--bad); }
table { width:100%; border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums; }
th, td { text-align:left; padding:4px 6px; border-bottom:1px solid var(--line); vertical-align:top; }
th { color:var(--muted); font-weight:500; } td.n, th.n { text-align:right; white-space:nowrap; }
.chips { display:flex; flex-wrap:wrap; gap:4px; margin:6px 0; }
.chip { background:var(--chip); border-radius:999px; padding:2px 9px; font-size:12px; }
.chip.me { outline:2px solid var(--accent); }
.badge { display:inline-block; font-size:11px; padding:1px 7px; border-radius:999px;
  background:var(--mid); color:#fff; margin-left:6px; vertical-align:2px; }
.better { color:var(--good); } .worse { color:var(--bad); }
details { margin-top:6px; font-size:13px; } summary { cursor:pointer; color:var(--muted); }
.label { font-size:12px; color:var(--muted); margin-top:10px; text-transform:uppercase; letter-spacing:.04em; }
"""


def _pct(share: float) -> str:
    return f"{share:.0%}"


def _vs_meta(play_avg: float, meta_avg: float | None) -> str:
    if meta_avg is None:
        return '<span class="muted">off-meta</span>'
    better = play_avg < meta_avg - 0.25
    worse = play_avg > meta_avg + 0.25
    css = "better" if better else "worse" if worse else "muted"
    return f'<span class="{css}">{meta_avg:.2f}</span>'


def _chips(pairs: tuple[tuple[str, int], ...], games: int) -> str:
    return "".join(
        f'<span class="chip">{escape(name)} · {_pct(count / games)}</span>'
        for name, count in pairs
    )


def _profile(profile: Profile) -> str:
    who = profile.identity
    guess = ""
    if who.guessed:
        others = "".join(f"<li>{escape(other)}</li>" for other in who.others)
        guess = '<span class="badge">guessed ID</span>'
        if others:
            guess += f"<details><summary>{len(who.others)} other accounts matched</summary><ul>{others}</ul></details>"
    head = (
        f'<div class="muted small">{escape(who.riot_id)} · {escape(who.platform)}{guess}</div>'
        f'<div class="small">{escape(rank_text(who.rank))}</div>'
    )
    if not profile.games:
        return head + '<p class="style">No ranked games this set</p>'
    recent = "".join(f'<span class="p p{p}">{p}</span>' for p in profile.recent)
    rows = "".join(
        f"<tr><td>{escape(c.name)}</td><td class='n'>{c.games}</td><td class='n'>{c.avg_placement:.2f}</td>"
        f"<td class='n'>{_pct(c.top4)}</td><td class='n'>{_vs_meta(c.avg_placement, c.meta_avg)}</td></tr>"
        for c in profile.comps[:8]
    )
    more = len(profile.comps) - 8
    return (
        head
        + f'<p class="style">{escape(profile.style)}</p>'
        + '<div class="stats">'
        + f"<span><b>{profile.games}</b> games</span><span>avg <b>{profile.avg_placement:.2f}</b></span>"
        + f"<span>top 4 <b>{_pct(profile.top4)}</b></span><span>win <b>{_pct(profile.win_rate)}</b></span>"
        + f"<span>avg level <b>{profile.avg_level:.1f}</b></span>"
        + f"<span>off-meta <b>{_pct(profile.off_meta)}</b></span></div>"
        + f'<div class="label">Last {len(profile.recent)}, newest first</div><div class="recent">{recent}</div>'
        + '<table><tr><th>Comp</th><th class="n">Games</th><th class="n">Avg</th><th class="n">Top 4</th>'
        + f'<th class="n">Ladder avg</th></tr>{rows}</table>'
        + (
            f'<div class="muted small">and {more} more comps once each or so</div>'
            if more > 0
            else ""
        )
        + f'<div class="label">Traits played</div><div class="chips">{_chips(profile.traits, profile.games)}</div>'
        + f'<div class="label">Carries (3 items)</div><div class="chips">{_chips(profile.carries, profile.games)}</div>'
    )


def _seat(seat: Seat, *, me: bool = False) -> str:
    body = (
        _profile(seat.profile)
        if seat.profile
        else f'<p class="worse">{escape(seat.problem or "")}</p>'
    )
    return f'<section class="card{" me" if me else ""}"><h3>{escape(seat.display)}</h3>{body}</section>'


def _contests(contests: tuple[Contest, ...], me: str) -> str:
    shared = [
        c for c in contests if len(c.players) > 1 or any(p == me for p, _ in c.players)
    ]
    if not shared:
        return '<p class="muted">No comp sits in more than one player\'s pool.</p>'
    rows = "".join(
        f"<tr><td>{escape(c.comp)}</td><td class='n'>{len(c.players)}</td><td><div class='chips'>"
        + "".join(
            f'<span class="chip{" me" if name == me else ""}">{escape(name)} · {_pct(share)}</span>'
            for name, share in c.players
        )
        + "</div></td></tr>"
        for c in shared
    )
    return f'<table><tr><th>Comp</th><th class="n">Players</th><th>Who, with share of their games</th></tr>{rows}</table>'


def render(report: Report) -> str:
    lobby, me = report.lobby, report.me.display
    when = report.built_at.strftime("%Y-%m-%d %H:%M UTC")
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Lobby scout · {escape(lobby.heat)} station {lobby.station}</title><style>{_STYLE}</style></head>"
        f"<body><main><h1>Lobby scout · {escape(lobby.heat)}, station {lobby.station}</h1>"
        f'<div class="muted small">Up to {report.games} ranked games per player since '
        f"{report.since:%Y-%m-%d}. Comps are named after the page's “{escape(report.meta_label)}” comps; "
        f"“Ladder avg” is that comp's average placement there. Built {when}.</div>"
        f"<h2>Contested comps</h2>"
        f'<p class="muted small">A comp is in a player\'s pool when it is at least {POOL_SHARE:.0%} of their games. '
        f"Your chip is outlined.</p>{_contests(report.contests, me)}"
        f'<h2>Opponents</h2><div class="grid">{"".join(_seat(seat) for seat in report.opponents)}</div>'
        f'<h2>You, for comparison</h2><div class="grid">{_seat(report.me, me=True)}</div>'
        f"</main></body></html>"
    )
