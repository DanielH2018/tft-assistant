// The item groups of the Items tab, and the items picked to narrow them.

import { SORTS } from "js/comp-list.js";
import { nameOf } from "js/edits.js";
import { columnCells, columnHeadings, columnOrder, explored, fromAll, loadedBoards, loadExplorer, Tally } from "js/explorer-boards.js";
import { signed } from "js/figures.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { renderItems } from "js/items.js";
import { MAXIMIZE } from "js/layout.js";
import { unitName, unitOf, unitPasses } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { itemIcon, unitTile } from "js/tiles.js";
import { setView } from "js/views.js";

Object.assign(state, { groupFilters: [], groupFilter: "" });
const groupPhrases = () => [...state.groupFilters, state.groupFilter].filter((phrase) => phrase.trim());

const PICKED_ITEMS = 2;
state.items = [];
// A radiant item is picked as its base: the groups count a radiant item as the item it upgrades.
export function pickItem(asked) {
  const item = (snap().items[asked] || {}).radiant_of || asked;
  const kept = state.items.filter((other) => other !== item);
  state.items = kept.length < state.items.length ? kept : [...kept, item].slice(-PICKED_ITEMS);
}
// With two items picked: the boards that hold both, as the pairs of units that hold them. One
// unit can hold both, or two units one each, and then both are shown. A pair is counted once a
// board, whichever of its units' copies it is. The boards are the explorer's file, so this is
// null where they cannot be had, and the caller lists the units that hold either item.
const PAIR_BOARDS = 10;
const PAIR_SHARE = 0.01;
const PAIRS_SHOWN = 40;
Object.assign(state, { pairSort: "play", pairAscending: false });
function bothItemsHtml([first, second], phrases) {
  loadExplorer();
  if (explored.get(snap().explorer) === "loading") return `<p class="empty">Loading the boards…</p>`;
  const boards = loadedBoards();
  if (!boards) return null;
  const { units: names, unitsAt, unit, itemsAt, item } = boards;
  const [one, two] = [first, second].map((asked) => boards.items.indexOf(asked));
  const pairs = new Tally(boards, names.length ** 2);
  const both = new Tally(boards, 1);
  for (let board = 0; board < boards.count; board += 1) {
    const firsts = [];
    const seconds = [];
    for (let at = unitsAt[board]; at < unitsAt[board + 1]; at += 1) {
      for (let held = itemsAt[at]; held < itemsAt[at + 1]; held += 1) {
        if (item[held] === one) firsts.push(unit[at]);
        if (item[held] === two) seconds.push(unit[at]);
      }
    }
    if (!firsts.length || !seconds.length) continue;
    both.add(0, board);
    for (const a of firsts) for (const b of seconds) pairs.add(a * names.length + b, board);
  }
  const total = both.row(0);
  if (!total[0]) return `<p class="empty">No board holds both items.</p>`;
  const [holding, placed] = total;
  const floor = Math.max(PAIR_BOARDS, PAIR_SHARE * holding);
  const holder = (id, items) => `<span class="pair-unit to-filter" data-filter="${esc(unitOf(id).name)}" ${tipOf("Click to list the comps that field it.")}>${unitTile(id, "s")}<span class="pair-name row-name">${esc(unitOf(id).name)}</span><span class="pair-items">${items.map((item) => itemIcon(item)).join("")}</span></span>`;
  const apart = fromAll(total);
  const order = columnOrder(state.pairSort, apart);
  const rows = [...pairs.byKey((pair) => [names[Math.floor(pair / names.length)], names[pair % names.length]])]
    .filter(([units, row]) => row[0] >= floor && phrases.every((phrase) => units.some((id) => unitPasses(id, phrase))))
    .sort((a, b) => (state.pairAscending ? -1 : 1) * order(a, b))
    .slice(0, PAIRS_SHOWN)
    .map(([[a, b], row]) => {
      const units = a === b ? holder(a, [first, second]) : `${holder(a, [first])}<span class="joint">+</span>${holder(b, [second])}`;
      return `<tr ${tipOf(`${row[0].toLocaleString()} of the ${holding.toLocaleString()} boards that hold both items.`)}>
        <td><span class="pair-holders">${units}</span></td>
        ${columnCells(row, total, apart)}</tr>`;
    });
  const head = columnHeadings("data-pair-sort", state.pairSort, state.pairAscending, "all the boards with both items");
  const summary = `<p class="note">${holding.toLocaleString()} boards hold both · ${(placed / holding).toFixed(2)} avg</p>`;
  const none = `<tr><td colspan="8" class="note">No pair of holders is on ${Math.ceil(floor)} of them${phrases.length ? " and passes the filters" : ""}.</td></tr>`;
  return `${summary}<table class="explore-table pair-table"><thead><tr><th>Holders</th>${head}</tr></thead><tbody>${rows.join("") || none}</tbody></table>`;
}

