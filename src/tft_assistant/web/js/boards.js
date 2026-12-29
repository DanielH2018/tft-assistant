// A board of any kind: its hexes, where units usually stand on them, and the traits the units make.

import { esc } from "js/html.js";
import { traitName, unitOf } from "js/lookups.js";
import { snap } from "js/state.js";
import { itemIcon } from "js/tiles.js";

// Where each unit stands on a board nobody has positioned by hand, as "row,column" → unit. A match
// records no positions, so each unit takes its usual row: row 0 is the front. A row lines up its
// carries first and then its costliest units. The back row fills from a corner, so a carry stands
// in it, and the other rows fill from the centre, so a tank stands there. A row with more units
// than columns passes the extras to the next row inward.
export const ROWS = 4;
const CENTRE_OUT = [3, 2, 4, 1, 5, 0, 6];
export const CORNER_IN = [0, 1, 2, 3, 4, 5, 6];
export function standing(units, carries) {
  const rows = Array.from({ length: ROWS }, () => []);
  for (const id of units) rows[unitOf(id).row ?? ROWS - 1].push(id);
  const rank = (id) => [carries.includes(id) ? 0 : 1, -unitOf(id).cost];
  const placed = {};
  for (const row of [0, ROWS - 1, 1, ROWS - 2]) {
    const line = rows[row].sort((a, b) => rank(a)[0] - rank(b)[0] || rank(a)[1] - rank(b)[1] || (a < b ? -1 : 1));
    rows[row < ROWS / 2 ? row + 1 : row - 1].push(...line.slice(CORNER_IN.length));
    const columns = row === ROWS - 1 ? CORNER_IN : CENTRE_OUT;
    line.slice(0, columns.length).forEach((id, place) => (placed[`${row},${columns[place]}`] = id));
  }
  return placed;
}

export const HEXES = Array.from({ length: ROWS }, (_, row) => CORNER_IN.map((column) => `${row},${column}`)).flat();

// The rows of a board's hexes. A hex with a unit is ringed in the colour of its cost and holds its picture,
// with its name when the board is `named`. `more` gives a hex the attributes its board needs. `kit` is what the
// units have, as unit → { stars, items }: it is drawn over the hex, whose own shape would cut it off.
export function hexRows(units, { named = false, more = () => "", kit = {} } = {}) {
  const hex = (place) => {
    const id = units[place];
    const unit = snap().units[id];
    const face = unit ? `${unit.icon ? `<img src="${esc(unit.icon)}" alt="" draggable="false">` : ""}${named ? `<b>${esc(unit.name)}</b>` : ""}` : "";
    const { stars = ASSUMED_STARS, items = [] } = (unit && kit[id]) || {};
    const level = stars === ASSUMED_STARS ? "" : `<b class="hex-stars">${"★".repeat(stars)}</b>`;
    const held = items.length ? `<span class="hex-items">${items.map((item) => itemIcon(item)).join("")}</span>` : "";
    return `<span class="spot"><span class="hex ${unit ? `cost${unit.cost}` : ""}" ${more(place, unit && id)} ${unit ? `data-unit="${esc(id)}"` : ""}>${face}</span>${level}${held}</span>`;
  };
  return Array.from({ length: ROWS }, (_, row) => `<div class="line">${CORNER_IN.map((column) => hex(`${row},${column}`)).join("")}</div>`).join("");
}
export const miniBoardHtml = (units) => `<div class="board mini">${hexRows(units)}</div>`;

// The star level of a unit nobody gave one, for a trait that counts stars.
export const ASSUMED_STARS = 2;

// What one unit adds to a trait's count.
function unitCount(trait, stars = ASSUMED_STARS) {
  return (snap().traits[trait] || {}).counts_stars ? stars : 1;
}

// The traits of a unit with these items: its own, and one for each emblem it holds.
export const traitsWith = (id, items = []) => [...new Set([...unitOf(id).traits, ...items.map((item) => (snap().items[item] || {}).emblem_of).filter(Boolean)])];

// Each trait the units field, with its count, how many breakpoints that count reaches, the next
// breakpoint and what one more unit would add. A unit counts once however often it is on the
// board. The traits that reach a breakpoint come first, then the ones nearest their first. `emblems`
// are on no unit in particular, and `kit` is what each unit has, as unit → { stars, items }.
export function activeTraits(units, emblems = {}, kit = {}) {
  const counts = new Map();
  const fielded = [...new Set(units)];
  const traits = new Map(fielded.map((id) => [id, traitsWith(id, kit[id]?.items)]));
  for (const id of fielded) for (const trait of traits.get(id)) counts.set(trait, (counts.get(trait) || 0) + unitCount(trait, kit[id]?.stars));
  // An emblem counts only on a unit that lacks its trait.
  for (const [trait, held] of Object.entries(emblems)) {
    const takers = fielded.filter((id) => !traits.get(id).includes(trait)).length;
    if (Math.min(held, takers)) counts.set(trait, (counts.get(trait) || 0) + Math.min(held, takers) * unitCount(trait));
  }
  return [...counts]
    .map(([trait, count]) => {
      const breakpoints = (snap().traits[trait] || {}).breakpoints || [];
      const reached = breakpoints.filter((at) => at <= count).length;
      return { trait, count, breakpoints, reached, next: breakpoints[reached], each: unitCount(trait) };
    })
    .sort((a, b) => Math.sign(b.reached) - Math.sign(a.reached) || b.count - a.count || traitName(a.trait).localeCompare(traitName(b.trait)));
}

// The hex a unit added from the roster takes: the free hex of its usual row nearest the centre,
// or else the nearest free hex of any row.
export function freeHexFor(id, board) {
  const row = unitOf(id).row ?? ROWS - 1;
  const order = [...CENTRE_OUT.map((column) => `${row},${column}`), ...HEXES];
  return order.find((hex) => !board[hex]);
}
