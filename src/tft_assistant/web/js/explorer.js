// The Explorer tab: how units, items and traits do on the boards that pass its filters.

import { columnCells, columnHeadings, columnOrder, explored, loadedBoards, loadExplorer, Tally } from "js/explorer-boards.js";
import { boardTest, exploreCondition, explorerName } from "js/explorer-filters.js";
import { renderFilters } from "js/filter-box.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { KINDS } from "js/items.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { itemName, traitName } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { itemIcon, traitCard, unitTile } from "js/tiles.js";

Object.assign(state, { exploreFilters: [], exploreFilter: "", exploreSort: "play", exploreAscending: false, exploreHolder: true, exploreKind: "craftable" });
// A row needs this many boards and this share of the boards that pass, so one board does not
// read as a 1.00 average.
const EXPLORE_BOARDS = 20;
const EXPLORE_SHARE = 0.005;
const EXPLORE_ROWS = 40;
// The tallies of the boards that pass every condition. `holder` limits the items to the ones that
// unit holds, and `starred` is the unit whose star levels are counted.
function exploreStats(boards, conditions, holder, starred) {
  const tests = conditions.map((condition) => boardTest(boards, condition));
  const all = new Tally(boards, 1);
  const units = new Tally(boards, boards.units.length);
  const items = new Tally(boards, boards.items.length);
  const traits = new Tally(boards, boards.traits.length);
  const levels = new Tally(boards, 64);
  const holding = holder === null ? null : boards.units.indexOf(holder);
  const counted = boards.units.indexOf(starred);
  const { unitsAt, unit, stars, itemsAt, item, traitsAt, trait } = boards;
  for (let board = 0; board < boards.count; board += 1) {
    if (!tests.every((passes) => passes(board))) continue;
    all.add(0, board);
    for (let at = unitsAt[board]; at < unitsAt[board + 1]; at += 1) {
      units.add(unit[at], board);
      if (unit[at] === counted) levels.add(stars[at], board);
      if (holding !== null && unit[at] !== holding) continue;
      for (let held = itemsAt[at]; held < itemsAt[at + 1]; held += 1) items.add(item[held], board);
    }
    for (let at = traitsAt[board]; at < traitsAt[board + 1]; at += 1) traits.add(trait[at], board);
  }
  return {
    all: all.row(0),
    units: units.byKey((number) => boards.units[number]),
    items: items.byKey((number) => boards.items[number]),
    traits: traits.byKey((number) => `${boards.traits[number][1]} ${boards.traits[number][0]}`),
    levels: levels.byKey((number) => number),
  };
}
// The tallies of every board, which the build made, so the tab opens before the boards are here.
function openingStats() {
  const { all, units, items, traits } = snap().explorer_opening;
  const rows = (table) => new Map(Object.entries(table));
  return { all, units: rows(units), items: rows(items), traits: rows(traits), levels: new Map() };
}
// One table of the explorer. `show` gives a row's picture and name, and `ask` the filter a click adds.
function exploreTable(title, counts, total, show, ask) {
  const floor = Math.max(EXPLORE_BOARDS, EXPLORE_SHARE * total[0]);
  const order = columnOrder(state.exploreSort);
  const rows = [...counts]
    .filter(([, row]) => row[0] >= floor)
    .sort((a, b) => (state.exploreAscending ? -1 : 1) * order(a, b))
    .slice(0, EXPLORE_ROWS)
    .map(
      ([key, row]) => `<tr data-explore="${esc(ask(key))}" ${tipOf(`On ${row[0].toLocaleString()} of these ${total[0].toLocaleString()} boards.`, "Click to add it to the filters.")}>
        <td><span class="explore-name">${show(key)}</span></td>
        ${columnCells(row, total)}</tr>`,
    );
  const head = columnHeadings("data-explore-sort", state.exploreSort, state.exploreAscending, "all these boards");
  return `<table class="explore-table"><caption>${title}</caption><thead><tr><th></th>${head}</tr></thead>
    <tbody>${rows.join("") || `<tr><td colspan="7" class="note">Nothing is on ${Math.ceil(floor)} of these boards.</td></tr>`}</tbody></table>`;
}

