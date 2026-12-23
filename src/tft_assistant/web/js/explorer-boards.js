// Every board of the open snapshot, from the file beside the page, and tallies over them.

import { ADJ_TIP, deltaCell } from "js/figures.js";
import { pct, tipOf } from "js/html.js";
import { renderPlanner } from "js/planner.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// Each board file by its path: its boards, "loading" or "failed". The page loads the file when a tab
// that reads it first opens: a line a board, as `explorer.py` writes them.
export const explored = new Map();

// The traits a board has active, as trait → the breakpoint its count reaches. An emblem counts on
// a unit that lacks its trait.
function boardTraits(units) {
  const s = snap();
  const counts = new Map();
  const seen = new Set();
  for (const unit of units) {
    const own = s.units[unit.id].traits;
    if (!seen.has(unit.id)) for (const trait of own) counts.set(trait, (counts.get(trait) || 0) + 1);
    seen.add(unit.id);
    for (const item of unit.items) {
      const trait = s.items[item].emblem_of;
      if (trait && !own.includes(trait)) counts.set(trait, (counts.get(trait) || 0) + 1);
    }
  }
  const active = new Map();
  for (const [trait, count] of counts) {
    const reached = ((s.traits[trait] || {}).breakpoints || []).filter((at) => at <= count).pop();
    if (reached) active.set(trait, reached);
  }
  return active;
}

function decodeBoards(doc) {
  const s = snap();
  const symbols = new Map([...doc.alphabet].map((symbol, number) => [symbol, number]));
  const two = (line, at) => symbols.get(line[at]) * symbols.size + symbols.get(line[at + 1]);
  const boards = doc.boards
    .split("\n")
    .filter(Boolean)
    .map((line) => {
      const units = [];
      for (let at = 2; at < line.length; ) {
        const code = symbols.get(line[at + 2]);
        const held = code % 4;
        const id = doc.units[two(line, at)];
        const items = [];
        for (let n = 0; n < held; n += 1) {
          const item = doc.items[two(line, at + 3 + 2 * n)];
          if (s.items[item]) items.push(s.items[item].radiant_of && s.items[s.items[item].radiant_of] ? s.items[item].radiant_of : item);
        }
        if (s.units[id]) units.push({ id, stars: Math.floor(code / 4), items });
        at += 3 + 2 * held;
      }
      return { placement: Number(line[0]), level: symbols.get(line[1]), units, traits: boardTraits(units) };
    });
  const levels = new Map();
  for (const board of boards) {
    const [count, sum] = levels.get(board.level) || [0, 0];
    levels.set(board.level, [count + 1, sum + board.placement]);
  }
  boards.overall = boards.reduce((sum, board) => sum + board.placement, 0) / (boards.length || 1);
  for (const board of boards) board.apart = board.placement - levels.get(board.level)[1] / levels.get(board.level)[0];
  return boards;
}

export function loadExplorer() {
  const path = snap().explorer;
  if (!path || explored.has(path)) return;
  explored.set(path, "loading");
  fetch(path)
    .then((reply) => (reply.ok ? reply.json() : Promise.reject(new Error(`the server answered ${reply.status}`))))
    .then((doc) => explored.set(path, decodeBoards(doc)))
    .catch(() => explored.set(path, "failed"))
    .then(() => (state.view === "planner" ? renderPlanner() : ["explorer", "items"].includes(state.view) && render()));
}

// How many boards hold each thing and how they place, as key → [boards, placements summed, top 4s, wins].
export function tally(counts, key, board) {
  const row = counts.get(key) || [0, 0, 0, 0, 0];
  row[0] += 1;
  row[4] += board.apart;
  row[1] += board.placement;
  row[2] += Number(board.placement <= 4);
  row[3] += Number(board.placement === 1);
  counts.set(key, row);
}

// The columns of figures of a table of tallies: each one's key, its heading and its order.
const EXPLORE_COLUMNS = [
  ["play", "Play", (a, b) => b[1][0] - a[1][0]],
  ["avg", "Avg", (a, b) => a[1][1] / a[1][0] - b[1][1] / b[1][0]],
  // A row holds how far its boards place from the boards of their levels, which orders the adjusted averages.
  ["adj", "Adj", (a, b) => a[1][4] / a[1][0] - b[1][4] / b[1][0]],
  // The delta is the average less one number for the whole table, so it sorts as the average does.
  ["delta", "Delta", (a, b) => a[1][1] / a[1][0] - b[1][1] / b[1][0]],
  ["top4", "Top 4", (a, b) => b[1][2] / b[1][0] - a[1][2] / a[1][0]],
  ["win", "Win", (a, b) => b[1][3] / b[1][0] - a[1][3] / a[1][0]],
];
export const columnOrder = (column) => EXPLORE_COLUMNS.find(([key]) => key === column)[2];
// The headings of those columns, each a button that sorts by it. `attribute` is the one the
// table's click listener reads, and `against` says what the delta compares with.
export const columnHeadings = (attribute, sorted, ascending, against) =>
  EXPLORE_COLUMNS.map(([key, label]) => {
    const arrow = key === sorted ? `<span class="arrow">${ascending ? "▲" : "▼"}</span>` : "";
    const tip = key === "delta" ? tipOf(`The average placement less that of ${against}.`) : key === "adj" ? tipOf(ADJ_TIP) : "";
    return `<th class="${key === "adj" ? "adj" : ""} ${key === sorted ? "sorted" : ""}" ${tip}><button ${attribute}="${key}">${label}${arrow}</button></th>`;
  }).join("");
// A row's cells under those headings. `total` is the tally of the boards the table reads.
export function columnCells(row, total) {
  const avg = row[1] / row[0];
  // An adjusted average is a distance from the boards of the same level, shown from the average of every board.
  const base = explored.get(snap().explorer).overall;
  return `<td>${pct(row[0] / total[0])}</td><td>${avg.toFixed(2)}</td><td class="adj">${(base + row[4] / row[0]).toFixed(2)}</td>
    ${deltaCell(avg - total[1] / total[0])}<td>${pct(row[2] / row[0])}</td><td>${pct(row[3] / row[0])}</td>`;
}
