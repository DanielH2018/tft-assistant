// The Tables tab: the set's augments, and the odds and rewards the build read from TFT Academy.

import { renderAugments } from "js/augments-tab.js";
import { TIER_NAMES } from "js/augments.js";
import { showTip } from "js/hover.js";
import { el, esc } from "js/html.js";
import { fitWidth } from "js/layout.js";
import { itemName, unitName } from "js/lookups.js";
import { section } from "js/sections.js";
import { snap, state } from "js/state.js";
import { itemIcon, unitTile } from "js/tiles.js";
import { setView } from "js/views.js";

const KINDS = { game: "Game", traits: "Trait rewards", augments: "Augments" };
const tablesOf = (kind) => (snap().tables || []).filter((table) => table.group === kind);
const offered = () => Object.keys(KINDS).filter((kind) => kind === "augments" || tablesOf(kind).length);
// What the tab shows: what the reader opened last, or the first kind a build has.
export const openTables = () => (offered().includes(state.tables) ? state.tables : offered()[0]);

// The pictures of the units and the items, by the name a reward gives them.
const spelled = (name) => name.toLowerCase().replace(/['’]/g, "");
const picturesOf = new WeakMap();
function pictureOf(thing) {
  const s = snap();
  if (!picturesOf.has(s)) {
    const items = Object.keys(s.items).map((id) => [spelled(itemName(id)), () => itemIcon(id)]);
    const units = Object.keys(s.units).map((id) => [spelled(unitName(id)), () => unitTile(id, "s")]);
    picturesOf.set(s, new Map([...items, ...units]));
  }
  const draw = picturesOf.get(s).get(spelled(thing.replace(/^(\d+x|\d-star) /, "")));
  return draw ? draw() : "";
}

// A column of one cost, such as "4-cost", has that cost's colour, and its cells are tinted by their share.
const costOf = (column) => (column.match(/^(\d)-cost$/i) || [])[1];
// A cell that gives an augment tier's chance, such as "26% Silver", has that tier's colour.
function tierOddsHtml(cell) {
  const [tier, name] = Object.entries(TIER_NAMES).find(([, name]) => cell.endsWith(`% ${name}`)) || [];
  return tier ? `<td class="tier-odds tier${tier}">${esc(cell.slice(0, -name.length))}<b>${name}</b></td>` : "";
}
function cellHtml(cell, cost) {
  if (typeof cell === "string") return tierOddsHtml(cell) || `<td class="${cell === "0%" ? "none" : cost ? `share cost${cost}` : ""}" ${cost && /^\d+%$/.test(cell) ? `style="--share: ${cell}"` : ""}>${esc(cell)}</td>`;
  if (!cell.rewards) return `<th scope="row">${esc(cell.text)}${cell.note ? `<span class="note">${esc(cell.note)}</span>` : ""}</th>`;
  const bundles = cell.rewards.map(
    ({ chance, things }) => `<li>${chance ? `<b>${esc(chance)}</b>` : ""}<span>${things.map((thing) => `<span class="reward">${pictureOf(thing)}${esc(thing)}</span>`).join("")}</span></li>`,
  );
  return `<td><ul class="rewards">${bundles.join("")}</ul></td>`;
}
const tableHtml = ({ columns, rows }) =>
  `<table class="odds"><thead><tr>${columns.map((column) => `<th class="${costOf(column) ? `cost${costOf(column)}` : ""}">${esc(column)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((row) => `<tr>${row.map((cell, at) => cellHtml(cell, costOf(columns[at]))).join("")}</tr>`).join("")}</tbody></table>`;

export function renderTables() {
  const open = openTables();
  const tables = tablesOf(open);
  el("tables").innerHTML = `<div class="stat-kinds">${offered().map((kind) => `<button data-tables-kind="${kind}" class="${kind === open ? "on" : ""}">${KINDS[kind]}</button>`).join("")}</div>
    <ol>${tables.map((table) => `<li><button data-table-at="${esc(table.title)}">${esc(table.title)}</button></li>`).join("")}</ol>`;
  if (open === "augments") return renderAugments();
  showTip(null);
  const sections = tables.map((table) => section(esc(table.title), `<div>${tableHtml(table)}<p class="note">Patch ${esc(table.patch)}</p></div>`));
  el("detail").innerHTML = `<div id="sheet"><h1 class="unseen">${KINDS[open]}</h1><div class="flow">${sections.join("")}</div></div>`;
  fitWidth();
}

export function startTablesTab() {
  el("tables").addEventListener("click", (event) => {
    const kind = event.target.closest("[data-tables-kind]");
    const table = event.target.closest("[data-table-at]");
    if (kind) {
      state.tables = kind.dataset.tablesKind;
      setView("tables");
    } else if (table) document.querySelector(`#detail [data-section="${CSS.escape(table.dataset.tableAt)}"]`).scrollIntoView({ block: "start" });
  });
}
