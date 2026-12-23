// The Items tab: the recipe grid and the item stats, beside the item groups.

import { SORTS } from "js/comp-list.js";
import { ADJ_TIP, adjusted } from "js/figures.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { itemGroupsHtml, pickItem } from "js/item-groups.js";
import { fitWidth } from "js/layout.js";
import { builtBy, itemHolders, itemName } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { itemIcon, unitTile } from "js/tiles.js";

const STAT_HOLDERS = 4;

// A comp counts toward a slam when its boards place well enough to copy.
const isStrong = (comp) => comp.tier !== "C";

// The number on a grid item can be hidden; the browser keeps the choice.
const SLAM_COUNTS = "tft-assistant.hide-slam-counts";
state.slamCounts = !localStorage.getItem(SLAM_COUNTS);
// The grid has a row and a column for each component, and the item two components build stands
// where they cross. The number on an item is how many strong comps build it. An item a third of
// them build is marked safe: it fits whichever of them the game turns into.
function slamGridHtml() {
  const s = snap();
  const strong = s.comps.filter(isStrong).sort(SORTS.play);
  const users = new Map();
  for (const comp of strong) {
    for (const [item, holder] of builtBy(comp)) users.set(item, [...(users.get(item) || []), [comp, holder]]);
  }
  const made = new Map(Object.entries(s.recipes || {}).map(([item, parts]) => [[...parts].sort().join("+"), item]));
  const components = s.components || [];
  const cell = (first, second) => {
    const item = made.get([first, second].sort().join("+"));
    const lit = first === state.component || second === state.component ? "lit" : "";
    if (!item) return `<td class="${lit}"></td>`;
    const built = users.get(item) || [];
    const tone = built.length >= strong.length / 3 ? "safe" : built.length ? "" : "unused";
    return `<td class="slam ${tone} ${lit} ${state.items.includes(item) ? "picked" : ""}" data-slam="${esc(item)}">${itemIcon(item)}<b>${built.length || ""}</b></td>`;
  };
  const part = (id) =>
    `<th class="${id === state.component ? "lit" : ""}" data-component="${esc(id)}">${itemIcon(id, { note: "Click to light up its row and column." })}</th>`;
  const head = `<tr><th></th>${components.map(part).join("")}</tr>`;
  const rows = components.map((row, at) => {
    const blank = (column) => `<td class="${row === state.component || column === state.component ? "lit" : ""}"></td>`;
    return `<tr>${part(row)}${components.map((column, across) => (across < at ? blank(column) : cell(row, column))).join("")}</tr>`;
  });
  const counts = `<div class="recipes-head"><h3 class="stats-title first">Recipes <span class="info" tabindex="0" ${tipOf("Each item at the crossing of the two components that make it.\nAn item a strong comp builds is outlined, and one none builds is dimmed. Click an item to list the units that hold it, and a component to see what it goes into.")}>i</span></h3><label class="switch slam-switch" ${tipOf("The number on an item is how many strong comps build it.")}><input id="slam-counts" type="checkbox" ${state.slamCounts ? "checked" : ""}><i></i>Numbers on the items</label></div>`;
  return `${counts}<table class="slams ${state.slamCounts ? "" : "no-counts"}">${head}${rows.join("")}</table>`;
}

