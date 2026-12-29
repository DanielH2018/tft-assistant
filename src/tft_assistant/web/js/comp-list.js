// The Comps tab's list: which comps it shows, in what order, and the subcomps under them.

import { augmentsOf } from "js/augments.js";
import { categoriesOf, categoryName } from "js/categories.js";
import { renderDetail } from "js/comp-page.js";
import { nameOf } from "js/edits.js";
import { ADJ_TIP, adjusted, trendCell, trendOf, windowText } from "js/figures.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { fitNames } from "js/layout.js";
import { augmentOf, fullBoardRule, fullBoards, traitName, unitOf } from "js/lookups.js";
import { openPage } from "js/phone.js";
import { snap, state } from "js/state.js";
import { itemIcon, unitTile } from "js/tiles.js";
import { render } from "js/views.js";

// Everything the filter box searches in a comp: its name, style, level, units, items, traits and categories.
function searchedNames(comp) {
  const units = [...comp.core, ...comp.flex.flat().flatMap((p) => p.units)].map((id) => unitOf(id).name);
  const built = [
    ...comp.items.map((pick) => pick.item),
    ...comp.key_units.flatMap((key) => key.build.map((note) => note.item)),
    ...comp.specials.map((special) => special.item),
  ].map((id) => (snap().items[id] || { name: id }).name);
  const names = [nameOf(comp), comp.name, comp.style, `level ${comp.roll_level}`, ...units, ...built, ...comp.traits.map((t) => traitName(t.trait)), ...categoriesOf(comp).map(categoryName), ...augmentsOf(comp).map((id) => augmentOf(id).name)];
  return names.map((name) => name.toLowerCase());
}

// A filter that is part of one name, such as "fae emblem", lists the comps with that name. Any
// other filter lists the comps that hold every one of its words somewhere. The list shows the
// comps that pass every kept filter and the one being typed.
export function visibleComps() {
  const filters = [...state.filters, state.filter].map((filter) => filter.trim().toLowerCase()).filter(Boolean);
  const comps = snap().comps.map((comp) => [comp, filters.length ? searchedNames(comp) : []]);
  const passing = (phrase) => {
    const words = phrase.split(/\s+/);
    const named = comps.filter(([, names]) => names.some((name) => name.includes(phrase)));
    return new Set(named.length ? named : comps.filter(([, names]) => words.every((word) => names.some((name) => name.includes(word)))));
  };
  const passes = filters.map(passing);
  return comps
    .filter((entry) => passes.every((passed) => passed.has(entry)))
    .map(([comp]) => comp)
    .sort((a, b) => (state.ascending ? -1 : 1) * SORTS[state.sort](a, b));
}

// The list leaves out the comps few boards play, until its first switch asks for them. A comp of
// 0.3% of boards can read as the best on the list from sixty boards.
const LOW_PLAY = 0.01;
const SHOW_LOW_PLAY = "tft-assistant.low-play";
const EXPAND_ALL = "tft-assistant.expand-all";
state.lowPlay = localStorage.getItem(SHOW_LOW_PLAY) === "1";
state.expandAll = localStorage.getItem(EXPAND_ALL) === "1";
// The comps whose rows differ from what the second switch says: opened while it is off, or
// closed while it is on.
state.flipped = new Set();
export const isListed = (comp) => state.lowPlay || comp.share >= LOW_PLAY;

