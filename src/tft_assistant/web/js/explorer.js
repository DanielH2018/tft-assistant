// The Explorer tab: how units, items and traits do on the boards that pass its filters.

import { columnCells, columnHeadings, columnOrder, explored, fromTheRest, loadedBoards, loadExplorer, Tally } from "js/explorer-boards.js";
import { boardTest, exploreCondition } from "js/explorer-filters.js";
import { signed } from "js/figures.js";
import { keepFilter } from "js/filter-box.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, redraw, tipOf } from "js/html.js";
import { KINDS } from "js/items.js";
import { fitWidth } from "js/layout.js";
import { itemName, traitName, unitName } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { itemIcon, traitCard, unitTile } from "js/tiles.js";

Object.assign(state, { exploreFilters: [], exploreFilter: "", exploreSort: "play", exploreAscending: false, exploreHolder: true, exploreKind: "craftable" });
// `exploreTable` is the table whose button was clicked, `exploreFloor` the fewest boards a row needs, which the
// browser keeps, and `exploreWhole` the tables that show every row.
Object.assign(state, { exploreTable: "units", exploreSplit: false, exploreFind: "", exploreWhole: new Set() });
const EXPLORE_ROWS = 40;
const FLOORS = [20, 50, 100, 300, 500, 1000, 3000];
const FLOOR = 300;
const KEPT_FLOOR = "tft-assistant.explore-floor";
const keptFloor = Number(localStorage.getItem(KEPT_FLOOR));
state.exploreFloor = FLOORS.includes(keptFloor) ? keptFloor : FLOOR;
// No row can reach the minimum when fewer boards than that pass, so every row shows then.
const isWeak = (total) => total[0] < state.exploreFloor;
const rowFloor = (total) => (isWeak(total) ? 1 : state.exploreFloor);
// The tallies of the boards that pass every condition. `holders` limits the items to the ones those
// units hold and counts each unit's own, under a key such as "Unit|Item". `starred` is the unit whose star levels are counted, and `split` counts each star level
// of a unit on its own, under a key such as "2 Unit".
function exploreStats(boards, conditions, holders, starred, split) {
  const tests = conditions.map((condition) => boardTest(boards, condition));
  const all = new Tally(boards, 1);
  const units = new Tally(boards, boards.units.length * 8);
  const items = new Tally(boards, boards.items.length * Math.max(1, holders.length));
  const traits = new Tally(boards, boards.traits.length);
  const levels = new Tally(boards, 64);
  const finishes = new Array(8).fill(0);
  const places = boards.units.map((id) => holders.indexOf(id));
  const counted = boards.units.indexOf(starred);
  const { unitsAt, unit, stars, itemsAt, item, traitsAt, trait } = boards;
  for (let board = 0; board < boards.count; board += 1) {
    if (!tests.every((passes) => passes(board))) continue;
    all.add(0, board);
    finishes[boards.placement[board] - 1] += 1;
    for (let at = unitsAt[board]; at < unitsAt[board + 1]; at += 1) {
      units.add(unit[at] * 8 + (split ? stars[at] : 0), board);
      if (unit[at] === counted) levels.add(stars[at], board);
      const place = holders.length ? places[unit[at]] : 0;
      if (place < 0) continue;
      for (let held = itemsAt[at]; held < itemsAt[at + 1]; held += 1) items.add(place * boards.items.length + item[held], board);
    }
    for (let at = traitsAt[board]; at < traitsAt[board + 1]; at += 1) traits.add(trait[at], board);
  }
  return {
    all: all.row(0),
    finishes,
    units: units.byKey((number) => `${split ? `${number % 8} ` : ""}${boards.units[number >> 3]}`),
    items: items.byKey((number) => (holders.length ? `${holders[Math.floor(number / boards.items.length)]}|` : "") + boards.items[number % boards.items.length]),
    traits: traits.byKey((number) => `${boards.traits[number][1]} ${boards.traits[number][0]}`),
    levels: levels.byKey((number) => number),
  };
}
// The last count, which a sort or a search of the tables reads again.
let counted = {};
function statsOf(boards, ...asked) {
  const key = JSON.stringify(asked);
  if (counted.boards !== boards || counted.key !== key) counted = { boards, key, stats: exploreStats(boards, ...asked) };
  return counted.stats;
}
// The units that the conditions name, each once.
const unitsNamed = (conditions) => [...new Set(conditions.map((condition) => condition.unit).filter(Boolean))];
// The one of `units` whose row for the item has the best delta in the items table under these conditions, or
// null when none of them holds it. A unit on too few boards for a row comes after the ones that have one.
export function mostHelped(item, units, conditions) {
  const named = unitsNamed(conditions);
  const { all, items } = statsOf(loadedBoards(), conditions, named, named[0], state.exploreSplit);
  const apart = fromTheRest(all);
  const isThin = (row) => row[0] < rowFloor(all);
  const rows = units.map((unit) => [unit, items.get(`${unit}|${item}`)]).filter(([, row]) => row);
  rows.sort(([, a], [, b]) => isThin(a) - isThin(b) || apart(a) - apart(b) || b[0] - a[0]);
  return rows.length ? rows[0][0] : null;
}
// The tallies of every board, which the build made, so the tab opens before the boards are here.
function openingStats() {
  const { all, units, items, traits } = snap().explorer_opening;
  const rows = (table) => new Map(Object.entries(table));
  return { all, units: rows(units), items: rows(items), traits: rows(traits), levels: new Map() };
}
// How far a figure of the boards that pass is from the same figure of every board. `good` is the sign of a
// better one, and a difference that rounds to nothing has no colour.
function fromEvery(apart, digits, unit, good) {
  const text = signed(apart, digits);
  const tone = Number(text) === 0 ? "note" : Math.sign(apart) === good ? "better" : "worse";
  return `<span class="${tone}" ${tipOf(`Against every board of the selection${unit && ", in percentage points"}.`)}>${text}${unit}</span>`;
}
// The boards that pass: how many, how they place beside every board, and how often they finish at each
// place. Without a filter they are every board, so there is nothing to compare and every place is as common.
function figuresHtml(all, every, finishes, unread, whose) {
  const share = (row, at) => row[at] / row[0];
  const figures = [
    ["Average placement", share(all, 1).toFixed(2), () => fromEvery(share(all, 1) - share(every, 1), 2, "", -1)],
    ["Top 4", pct(share(all, 2)), () => fromEvery((share(all, 2) - share(every, 2)) * 100, 0, "%", 1)],
    ["Win", pct(share(all, 3)), () => fromEvery((share(all, 3) - share(every, 3)) * 100, 0, "%", 1)],
  ];
  const most = finishes && Math.max(...finishes);
  const bars = finishes
    ? `<ol class="finishes">${finishes.map((boards, at) => `<li ${tipOf(`${boards.toLocaleString()} of these boards finished in place ${at + 1}.`)}>${pct(boards / all[0])}<i style="height:${((boards / most) * 46).toFixed(1)}px"></i>${at + 1}</li>`).join("")}</ol>`
    : "";
  return `<div class="explore-figures"><p class="big">${all[0].toLocaleString()} boards</p>
       <p class="note">of ${every[0].toLocaleString()} in ${esc(snap().label)}: ${pct(all[0] / every[0])}</p>${unread}
       <dl>${figures.map(([label, figure, against]) => `<dt>${label}</dt><dd>${figure}</dd><dd class="against">${finishes ? against() : ""}</dd>`).join("")}</dl>${bars}${whose}</div>`;
}
// One table of the explorer, under its title and the `buttons` beside it. `name` gives a row's text, `show`
// its picture and name, and `ask` the filter a click adds.
function exploreTable({ key: table, title, buttons = "", counts, total, name, show, ask }) {
  const floor = rowFloor(total);
  const apart = fromTheRest(total);
  const order = columnOrder(state.exploreSort, apart);
  const find = table === "stars" ? "" : state.exploreFind.trim().toLowerCase();
  const named = [...counts].filter(([key]) => name(key).toLowerCase().includes(find));
  const kept = named
    .filter(([, row]) => row[0] >= floor)
    .sort((a, b) => (state.exploreAscending ? -1 : 1) * order(a, b));
  const cut = !find && !state.exploreWhole.has(table) && kept.length > EXPLORE_ROWS;
  const rows = (cut ? kept.slice(0, EXPLORE_ROWS) : kept).map(
    ([key, row]) => `<tr data-explore="${esc(ask(key))}">
        <td><span class="explore-name">${show(key)}</span></td>
        ${columnCells(row, total, apart)}</tr>`,
  );
  if (cut) rows.push(`<tr data-explore-whole="${table}"><td colspan="8">Show all ${kept.length} rows</td></tr>`);
  const head = columnHeadings("data-explore-sort", state.exploreSort, state.exploreAscending, "these boards without it");
  const hidden = named.length - kept.length;
  if (hidden) rows.push(`<tr class="none"><td colspan="8">${hidden} ${hidden === 1 ? "row" : "rows"} on fewer than ${floor.toLocaleString()} boards hidden</td></tr>`);
  const none = find ? "No row has that name." : "Nothing here is on these boards.";
  return `<div class="explore-part" data-table="${table}"><div class="explore-caption"><span id="explore-${table}">${title}</span>${buttons}</div>
    <table class="explore-table" aria-labelledby="explore-${table}"><thead><tr><th></th>${head}</tr></thead>
    <tbody>${rows.join("") || `<tr class="none"><td colspan="8">${none}</td></tr>`}</tbody></table></div>`;
}
// What the reader sets for the tables: which one a page without room for all shows, a search of their rows, the split
// of a unit by its stars and the fewest boards a row needs.
function toolsHtml(hasStars, total) {
  const tabs = [["units", "Units"], ["items", "Items"], ["traits", "Traits"], ...(hasStars ? [["stars", "Stars"]] : [])];
  return `<div class="explore-tools">
    <span class="stat-kinds explore-tabs">${tabs.map(([table, label]) => `<button data-explore-table="${table}" class="${table === state.exploreTable ? "on" : ""}">${label}</button>`).join("")}</span>
    <input id="explore-find" type="search" placeholder="search the rows" autocomplete="off" value="${esc(state.exploreFind)}">
    <label class="switch" ${tipOf("On: a row for each star level of a unit. Off: one row for a unit at any star level.")}><input id="explore-split" type="checkbox" ${state.exploreSplit ? "checked" : ""}><i></i>Split units by stars</label>
    <label ${tipOf("The fewest boards a row needs: an average of a few boards means little. When fewer boards than this pass the filters, every row shows.")}>Minimum sample size <select id="explore-floor">${FLOORS.map((floor) => `<option value="${floor}" ${floor === state.exploreFloor ? "selected" : ""}>${floor.toLocaleString()}</option>`).join("")}</select></label>
    ${isWeak(total) ? `<span class="weak">Fewer than ${state.exploreFloor.toLocaleString()} boards pass, so every row shows and these numbers are weak.</span>` : ""}
  </div>`;
}