export function renderExplorer() {
  showTip(null);
  loadExplorer();
  const s = snap();
  const boards = loadedBoards();
  const conditions = [...state.exploreFilters, state.exploreFilter].map(exploreCondition).filter(Boolean);
  const help = "Type a filter in the box and press Enter. A filter is one of:\na unit: sivir\nan item: infinity edge\na trait, with a count if you want one: elderwood, 4 elderwood\na level: level 8\na unit at a star level: 3 star sivir\na unit that holds an item: sivir: infinity edge\nEvery filter has to pass. A click on a row adds it as a filter, and a click on a column sorts by it.";
  const shell = (body) => `<div id="sheet"><header><h1>${MAXIMIZE} Explorer <span class="info" tabindex="0" ${tipOf(help)}>i</span></h1></header>${body}</div>`;
  const failed = explored.get(s.explorer) === "failed";
  if (failed || !s.explorer || (conditions.length && !boards)) {
    const why = !s.explorer
      ? "This page was built without its boards."
      : failed
        ? location.protocol === "file:"
          ? "The boards did not load. A page opened from a file cannot load them: the explorer needs the page's server."
          : "The boards did not load. Reload the page: a newer build may have replaced them."
        : "Loading the boards…";
    el("explore").innerHTML = "";
    el("detail").innerHTML = shell(`<p class="empty">${why}</p>`);
    return;
  }
  // With one unit in the filters, the items table can list what that unit holds.
  const one = [...new Set(conditions.filter((condition) => condition.kind === "unit" || condition.kind === "holds").map((condition) => condition.unit))];
  const holder = one.length === 1 && state.exploreHolder ? one[0] : null;
  const { all, units, items, traits, levels } = conditions.length ? exploreStats(boards, conditions, holder, one[0]) : openingStats();
  // A unit the filters name is on every board that passes, so its row would say nothing.
  for (const id of one) units.delete(id);
  const whose = one.length === 1
    ? `<label class="switch" ${tipOf("On: only the items that unit holds. Off: the items any unit on the board holds.")}><input id="explore-holder" type="checkbox" ${state.exploreHolder ? "checked" : ""}><i></i>Items on ${esc(explorerName(one[0]))} only</label>`
    : "";
  const every = s.explorer_opening.all[0];
  const traitOf = (key) => key.slice(key.indexOf(" ") + 1);
  // The two long tables fill the page. The short ones go under the figures in the list pane,
  // which is otherwise empty below them.
  const short = `${one.length === 1 ? exploreTable(`${esc(explorerName(one[0]))} by stars`, levels, all, (stars) => `${unitTile(one[0], "s")}${"★".repeat(stars)}`, (stars) => `${stars} star ${explorerName(one[0])}`) : ""}
    ${exploreTable("Traits", traits, all, (key) => ((s.traits[traitOf(key)] || {}).icon ? `<img src="${esc(s.traits[traitOf(key)].icon)}" alt="" ${traitCard(traitOf(key), { count: parseInt(key, 10) })}>${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}` : `${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}`), (key) => `${parseInt(key, 10)} ${traitName(traitOf(key))}`)}`;
  el("explore").innerHTML = all[0]
    ? `<p class="big">${all[0].toLocaleString()} boards</p>
       <p class="note">of ${every.toLocaleString()} in ${esc(s.label)}: ${pct(all[0] / every)}</p>
       <dl><dt>Average placement</dt><dd>${(all[1] / all[0]).toFixed(2)}</dd><dt>Top 4</dt><dd>${pct(all[2] / all[0])}</dd><dt>Win</dt><dd>${pct(all[3] / all[0])}</dd></dl>${whose}${short}`
    : `<p class="big">No board</p><p class="note">No board of ${every.toLocaleString()} passes every filter.</p>`;
  // The kind buttons of the Items tab's stats. An item too rare for a row there is under "Other".
  const kindOf = new Map((s.item_stats || []).map((stat) => [stat.item, stat.kind]));
  const ofKind = new Map([...items].filter(([item]) => state.exploreKind === null || (kindOf.get(item) || "other") === state.exploreKind));
  const kindButtons = `<span class="stat-kinds">${KINDS.map(([kind, label]) => `<button data-explore-kind="${kind || ""}" class="${kind === state.exploreKind ? "on" : ""}">${label}</button>`).join("")}</span>`;
  const tables = all[0]
    ? `<div class="explore-tables">
        ${exploreTable("Units", units, all, (id) => `${unitTile(id, "s")}<span class="row-name">${esc(explorerName(id))}</span>`, explorerName)}
        ${exploreTable(`${holder ? `Items on ${esc(explorerName(holder))}` : "Items"}${kindButtons}`, ofKind, all, (item) => `${itemIcon(item)}<span class="row-name">${esc(itemName(item))}</span>`, (item) => (holder ? `${explorerName(holder)}: ${itemName(item)}` : itemName(item)))}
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
