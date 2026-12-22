// The Explorer tab: how units, items and traits do on the boards that pass its filters.

import { EXPLORE_COLUMNS, explored, loadExplorer, tally } from "js/explorer-boards.js";
import { boardPasses, exploreCondition } from "js/explorer-filters.js";
import { ADJ_TIP, deltaCell } from "js/figures.js";
import { renderFilters } from "js/filter-box.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { KINDS } from "js/items.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { itemName, traitName, unitOf } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { itemIcon, traitCard, unitTile } from "js/tiles.js";

Object.assign(state, { exploreFilters: [], exploreFilter: "", exploreSort: "play", exploreAscending: false, exploreHolder: true, exploreKind: "craftable" });
// A row needs this many boards and this share of the boards that pass, so one board does not
// read as a 1.00 average.
const EXPLORE_BOARDS = 20;
const EXPLORE_SHARE = 0.005;
const EXPLORE_ROWS = 40;
// `holder` limits the items to the ones that unit holds, and `starred` is the unit whose star
// levels are counted.
function exploreStats(boards, holder, starred) {
  const levels = new Map();
  const all = new Map();
  const units = new Map();
  const items = new Map();
  const traits = new Map();
  for (const board of boards) {
    tally(all, "all", board);
    for (const id of new Set(board.units.map((unit) => unit.id))) tally(units, id, board);
    const held = new Set(board.units.filter((unit) => !holder || unit.id === holder).flatMap((unit) => unit.items));
    for (const item of held) tally(items, item, board);
    for (const [trait, at] of board.traits) tally(traits, `${at} ${trait}`, board);
    for (const stars of new Set(board.units.filter((unit) => unit.id === starred).map((unit) => unit.stars))) tally(levels, stars, board);
  }
  return { all: all.get("all") || [0, 0, 0, 0, 0], units, items, traits, levels };
}
// One table of the explorer. `show` gives a row's picture and name, and `ask` the filter a click adds.
function exploreTable(title, counts, total, show, ask) {
  const overall = total[1] / total[0];
  // An adjusted average is a distance from the boards of the same level, shown from the average of every board.
  const base = explored.get(snap().explorer).overall;
  const floor = Math.max(EXPLORE_BOARDS, EXPLORE_SHARE * total[0]);
  const order = EXPLORE_COLUMNS.find(([key]) => key === state.exploreSort)[2];
  const rows = [...counts]
    .filter(([, row]) => row[0] >= floor)
    .sort((a, b) => (state.exploreAscending ? -1 : 1) * order(a, b))
    .slice(0, EXPLORE_ROWS)
    .map(([key, row]) => {
      const avg = row[1] / row[0];
      const apart = avg - overall;
      return `<tr data-explore="${esc(ask(key))}" ${tipOf(`On ${row[0].toLocaleString()} of these ${total[0].toLocaleString()} boards.`, "Click to add it to the filters.")}>
        <td><span class="explore-name">${show(key)}</span></td>
        <td>${pct(row[0] / total[0])}</td>
        <td>${avg.toFixed(2)}</td><td class="adj">${(base + row[4] / row[0]).toFixed(2)}</td>${deltaCell(apart)}
        <td>${pct(row[2] / row[0])}</td><td>${pct(row[3] / row[0])}</td></tr>`;
    });
  const head = EXPLORE_COLUMNS.map(([key, label]) => {
    const arrow = key === state.exploreSort ? `<span class="arrow">${state.exploreAscending ? "▲" : "▼"}</span>` : "";
    const tip = key === "delta" ? tipOf("The average placement less that of all these boards.") : key === "adj" ? tipOf(ADJ_TIP) : "";
    return `<th class="${key === "adj" ? "adj" : ""} ${key === state.exploreSort ? "sorted" : ""}" ${tip}><button data-explore-sort="${key}">${label}${arrow}</button></th>`;
  }).join("");
  return `<table class="explore-table"><caption>${title}</caption><thead><tr><th></th>${head}</tr></thead>
    <tbody>${rows.join("") || `<tr><td colspan="7" class="note">Nothing is on ${Math.ceil(floor)} of these boards.</td></tr>`}</tbody></table>`;
}