// How the boards that hold an item place, one row an item. A kind button lists one kind of item.
// "Craftable" holds no emblem: an emblem is under "Emblem" whether two components make it or a
// game hands it out, and a second row of buttons tells those apart.
export const KINDS = [
  [null, "All"],
  ["craftable", "Craftable"],
  ["artifact", "Artifact"],
  ["emblem", "Emblem"],
  ["radiant", "Radiant"],
  ["other", "Other"],
];
const EMBLEM_KINDS = [
  [null, "All"],
  [true, "Craftable"],
  [false, "Uncraftable"],
];
// Each column's own order puts the best or the most first, as in the comp list.
const STAT_COLUMNS = [
  ["Item", "name", (a, b) => itemName(a.item).localeCompare(itemName(b.item))],
  ["Avg", "avg", (a, b) => a.avg_placement - b.avg_placement],
  ["Adj", "adj", (a, b) => a.avg_adjusted - b.avg_adjusted],
  ["Top 4", "top4", (a, b) => b.top4 - a.top4],
  ["Win", "win", (a, b) => b.win_rate - a.win_rate],
  ["Play", "play", (a, b) => b.share - a.share],
];
Object.assign(state, { statKind: "craftable", emblemCraft: null, statSort: "avg", statAscending: false, itemSearch: "" });
function itemStatsHtml() {
  const stats = snap().item_stats || [];
  if (!stats.length) return "";
  const button = (attribute, value, label, on) => `<button ${attribute}="${value === null ? "" : value}" class="${on ? "on" : ""}">${label}</button>`;
  const search = `<input id="item-search" type="search" placeholder="search items" autocomplete="off" value="${esc(state.itemSearch)}">`;
  const kinds = KINDS.map(([kind, label]) => button("data-kind", kind, label, kind === state.statKind)).join("") + search;
  const emblems =
    state.statKind === "emblem"
      ? `<div class="stat-kinds sub">${EMBLEM_KINDS.map(([craft, label]) => button("data-craft", craft, label, craft === state.emblemCraft)).join("")}</div>`
      : "";
  const order = STAT_COLUMNS.find(([, key]) => key === state.statSort)[2];
  const rows = stats
    .filter((stat) => state.statKind === null || stat.kind === state.statKind)
    .filter((stat) => state.statKind !== "emblem" || state.emblemCraft === null || stat.has_recipe === state.emblemCraft)
    .sort((a, b) => (state.statAscending ? -1 : 1) * order(a, b))
    .map(
      (stat) => `<tr data-slam="${esc(stat.item)}" data-name="${esc(itemName(stat.item).toLowerCase())}" class="${state.items.includes(stat.item) ? "picked" : ""}" ${tipOf(`On ${stat.boards.toLocaleString()} boards. Click to list the units that hold it.`)}>
        <td><span class="stat-item">${itemIcon(stat.item)} ${esc(itemName(stat.item))}</span></td>
        <td><span class="stat-holders">${stat.kind === "other" ? "" : itemHolders(stat.item).slice(0, STAT_HOLDERS).map((id) => unitTile(id, "s")).join("")}</span></td>
        <td class="num">${stat.avg_placement.toFixed(2)}</td><td class="num adj">${adjusted(stat)}</td><td class="num">${pct(stat.top4)}</td>
        <td class="num">${pct(stat.win_rate)}</td><td class="num">${(stat.share * 100).toFixed(1)}%</td>
      </tr>`,
    );
  const head = STAT_COLUMNS.map(([label, key]) => {
    const arrow = key === state.statSort ? `<span class="arrow">${state.statAscending ? "▲" : "▼"}</span>` : "";
    const holders = key === "name" ? `<th ${tipOf("The units that hold the item on the largest share of their itemised boards.")}>Holders</th>` : "";
    return `<th class="${key === "name" ? "" : "num"} ${key === "adj" ? "adj" : ""} ${key === state.statSort ? "sorted" : ""}" ${key === "adj" ? tipOf(ADJ_TIP) : ""}><button data-stat-sort="${key}">${label}${arrow}</button></th>${holders}`;
  }).join("");
  return `<h3 class="stats-title">Item stats <span class="info" tabindex="0" ${tipOf("How the boards that hold an item place. A board holds an artifact or a radiant item because it was ahead or was offered one, so their figures say less about the item.")}>i</span></h3>
    <div class="stat-kinds">${kinds}</div>${emblems}
    <table class="stats"><thead><tr>${head}</tr></thead><tbody>${rows.join("") || `<tr><td colspan="6" class="note">No item of this kind is on 50 boards.</td></tr>`}<tr id="no-item-match" hidden><td colspan="7" class="note">No item of this kind matches the search.</td></tr></tbody></table>`;
}

// The search narrows the rows the kind buttons leave, by the item's name, without rebuilding
// the table, so the box keeps its focus as the reader types.
function searchItems() {
  const query = state.itemSearch.trim().toLowerCase();
  const rows = [...el("slams").querySelectorAll("tr[data-name]")];
  for (const row of rows) row.hidden = !row.dataset.name.includes(query);
  const empty = el("no-item-match");
  if (empty) empty.hidden = !rows.length || rows.some((row) => !row.hidden);
}

export function renderItems() {
  showTip(null);
  el("slams").innerHTML = slamGridHtml() + itemStatsHtml();
  searchItems();
  el("detail").innerHTML = itemGroupsHtml();
  fitWidth();
}

export function startItems() {
  el("slams").addEventListener("change", (event) => {
    if (event.target.id !== "slam-counts") return;
    state.slamCounts = event.target.checked;
    if (state.slamCounts) localStorage.removeItem(SLAM_COUNTS);
    else localStorage.setItem(SLAM_COUNTS, "1");
    renderItems();
  });
  // A click on a slam lists the comps that build it: the comps view, filtered by the item's name.
  // A click on a component lights its row and column, and a click on an item orders the item
  // groups for it. A second click on either undoes it.
  el("slams").addEventListener("input", (event) => {
    if (event.target.id !== "item-search") return;
    state.itemSearch = event.target.value;
    searchItems();
  });
  el("slams").addEventListener("click", (event) => {
    const part = event.target.closest("[data-component]");
    const slam = event.target.closest("[data-slam]");
    const kind = event.target.closest("[data-kind]");
    const craft = event.target.closest("[data-craft]");
    const sort = event.target.closest("[data-stat-sort]");
    if (kind) {
      state.statKind = kind.dataset.kind || null;
      state.emblemCraft = null;
    } else if (craft) state.emblemCraft = craft.dataset.craft === "" ? null : craft.dataset.craft === "true";
    else if (sort) {
      state.statAscending = sort.dataset.statSort === state.statSort && !state.statAscending;
      state.statSort = sort.dataset.statSort;
    } else if (part) state.component = state.component === part.dataset.component ? null : part.dataset.component;
    else if (slam) pickItem(slam.dataset.slam);
    else return;
    renderItems();
  });
}