// A subcomp is a whole board of the comp: its core and the units that fill the places the core
// leaves at the comp's level. The snapshot lists the commonest, most played first. Two subcomps
// of a comp can share boards, since a board can field more units than the level. A subcomp is part
// of what the comp is, so it counts full boards alone.
const subcompsOf = (comp) => comp.subcomps || [];
const isExpanded = (comp) => state.expandAll !== state.flipped.has(comp.id);
function subcompRow(comp, sub) {
  const names = sub.units.map((id) => unitOf(id).name).join(", ");
  const played = (fullBoards(comp).boards * sub.share) / snap().boards;
  return `<li data-id="${comp.id}" class="comp-row sub" ${tipOf(`${nameOf(comp)} with ${names}: ${pct(sub.share)} of its full boards`)}>
    <span class="c-tier"></span>
    <span class="c-name">+ ${esc(names)}</span>
    <span class="c-level"></span>
    <span class="c-core">${sub.units.map((id) => unitTile(id, "s")).join("")}</span>
    <span class="c-carry"></span>
    <span class="c-avg num">${sub.avg_placement.toFixed(2)}</span>
    <span class="c-adj num"></span>
    <span class="c-top4 num">${pct(sub.top4)}</span>
    <span class="c-win num">${pct(sub.win_rate)}</span>
    <span class="c-play num">${(played * 100).toFixed(1)}%</span>
  </li>`;
}

// A comp's main carry with the items its boards build on it most.
const CARRY_ITEMS = 3;
function carryHtml(comp) {
  const key = comp.key_units.find(({ unit }) => unit === comp.carries[0]);
  if (!key) return "";
  return `${unitTile(key.unit, "s", { note: "The comp's main carry, with the items it holds most." })}${key.build.slice(0, CARRY_ITEMS).map(({ item, share }) => itemIcon(item, { note: `In ${pct(share)} of its builds.` })).join("")}`;
}

export function renderComps() {
  const comps = visibleComps();
  fitNames();
  el("head").innerHTML = COLUMNS.map(([label, sort, column]) => {
    const cell = `class="${column} ${column === state.column ? "sorted" : ""}"`;
    const arrow = column === state.column ? `<span class="arrow">${state.ascending ? "▲" : "▼"}</span>` : "";
    const shown = label;
    const tip = column.startsWith("c-adj") ? tipOf(ADJ_TIP) : column.startsWith("c-trend") ? tipOf(`The points of play rate a comp gained in the last ${windowText(snap().recent_days)} of these matches, against the time before. An arrow marks a change beyond noise.`) : "";
    return sort ? `<button data-sort="${sort}" data-column="${column}" ${cell} ${tip}>${shown}${arrow}</button>` : `<span ${cell}>${shown}</span>`;
  }).join("");
  el("low-play").checked = state.lowPlay;
  el("expand-all").checked = state.expandAll;
  const low = comps.filter((comp) => comp.share < LOW_PLAY).length;
  el("low-play-label").textContent = `Show low play rate comps${low ? ` (${low})` : ""}`;
  const rule = fullBoardRule();
  el("subcomp-note").textContent = rule && `A comp's averages and rates count every board. Those of its subcomps count only full boards: ${rule}.`;
  el("subcomp-note").hidden = !comps.some((comp) => isListed(comp) && isExpanded(comp) && subcompsOf(comp).length);
  const listed = comps.filter(isListed);
  // The list's own words where it has no row: what the filters found, and how to get a row back.
  const none = low
    ? `Only comps of low play rate match (${low}). The switch above lists them.`
    : "No comp matches. Remove a filter to list the comps.";
  el("comps").innerHTML = listed
    .map(
      (comp) => `<li data-id="${comp.id}" class="comp-row ${comp.id === state.comp ? "selected" : ""}">
        <span class="c-tier"><span class="tier t${comp.tier}">${comp.tier}</span></span>
        <span class="c-name">${subcompsOf(comp).length ? `<button class="expand" data-expand="${comp.id}" title="${isExpanded(comp) ? "Hide" : "List"} its subcomps">${isExpanded(comp) ? "▾" : "▸"}</button>` : `<span class="no-subs"></span>`}${esc(nameOf(comp))}</span>
        <span class="c-level">${comp.roll_level}</span>
        <span class="c-core">${comp.core.map((id) => unitTile(id, "s", { threeStar: comp.three_stars.includes(id) })).join("")}</span>
        <span class="c-carry">${carryHtml(comp)}</span>
        <span class="c-avg num">${comp.avg_placement.toFixed(2)}</span>
        <span class="c-adj num">${adjusted(comp)}</span>
        <span class="c-top4 num">${pct(comp.top4)}</span>
        <span class="c-win num">${pct(comp.win_rate)}</span>
        <span class="c-play num">${(comp.share * 100).toFixed(1)}%</span>
        ${trendCell(comp)}
      </li>${isExpanded(comp) ? subcompsOf(comp).map((sub) => subcompRow(comp, sub)).join("") : ""}`,
    )
    .join("") || `<li class="none">${none}</li>`;
  renderDetail();
}