export function renderExplorer() {
  showTip(null);
  loadExplorer();
  const s = snap();
  const boards = explored.get(s.explorer);
  const help = "Type a filter in the box and press Enter. A filter is one of:\na unit: sivir\nan item: infinity edge\na trait, with a count if you want one: elderwood, 4 elderwood\na level: level 8\na unit at a star level: 3 star sivir\na unit that holds an item: sivir: infinity edge\nEvery filter has to pass. A click on a row adds it as a filter, and a click on a column sorts by it.";
  const shell = (body) => `<div id="sheet"><header><h1>${MAXIMIZE} Explorer <span class="info" tabindex="0" ${tipOf(help)}>i</span></h1></header>${body}</div>`;
  if (!Array.isArray(boards)) {
    const why = !s.explorer
      ? "This page was built without its boards."
      : boards === "failed"
        ? "The boards did not load. A page opened from a file cannot load them: the explorer needs the page's server."
        : "Loading the boards…";
    el("explore").innerHTML = "";
    el("detail").innerHTML = shell(`<p class="empty">${why}</p>`);
    return;
  }
  const conditions = [...state.exploreFilters, state.exploreFilter].map(exploreCondition).filter(Boolean);
  const passing = boards.filter((board) => conditions.every((condition) => boardPasses(board, condition)));
  // With one unit in the filters, the items table can list what that unit holds.
  const one = [...new Set(conditions.filter((condition) => condition.kind === "unit" || condition.kind === "holds").map((condition) => condition.unit))];
  const holder = one.length === 1 && state.exploreHolder ? one[0] : null;
  const { all, units, items, traits, levels } = exploreStats(passing, holder, one.length === 1 ? one[0] : null);
  // A unit the filters name is on every board that passes, so its row would say nothing.
  for (const id of one) units.delete(id);
  const whose = one.length === 1
    ? `<label class="switch" ${tipOf("On: only the items that unit holds. Off: the items any unit on the board holds.")}><input id="explore-holder" type="checkbox" ${state.exploreHolder ? "checked" : ""}><i></i>Items on ${esc(unitOf(one[0]).name)} only</label>`
    : "";
  const traitOf = (key) => key.slice(key.indexOf(" ") + 1);
  // The two long tables fill the page. The short ones go under the figures in the list pane,
  // which is otherwise empty below them.
  const short = `${one.length === 1 ? exploreTable(`${esc(unitOf(one[0]).name)} by stars`, levels, all, (stars) => `${unitTile(one[0], "s")}${"★".repeat(stars)}`, (stars) => `${stars} star ${unitOf(one[0]).name}`) : ""}
    ${exploreTable("Traits", traits, all, (key) => ((s.traits[traitOf(key)] || {}).icon ? `<img src="${esc(s.traits[traitOf(key)].icon)}" alt="" ${traitCard(traitOf(key), { count: parseInt(key, 10) })}>${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}` : `${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}`), (key) => `${parseInt(key, 10)} ${traitName(traitOf(key))}`)}`;
  el("explore").innerHTML = all[0]
    ? `<p class="big">${all[0].toLocaleString()} boards</p>
       <p class="note">of ${boards.length.toLocaleString()} in ${esc(s.label)}: ${pct(all[0] / boards.length)}</p>
       <dl><dt>Average placement</dt><dd>${(all[1] / all[0]).toFixed(2)}</dd><dt>Top 4</dt><dd>${pct(all[2] / all[0])}</dd><dt>Win</dt><dd>${pct(all[3] / all[0])}</dd></dl>${whose}${short}`
    : `<p class="big">No board</p><p class="note">No board of ${boards.length.toLocaleString()} passes every filter.</p>`;
  // The kind buttons of the Items tab's stats. An item too rare for a row there is under "Other".
  const kindOf = new Map((s.item_stats || []).map((stat) => [stat.item, stat.kind]));
  const ofKind = new Map([...items].filter(([item]) => state.exploreKind === null || (kindOf.get(item) || "other") === state.exploreKind));
  const kindButtons = `<span class="stat-kinds">${KINDS.map(([kind, label]) => `<button data-explore-kind="${kind || ""}" class="${kind === state.exploreKind ? "on" : ""}">${label}</button>`).join("")}</span>`;
  const tables = all[0]
    ? `<div class="explore-tables">
        ${exploreTable("Units", units, all, (id) => `${unitTile(id, "s")}<span class="row-name">${esc(unitOf(id).name)}</span>`, (id) => unitOf(id).name)}
        ${exploreTable(`${holder ? `Items on ${esc(unitOf(holder).name)}` : "Items"}${kindButtons}`, ofKind, all, (item) => `${itemIcon(item)}<span class="row-name">${itemName(item)}</span>`, (item) => (holder ? `${unitOf(holder).name}: ${itemName(item)}` : itemName(item)))}
      </div>`
    : `<p class="empty">Remove a filter to see boards.</p>`;
  el("detail").innerHTML = shell(tables);
  fitWidth();
}

// The explorer: a click on a row adds it to the filters, and a click on a column sorts by it.
// Its tables are in the page and in the list pane.
function exploreClick(event) {
  if (state.view !== "explorer") return;
  const row = event.target.closest("[data-explore]");
  const sort = event.target.closest("[data-explore-sort]");
  const kind = event.target.closest("[data-explore-kind]");
  if (kind) {
    state.exploreKind = kind.dataset.exploreKind || null;
    renderExplorer();
  } else if (sort) {
    state.exploreAscending = sort.dataset.exploreSort === state.exploreSort && !state.exploreAscending;
    state.exploreSort = sort.dataset.exploreSort;
    renderExplorer();
  } else if (row && !state.exploreFilters.includes(row.dataset.explore)) {
    state.exploreFilters.push(row.dataset.explore);
    renderFilters();
  }
}
export function startExplorer() {
  for (const pane of ["detail", "explore"]) el(pane).addEventListener("click", exploreClick);
  el("explore").addEventListener("change", (event) => {
    if (event.target.id !== "explore-holder") return;
    state.exploreHolder = event.target.checked;
    renderExplorer();
  });
}