export function renderExplorer() {
  showTip(null);
  loadExplorer();
  const s = snap();
  const boards = loadedBoards();
  const conditions = [...state.exploreFilters, state.exploreFilter].map(exploreCondition).filter(Boolean);
  const help = "Click the box and pick a unit, a trait or an item, or type a filter and press Enter. A filter's menus narrow it: a star level, the unit that holds an item, or a trait's count. An item starts on the unit in the filters whose delta with it is best. A typed filter is one of:\na unit: sivir\nan item: infinity edge\na trait, with a count if you want one: elderwood, 4 elderwood\na level: level 8\na unit at a star level: 3 star sivir\na unit that holds an item: sivir: infinity edge\nEvery filter has to pass. A click on a row adds it as a filter, and a click on a column sorts by it.";
  const shell = (body, above = "") => `<div id="sheet"><header><h1><span class="explore-title">Explorer</span> <span class="info" tabindex="0" ${tipOf(help)}>i</span></h1></header>${above}${body}</div>`;
  const failed = explored.get(s.explorer) === "failed";
  const counts = conditions.length > 0 || state.exploreSplit;
  const lost =
    location.protocol === "file:"
      ? "The boards did not load. A page opened from a file cannot load them: filters need the page's server."
      : "The boards did not load, so no filter works. Open the tab again to try again, or reload the page: a newer build may have replaced them.";
  if (!s.explorer || (counts && !boards)) {
    const why = !s.explorer ? "This page was built without its boards." : failed ? lost : "Loading the boards…";
    el("explore").innerHTML = "";
    el("detail").innerHTML = shell(`<p class="empty">${why}</p>`);
    return;
  }
  // With units in the filters, the items table can list what each of them holds.
  const one = unitsNamed(conditions);
  const holders = state.exploreHolder ? one : [];
  const { all, finishes, units: fielded, items, traits, levels } = counts ? statsOf(boards, conditions, holders, one[0] ?? null, state.exploreSplit) : openingStats();
  if (!one.length && state.exploreTable === "stars") state.exploreTable = "units";
  document.body.dataset.exploring = state.exploreTable;
  const whose = one.length
    ? `<label class="switch" ${tipOf("On: only the items the filters' units hold, each unit with rows of its own. Off: the items any unit on the board holds.")}><input id="explore-holder" type="checkbox" ${state.exploreHolder ? "checked" : ""}><i></i>Items on ${one.length === 1 ? esc(unitName(one[0])) : "these units"} only</label>`
    : "";
  const every = s.explorer_opening.all;
  const unknown = state.exploreFilters.filter((filter) => !exploreCondition(filter));
  const unread = unknown.length
    ? `<p class="note unread">No unit, trait, item or level has this name, so the filter is ignored: ${unknown.map(esc).join(", ")}</p>`
    : "";
  // A key such as "4 Trait" or "2 Unit": its thing, after its number.
  const thingOf = (key) => key.slice(key.indexOf(" ") + 1);
  const starsAt = (key) => "★".repeat(parseInt(key, 10));
  // A unit the filters name is on every board that passes, so a row for it would say nothing. One of
  // its star levels is not.
  const units = new Map([...fielded].filter(([key, row]) => !one.includes(state.exploreSplit ? thingOf(key) : key) || row[0] < all[0]));
  const traitText = (key) => `${parseInt(key, 10)} ${traitName(thingOf(key))}`;
  const traitIcon = (key) => ((s.traits[thingOf(key)] || {}).icon ? `<img src="${esc(s.traits[thingOf(key)].icon)}" alt="" ${traitCard(thingOf(key), { count: parseInt(key, 10) })}>` : "");
  // The star levels go beside the figures. The other tables fill the page, and `style.css` shows the ones
  // the buttons name.
  const stars = one.length === 1
    ? exploreTable({ key: "stars", title: `${esc(unitName(one[0]))} by stars`, counts: levels, total: all, name: String, show: (level) => `${unitTile(one[0], "s")}${"★".repeat(level)}`, ask: (level) => `${level} star ${unitName(one[0])}` })
    : "";
  el("explore").innerHTML = all[0]
    ? figuresHtml(all, every, conditions.length ? finishes : null, unread, whose) + stars
    : `<div class="explore-figures"><p class="big">No board</p><p class="note">No board of ${every[0].toLocaleString()} passes every filter.</p>${unread}</div>`;
  // The kind buttons of the Items tab's stats. An item too rare for a row there is under "Other".
  const itemOf = (key) => key.slice(key.indexOf("|") + 1);
  const holderOf = (key) => key.slice(0, key.indexOf("|"));
  const kindOf = new Map((s.item_stats || []).map((stat) => [stat.item, stat.kind]));
  const ofKind = new Map([...items].filter(([key]) => state.exploreKind === null || (kindOf.get(itemOf(key)) || "other") === state.exploreKind));
  const kindButtons = `<span class="stat-kinds">${KINDS.map(([kind, label]) => `<button data-explore-kind="${kind || ""}" class="${kind === state.exploreKind ? "on" : ""}">${label}</button>`).join("")}</span>`;
  const unitTable = state.exploreSplit
    ? { name: (key) => `${unitName(thingOf(key))} ${starsAt(key)}`, show: (key) => `${unitTile(thingOf(key), "s")}<span class="row-name">${esc(unitName(thingOf(key)))}</span><span class="row-stars">${starsAt(key)}</span>`, ask: (key) => `${parseInt(key, 10)} star ${unitName(thingOf(key))}` }
    : { name: unitName, show: (id) => `${unitTile(id, "s")}<span class="row-name">${esc(unitName(id))}</span>`, ask: unitName };
  const itemTable = {
    name: (key) => (holders.length > 1 ? `${itemName(itemOf(key))} ${unitName(holderOf(key))}` : itemName(itemOf(key))),
    show: (key) => {
      const [tile, holder] = holders.length > 1 ? [unitTile(holderOf(key), "s"), `<span class="row-holder row-name">${esc(unitName(holderOf(key)))}</span>`] : ["", ""];
      return `${itemIcon(itemOf(key))}${tile}<span class="row-name">${esc(itemName(itemOf(key)))}</span>${holder}`;
    },
    ask: (key) => (holders.length ? `${unitName(holderOf(key))}: ${itemName(itemOf(key))}` : itemName(key)),
  };
  const tables = all[0]
    ? `<div class="explore-box">${toolsHtml(one.length === 1, all)}<div class="explore-tables">
        ${exploreTable({ key: "units", title: "Units", counts: units, total: all, ...unitTable })}
        ${exploreTable({ key: "items", title: holders.length > 1 ? "Items by unit" : holders.length ? `Items on ${esc(unitName(holders[0]))}` : "Items", buttons: kindButtons, counts: ofKind, total: all, ...itemTable })}
        ${exploreTable({ key: "traits", title: "Traits", counts: traits, total: all, name: traitText, show: (key) => `${traitIcon(key)}<span class="trait-name">${esc(traitText(key))}</span>`, ask: traitText })}
      </div></div>`
    : `<p class="empty">Remove a filter to see boards.</p>`;
  el("detail").innerHTML = shell(tables, failed ? `<p class="note unread">${lost}</p>` : "");
  fitWidth();
}