// The tab lists the units by the way they build, or one by one with the items each holds most.
// The browser keeps the choice.
const BY_GROUP = "tft-assistant.items-by-group";
state.itemsByGroup = Boolean(localStorage.getItem(BY_GROUP));
const BEST_ITEMS = 3;
// Each unit once, as [unit, what it holds over all its builds]. A unit after "also" is in the group
// of its own builds too.
const heldByUnit = () => snap().item_groups.flatMap((group) => group.units.filter((id) => (group.held || {})[id]).map((id) => [id, group.held[id]]));
function bestItemsHtml(phrases) {
  const byCost = new Map();
  for (const [id, held] of heldByUnit()) {
    if (!phrases.every((phrase) => unitPasses(id, phrase))) continue;
    const { cost } = unitOf(id);
    byCost.set(cost, [...(byCost.get(cost) || []), [id, held]]);
  }
  const card = ([id, held]) => {
    const best = Object.entries(held.items).sort(([, a], [, b]) => b[0] - a[0]).slice(0, BEST_ITEMS);
    const items = best.map(([item, [share, avg]]) => `<span>${itemIcon(item, { note: `On ${pct(share)} of the boards where ${unitName(id)} holds items, and places ${avg.toFixed(2)} there.` })}${pct(share)}</span>`);
    return `<div class="best-items to-filter" data-filter="${esc(unitOf(id).name)}">${unitTile(id, "m", { note: `Average placement ${held.avg.toFixed(2)} over ${held.boards.toLocaleString()} boards where it holds items.\nClick to list the comps that field it.` })}
      <div><span class="best-name"><b>${esc(unitName(id))}</b><span class="note">${held.avg.toFixed(2)}</span></span><span class="best-held">${items.join("")}</span></div></div>`;
  };
  return [...byCost]
    .sort(([a], [b]) => a - b)
    .map(([cost, units]) => `<span class="note">${cost} cost</span><div class="by-cost">${units.sort(([, a], [, b]) => a.avg - b.avg).map(card).join("")}</div>`)
    .join("");
}