// Each column's own order is the one the page calls descending: the best or the most first.
// A second click on the sorted column turns it round.
export const SORTS = {
  play: (a, b) => b.share - a.share,
  avg: (a, b) => a.avg_placement - b.avg_placement,
  adj: (a, b) => a.avg_adjusted - b.avg_adjusted,
  trend: (a, b) => (trendOf(b) ?? -Infinity) - (trendOf(a) ?? -Infinity),
  top4: (a, b) => b.top4 - a.top4,
  win: (a, b) => b.win_rate - a.win_rate,
  name: (a, b) => nameOf(a).localeCompare(nameOf(b)),
  level: (a, b) => a.roll_level - b.roll_level || a.avg_placement - b.avg_placement,
};
// The stylesheet gives each column a fixed width and hides columns from the right as the list narrows.
const COLUMNS = [
  ["Tier", "avg", "c-tier"],
  ["Comp", "name", "c-name"],
  ["Level", "level", "c-level"],
  ["Core", null, "c-core"],
  ["Carry items", null, "c-carry"],
  ["Avg", "avg", "c-avg num"],
  ["Adj", "adj", "c-adj num"],
  ["Top 4", "top4", "c-top4 num"],
  ["Win", "win", "c-win num"],
  ["Play", "play", "c-play num"],
  ["Trend", "trend", "c-trend num"],
];

// The open comp keeps its place in the order when the list leaves it out, so a step goes to its neighbour.
function move(step) {
  const comps = visibleComps().filter((comp) => isListed(comp) || comp.id === state.comp);
  const index = comps.findIndex((comp) => comp.id === state.comp);
  const next = comps[Math.min(comps.length - 1, Math.max(0, index + step))];
  if (next) {
    state.comp = next.id;
    render();
    document.querySelector("#comps li.selected")?.scrollIntoView({ block: "nearest" });
  }
}

export function startCompList() {
  el("head").addEventListener("click", (event) => {
    const column = event.target.closest("button");
    if (column) {
      state.ascending = column.dataset.column === state.column && !state.ascending;
      state.column = column.dataset.column;
      state.sort = column.dataset.sort;
      render();
    }
  });
  el("switches").addEventListener("change", () => {
    state.lowPlay = el("low-play").checked;
    if (state.expandAll !== el("expand-all").checked) state.flipped.clear();
    state.expandAll = el("expand-all").checked;
    localStorage.setItem(SHOW_LOW_PLAY, state.lowPlay ? "1" : "0");
    localStorage.setItem(EXPAND_ALL, state.expandAll ? "1" : "0");
    render();
  });
  el("comps").addEventListener("click", (event) => {
    const mark = event.target.closest("[data-expand]");
    if (mark) {
      if (!state.flipped.delete(mark.dataset.expand)) state.flipped.add(mark.dataset.expand);
      render();
      return;
    }
    const row = event.target.closest("li[data-id]");
    if (row)
      openPage(() => {
        state.comp = row.dataset.id;
        render();
      });
  });
  document.addEventListener("keydown", (event) => {
    // The arrow keys belong to a part of the page that used them, a menu, or a text the comp's page edits.
    if (event.defaultPrevented || event.target.matches("select, #detail :is(input, textarea)")) return;
    if (state.view === "comps" && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      event.preventDefault();
      move(event.key === "ArrowDown" ? 1 : -1);
    }
  });
}
