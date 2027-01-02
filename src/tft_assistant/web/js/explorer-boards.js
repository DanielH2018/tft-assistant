// Every board of the open snapshot, from the file beside the page, and tallies over them.

import { drawAfterDrag } from "js/dragging.js";
import { settleHolders } from "js/explorer-holders.js";
import { ADJ_TIP, deltaCell } from "js/figures.js";
import { renderFilters } from "js/filter-box.js";
import { pct, tipOf } from "js/html.js";
import { renderPlanner } from "js/planner.js";
import { arrowHtml, isSortedBy, turned } from "js/sorting.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// Each board file by its path: its boards, "loading" or "failed". The page loads the file when a tab
// that reads it first opens.
export const explored = new Map();

// Where each run of a column starts, from how long each run is: the lowest bits of a number that `bits`
// covers. The last number is where the last run ends.
function starts(lengths, bits = 255) {
  const found = new Uint32Array(lengths.length + 1);
  for (let at = 0; at < lengths.length; at += 1) found[at + 1] = found[at] + (lengths[at] & bits);
  return found;
}

// The boards of a file, as `explorer.py` lays it out. A selection holds up to 160,000 boards, so they stay
// columns of numbers and no board is an object. A board is its place in the columns. `units`, `items` and
// `traits` are the names their numbers stand for, a trait's with the breakpoint it reaches. The units of
// `board` are at `unitsAt[board]` up to `unitsAt[board + 1]`. The items of the unit at `at` are at
// `itemsAt[at]` up to `itemsAt[at + 1]`, and the traits of `board` go by `traitsAt` in the same way.
function decodeBoards(buffer) {
  const headed = 4 + new DataView(buffer).getUint32(0, true);
  const { boards: count, units, items, traits } = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, headed - 4)));
  let read = headed;
  const column = (length, names = []) => {
    const Numbers = names.length > 256 ? Uint16Array : Uint8Array;
    const from = read;
    read += length * Numbers.BYTES_PER_ELEMENT;
    return new Numbers(buffer.slice(from, read));
  };
  const placement = column(count);
  const level = column(count);
  const unitsAt = starts(column(count));
  const unit = column(unitsAt[count], units);
  const starsAndItems = column(unit.length);
  const itemsAt = starts(starsAndItems, 3);
  const item = column(itemsAt[unit.length], items);
  const traitsAt = starts(column(count));
  const trait = column(traitsAt[count], traits);

  const stars = new Uint8Array(unit.length);
  for (let at = 0; at < unit.length; at += 1) stars[at] = starsAndItems[at] >> 2;

  // The average placement of the boards that ended at each level.
  const ended = new Uint32Array(256);
  const placed = new Uint32Array(256);
  for (let board = 0; board < count; board += 1) {
    ended[level[board]] += 1;
    placed[level[board]] += placement[board];
  }
  const usual = Float64Array.from(ended, (boards, at) => placed[at] / boards);
  return { count, units, items, traits, placement, level, usual, unitsAt, unit, stars, itemsAt, item, traitsAt, trait };
}