// The explorer: a click on a row adds it to the filters, and a click on a column sorts by it.
// Its tables are in the page and beside the figures.
function exploreClick(event) {
  if (state.view !== "explorer") return;
  const row = event.target.closest("[data-explore]");
  const whole = event.target.closest("[data-explore-whole]");
  const table = event.target.closest("[data-explore-table]");
  const sort = event.target.closest("[data-explore-sort]");
  const kind = event.target.closest("[data-explore-kind]");
  if (kind) {
    state.exploreKind = kind.dataset.exploreKind || null;
    redraw(event.currentTarget, renderExplorer);
  } else if (table) {
    state.exploreTable = table.dataset.exploreTable;
    redraw(event.currentTarget, renderExplorer);
  } else if (whole) {
    state.exploreWhole.add(whole.dataset.exploreWhole);
    renderExplorer();
  } else if (sort) {
    state.exploreAscending = sort.dataset.exploreSort === state.exploreSort && !state.exploreAscending;
    state.exploreSort = sort.dataset.exploreSort;
    redraw(event.currentTarget, renderExplorer);
  } else if (row && !state.exploreFilters.includes(row.dataset.explore)) {
    state.exploreFind = "";
    keepFilter(row.dataset.explore);
  }
}
export function startExplorer() {
  for (const pane of ["detail", "explore"]) el(pane).addEventListener("click", exploreClick);
  el("explore").addEventListener("change", (event) => {
    if (event.target.id !== "explore-holder") return;
    state.exploreHolder = event.target.checked;
    redraw(el("explore"), renderExplorer);
  });
  el("detail").addEventListener("change", ({ target }) => {
    if (target.id === "explore-split") state.exploreSplit = target.checked;
    else if (target.id === "explore-floor") {
      state.exploreFloor = Number(target.value);
      localStorage.setItem(KEPT_FLOOR, target.value);
    } else return;
    redraw(el("detail"), renderExplorer);
  });
  el("detail").addEventListener("input", ({ target }) => {
    if (target.id !== "explore-find") return;
    state.exploreFind = target.value;
    redraw(el("detail"), renderExplorer);
  });
}
