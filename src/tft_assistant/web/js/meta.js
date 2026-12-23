// The Meta tab.

import { nameOf } from "js/edits.js";
import { hoursAgo, windowText } from "js/figures.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { section } from "js/sections.js";
import { SNAPSHOTS } from "js/state.js";
import { unitTile } from "js/tiles.js";

// The meta read of the live patch: its strongest comps, and the comps whose play rate clearly
// moved, against the previous patch or, without one, over the patch's last days. The build puts
// the read on the live patch's snapshot alone, so the tab shows it whatever the list selects.
export function renderMeta() {
  showTip(null);
  const index = SNAPSHOTS.findIndex((s) => s.meta);
  if (index < 0) {
    el("meta").innerHTML = "";
    el("detail").innerHTML = `<p class="empty">${MAXIMIZE} The live patch has too few boards for a meta read.</p>`;
    return;
  }
  const s = SNAPSHOTS[index];
  const { meta } = s;
  const byId = new Map(s.comps.map((comp) => [comp.id, comp]));
  const signed = (value, digits) => `${value >= 0 ? "+" : "−"}${Math.abs(value).toFixed(digits)}`;
  const name = (comp) => `<span class="plays" data-open="${comp.id}" data-snapshot="${index}" ${tipOf(nameOf(comp), "Click to open the comp.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>`;
  const figures = (comp) =>
    `<td class="num">${comp.avg_placement.toFixed(2)}</td><td class="num">${pct(comp.top4)}</td><td class="num">${(comp.share * 100).toFixed(1)}%</td>`;
  const table = (rows, extra = "") =>
    `<table class="explore-table meta-table"><thead><tr><th>Comp</th><th>Core</th><th>Avg</th><th>Top 4</th><th>Play</th>${extra}</tr></thead><tbody>${rows}</tbody></table>`;
  const row = (comp, cells = "") => `<tr><td>${name(comp)}</td><td class="meta-core">${comp.core.map((id) => unitTile(id, "s")).join("")}</td>${figures(comp)}${cells}</tr>`;
  const moved = (moves) =>
    moves.length
      ? table(
          moves
            .filter((move) => byId.has(move.id))
            .map((move) => {
              const avg = move.avg_change === null ? "" : `<span class="${move.avg_change <= -0.05 ? "good" : move.avg_change >= 0.05 ? "bad" : ""}">${signed(move.avg_change, 2)}</span>`;
              return row(byId.get(move.id), `<td class="num">${signed(move.share_change * 100, 1)}</td><td class="num">${avg}</td>`);
            })
            .join(""),
          `<th>Play Δ</th><th>Avg Δ</th>`,
        )
      : `<p class="note">${meta.baseline.kind === "none" ? "No comp has a trend: these matches span too little time to compare." : "No comp's play rate moved beyond noise."}</p>`;
  const span = windowText(s.recent_days);
  const against = {
    patch: () => `Against ${esc(meta.baseline.label)}.`,
    trend: () => `The last ${span} of the patch against the ${span} before, because the set has no earlier patch with enough boards.`,
    none: () => "The set has no earlier patch with enough boards, and the patch's matches span too little time for a trend.",
  }[meta.baseline.kind]();
  // A build before 0.2.55 names no rare comps.
  const rare = new Set(meta.rare || []);
  const strong = meta.strongest.filter((id) => byId.has(id));
  const rows = (ids) => ids.map((id) => row(byId.get(id))).join("");
  const divider = rare.size ? `<tr class="divider"><td colspan="5">Rarely played</td></tr>` : "";
  const strongest = rows(strong.filter((id) => !rare.has(id))) + divider + rows(strong.filter((id) => rare.has(id)));
  const fresh = meta.new.filter((id) => byId.has(id)).map((id) => row(byId.get(id))).join("");
  el("meta").innerHTML = strongest
    ? table(strongest).replace("<thead>", `<caption>Strongest comps <span class="info" tabindex="0" ${tipOf("The comps of tier S and A, the best average placement first. The rarely played ones come after the others: few boards make an average less certain.")}>i</span></caption><thead>`)
    : `<p class="note">No comp places at tier A or better.</p>`;
  el("detail").innerHTML = `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>Meta read · Patch ${esc(meta.patch)}</h1></div>
      <p class="stats">${s.boards.toLocaleString()} boards${s.newest_match ? ` · newest match ${hoursAgo(s.newest_match)}` : ""} · <a href="${esc(meta.notes)}" target="_blank" rel="noopener">Riot's patch notes</a></p>
      <p class="note">${against}</p></header>
    ${section("Rising comps", moved(meta.risers), { info: "The comps whose play rate rose most, among those whose change is beyond noise.\nPlay Δ is points of play rate, Avg Δ the change in average placement: a negative one places better." })}
    ${section("Falling comps", moved(meta.fallers), { info: "The comps whose play rate fell most, among those whose change is beyond noise." })}
    ${fresh ? section("New comps", table(fresh), { info: `Comps the clustering finds on this patch and did not find on ${meta.baseline.label}.` }) : ""}
  </div>`;
  fitWidth();
}