// Each group lists the items its units build and its units, the best placed first. A unit that
// is a comp's main carry is outlined. A click on a unit or an item goes to the comps tab with
// its name as the filter.
//
// With an item picked, a group lists only the units that hold it on a tenth of their itemised
// boards or more, or a hundredth for an emblem or an artifact: the floors the snapshot keeps an
// item at. A tank leaves when a
// carry's item is picked. The units that stay are drawn as cards, with how often each holds
// the item and how it places with it. With two picked, `bothItemsHtml` takes over.
export function itemGroupsHtml() {
  const s = snap();
  const carried = new Map();
  for (const comp of [...s.comps].sort(SORTS.play)) {
    if (comp.carries[0] && !carried.has(comp.carries[0])) carried.set(comp.carries[0], comp);
  }
  const named = (id) => (s.items[id] || { name: id }).name;
  const picked = state.items;
  const heldBy = (group, id) => (group.held || {})[id];
  // What a unit holds of the picked items, as [item, share of its boards, placement with it].
  const matches = (group, id) => picked.map((item) => [item, ...((heldBy(group, id) || { items: {} }).items[item] || [])]).filter((match) => match.length > 1);
  const shares = (group, id) => matches(group, id).reduce((sum, match) => sum + match[1], 0);
  const artifacts = new Set((s.item_stats || []).filter((stat) => stat.kind === "artifact").map((stat) => stat.item));
  const isRare = (item) => Boolean((s.items[item] || {}).emblem_of) || artifacts.has(item);
  // What the picked items do to a unit's placement: its placement with the item less its own average.
  const gain = (group, id) => Math.min(...matches(group, id).map((match) => match[2] - heldBy(group, id).avg));
  const order = (group) => (a, b) => {
    // An emblem or an artifact is on few boards of any unit, so its holders run from the unit it
    // helps most. An item a player builds runs from the unit that holds it most.
    if (picked.length && picked.every(isRare)) return gain(group, a) - gain(group, b);
    if (picked.length) return matches(group, b).length - matches(group, a).length || shares(group, b) - shares(group, a);
    const avg = (id) => (heldBy(group, id) || { avg: 9 }).avg;
    return avg(a) - avg(b) || unitOf(a).cost - unitOf(b).cost;
  };
  const tile = (group) => (id) => {
    const held = heldBy(group, id);
    const comp = carried.get(id);
    const note = [
      held && `Average placement ${held.avg.toFixed(2)} over ${held.boards.toLocaleString()} boards where it ${(group.also || []).includes(id) ? "builds this group's way" : "holds items"}.`,
      comp && `Carries ${nameOf(comp)}.`,
      "Click to list the comps that field it.",
    ]
      .filter(Boolean)
      .join("\n");
    return `<span class="to-filter" data-filter="${esc(unitOf(id).name)}">${unitTile(id, "m", { note })}</span>`;
  };
  const card = (group) => (id) => {
    const held = heldBy(group, id);
    const comp = carried.get(id);
    const lines = matches(group, id)
      .map(([item, share, avg]) => {
        const apart = avg - held.avg;
        const tone = apart < -0.005 ? "better" : apart > 0.005 ? "worse" : "note";
        return `<span class="held-line" ${tipOf(`Holds ${named(item)} on ${pct(share)} of its itemised boards, and places ${avg.toFixed(2)} there: ${Math.abs(apart).toFixed(2)} ${apart < 0 ? "better" : "worse"} than its ${held.avg.toFixed(2)} over all of them.`)}>${itemIcon(item)}<b class="${tone}">${signed(apart, 2)}</b><span class="note">${avg.toFixed(2)} on ${pct(share)}</span></span>`;
      })
      .join("");
    return `<div class="unit-card to-filter" data-filter="${esc(unitOf(id).name)}" ${tipOf("Click to list the comps that field it.")}>
      ${unitTile(id, "m")}
      <div class="card-lines">${lines}
        <span class="note">${held.avg.toFixed(2)} avg over ${held.boards.toLocaleString()}${comp ? ` · carries ${esc(nameOf(comp))}` : ""}</span></div>
    </div>`;
  };
  const phrases = groupPhrases();
  // A group's own units, then the units of another group that build its way on some of their boards.
  const listed = (group, units = [...group.units, ...(group.also || [])]) =>
    units.filter((id) => phrases.every((phrase) => unitPasses(id, phrase)) && (!picked.length || matches(group, id).length));
  const groups = [...s.item_groups]
    .filter((group) => listed(group).length)
    .map(
      (group) => `<div class="group ${picked.length ? "detailed" : ""}">
      <div class="group-head"><div class="group-items">${group.items
        .map((item) => `<span class="to-filter ${picked.includes(item) ? "picked" : ""}" data-filter="${esc(named(item))}">${itemIcon(item, { note: "Click to list the comps that build it." })}</span>`)
        .join("")}</div></div>
      <div class="group-units">${listed(group, group.units).sort(order(group)).map(picked.length ? card(group) : tile(group)).join("")}${
        listed(group, group.also || []).length
          ? `<span class="note also-label" ${tipOf("Units of another group that build this way on a fifth of their itemised boards or more.", "Each is counted here over those boards only.")}>also</span>${listed(group, group.also).sort(order(group)).map(picked.length ? card(group) : tile(group)).join("")}`
          : ""
      }</div>
    </div>`,
    );
  const info = "Units in one group build alike on real boards, so they can hold each other's items.\nA group lists the items its units hold most, then its units, the best placed first.\nClick one or two items in the grid or the table to list only the units that hold them, each with how often and how it places.\nA unit after \"also\" belongs to another group and builds this group's way on a fifth of its boards or more: Akali builds for attack damage or for ability power.";
  // With an item picked the groups answer who holds it, so they show whichever list is chosen.
  const byGroup = state.itemsByGroup || picked.length > 0;
  const choice = picked.length ? "" : `<span class="stat-kinds"><button data-items-by="unit" class="${byGroup ? "" : "on"}">By unit</button><button data-items-by="group" class="${byGroup ? "on" : ""}">By group</button></span>`;
  const title = byGroup
    ? `Item groups <span class="info" tabindex="0" ${tipOf(info)}>i</span>`
    : `Best items <span class="info" tabindex="0" ${tipOf(`The ${BEST_ITEMS} items each unit holds most, and how often it holds each on the boards where it holds two or more finished items. The number after its name is its average placement on those boards, and the best placed come first.\nClick a unit to list the comps that field it, and an item in the grid or the table to list the units that hold it.`)}>i</span>`;
  const heading = `<h1>${MAXIMIZE} ${title}${choice}</h1>`;
  const names = picked.map((item) => `<b>${esc(named(item))}</b>`).join(" + ");
  const ordered = picked.length ? `<p class="stats">${names} <button id="clear-item" ${tipOf("List every unit again.")}>Clear</button></p>` : "";
  const both = picked.length === PICKED_ITEMS ? bothItemsHtml(picked, phrases) : null;
  if (both !== null) {
    return `<div id="sheet"><header>${heading}${ordered}</header>${both}</div>`;
  }
  const none = picked.length ? "No unit in an item group holds a picked item that often." : phrases.length ? "No unit in an item group passes the filters." : "No unit has enough itemised boards to group.";
  return `<div id="sheet"><header>${heading}${ordered}</header>
    ${(byGroup ? groups.join("") : bestItemsHtml(phrases)) || `<p class="empty">${none}</p>`}</div>`;
}

export function startItemGroups() {
  el("detail").addEventListener("click", (event) => {
    if (state.view !== "items") return;
    const named = event.target.closest("[data-filter]");
    const pairSort = event.target.closest("[data-pair-sort]");
    const by = event.target.closest("[data-items-by]");
    if (by) {
      state.itemsByGroup = by.dataset.itemsBy === "group";
      if (state.itemsByGroup) localStorage.setItem(BY_GROUP, "1");
      else localStorage.removeItem(BY_GROUP);
      renderItems();
    } else if (event.target.closest("#clear-item")) {
      state.items = [];
      renderItems();
    } else if (pairSort) {
      state.pairAscending = pairSort.dataset.pairSort === state.pairSort && !state.pairAscending;
      state.pairSort = pairSort.dataset.pairSort;
      renderItems();
    } else if (named) {
      Object.assign(state, { filters: [named.dataset.filter], filter: "" });
      setView("comps");
    }
  });
}