// Lets a file that did not load be asked for again.
export function retryBoards() {
  if (explored.get(snap().explorer) === "failed") explored.delete(snap().explorer);
}
export function loadExplorer() {
  const path = snap().explorer;
  if (!path || explored.has(path)) return;
  explored.set(path, "loading");
  fetch(path)
    .then((reply) => (reply.ok ? reply : Promise.reject(new Error(`the server answered ${reply.status}`))))
    .then((reply) => new Response(reply.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer())
    .then((buffer) => explored.set(path, decodeBoards(buffer)))
    .catch(() => explored.set(path, "failed"))
    .then(() => {
      // An item picked before the boards were here waits for them to get its holder.
      const settled = settleHolders();
      if (settled && state.view === "explorer") return renderFilters({ undoable: false });
      if (state.view === "planner") return drawAfterDrag(() => state.view === "planner" && renderPlanner());
      // The Explorer's opening tables do not come from the file, so without a filter or the split by stars they stay as they are.
      const filtered = state.exploreFilters.length || state.exploreFilter || state.exploreSplit;
      if (state.view === "items" || (state.view === "explorer" && (filtered || explored.get(path) === "failed"))) render();
    });
}
// The boards of the open snapshot, or null while they are not here.
export function loadedBoards() {
  const boards = explored.get(snap().explorer);
  return boards && boards.count !== undefined ? boards : null;
}

// How many boards hold each thing and how they place, over things that have numbers from 0 to `size`.
// A board counts once for a thing however often it is added for it, as long as its adds come together.
export class Tally {
  constructor(boards, size) {
    this.placement = boards.placement;
    this.level = boards.level;
    this.usual = boards.usual;
    this.rows = new Float64Array(size * 5);
    this.last = new Int32Array(size).fill(-1);
  }
  add(thing, board) {
    if (this.last[thing] === board) return;
    this.last[thing] = board;
    const place = this.placement[board];
    const row = thing * 5;
    this.rows[row] += 1;
    this.rows[row + 1] += place;
    if (place <= 4) this.rows[row + 2] += 1;
    if (place === 1) this.rows[row + 3] += 1;
    this.rows[row + 4] += place - this.usual[this.level[board]];
  }
  row(thing) {
    return [...this.rows.subarray(thing * 5, thing * 5 + 5)];
  }
  // The things on any board, as key → [boards, placements summed, top 4s, wins, placements summed as
  // distances from the usual one of the board's level].
  byKey(keyOf) {
    const found = new Map();
    for (let thing = 0; thing < this.last.length; thing += 1) if (this.last[thing] >= 0) found.set(keyOf(thing), this.row(thing));
    return found;
  }
}

// The columns of figures of a table of tallies: each one's key, its heading and its order.
const EXPLORE_COLUMNS = [
  ["play", "Play", (a, b) => b[1][0] - a[1][0]],
  ["avg", "Avg", (a, b) => a[1][1] / a[1][0] - b[1][1] / b[1][0]],
  // A row holds how far its boards place from the boards of their levels, which orders the adjusted averages.
  ["adj", "Adj", (a, b) => a[1][4] / a[1][0] - b[1][4] / b[1][0]],
  ["delta", "Delta", (a, b, apart) => apart(a[1]) - apart(b[1])],
  ["top4", "Top 4", (a, b) => b[1][2] / b[1][0] - a[1][2] / a[1][0]],
  ["win", "Win", (a, b) => b[1][3] / b[1][0] - a[1][3] / a[1][0]],
  ["boards", "Boards", (a, b) => b[1][0] - a[1][0]],
];
// What a table's delta compares a row's average placement with, given the tally of the boards the
// table reads: all of them, or the ones without the row's thing.
export const fromAll = (total) => (row) => row[1] / row[0] - total[1] / total[0];
export const fromTheRest = (total) => (row) => (total[0] > row[0] ? row[1] / row[0] - (total[1] - row[1]) / (total[0] - row[0]) : 0);
// How two rows of a table of `sorting.js` sort. `apart` gives a row's delta.
export function columnOrder(table, apart) {
  const [, , order] = EXPLORE_COLUMNS.find(([key]) => isSortedBy(table, key));
  return turned(table, (a, b) => order(a, b, apart));
}
// The headings of those columns, each a button that sorts by it. `attribute` is the one the
// table's click listener reads, and `against` says what the delta compares with.
export const columnHeadings = (attribute, table, against) =>
  EXPLORE_COLUMNS.map(([key, label]) => {
    const tip = key === "delta" ? tipOf(`The average placement less that of ${against}.`) : key === "adj" ? tipOf(ADJ_TIP) : "";
    return `<th class="${key === "adj" ? "adj" : ""} ${isSortedBy(table, key) ? "sorted" : ""}" ${tip}><button ${attribute}="${key}">${label}${arrowHtml(table, key)}</button></th>`;
  }).join("");
// A row's cells under those headings. `total` is the tally of the boards the table reads, and
// `apart` gives a row's delta.
export function columnCells(row, total, apart) {
  const avg = row[1] / row[0];
  // An adjusted average is a distance from the boards of the same level, shown from the average of every board.
  const every = snap().explorer_opening.all;
  const base = every[1] / every[0];
  return `<td>${pct(row[0] / total[0])}</td><td>${avg.toFixed(2)}</td><td class="adj">${(base + row[4] / row[0]).toFixed(2)}</td>
    ${deltaCell(apart(row))}<td>${pct(row[2] / row[0])}</td><td>${pct(row[3] / row[0])}</td><td class="note">${row[0].toLocaleString()}</td>`;
}
