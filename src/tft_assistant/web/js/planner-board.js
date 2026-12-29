// The planner's working board, its emblems, its selected items and the comp it was built from. The
// browser keeps them, for each set, and this file alone reads and writes what it keeps.

import { freeHexFor, HEXES } from "js/boards.js";
import { nameOf } from "js/edits.js";
import { compOf } from "js/lookups.js";
import { renderPlanner } from "js/planner.js";
import { placesOf } from "js/positions.js";
import { snap, state } from "js/state.js";
import { setView } from "js/views.js";

// The reader builds a board from the roster. The board is "row,column" → unit.
const PLANNER = "tft-assistant.planner";
const plannerKey = () => `${PLANNER}.${snap().selection.set}`;
export function plannerBoard() {
  try {
    const kept = JSON.parse(localStorage.getItem(plannerKey()) || "{}");
    const board = {};
    for (const hex of HEXES) if (kept && snap().units[kept[hex]]) board[hex] = kept[hex];
    return board;
  } catch {
    return {};
  }
}
// What the board, its emblems, its items and its comp were before each change, newest last, by set. It is
// for a slip, so it lasts until the page is left.
const past = new Map();
const kept = () => [plannerKey(), emblemKey(), selectedKey(), compKey()].map((key) => [key, localStorage.getItem(key)]);
export const undoable = () => Boolean(past.get(plannerKey())?.length);
// Writes a change of what the browser keeps, as one step to undo however many parts it has.
function change(write) {
  const before = kept();
  write();
  if (JSON.stringify(before) !== JSON.stringify(kept())) past.set(plannerKey(), [...(past.get(plannerKey()) || []), before]);
}
export function undoPlanner() {
  for (const [key, value] of past.get(plannerKey())?.pop() || []) {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  }
  renderPlanner();
}
export function keepPlanner(board) {
  change(() => localStorage.setItem(plannerKey(), JSON.stringify(board)));
  renderPlanner();
}
// The emblems the board holds, as trait → 1. An emblem gives its trait to a unit that lacks it,
// so the page keeps the traits and not which unit holds which. The value is a count because a
// saved board stores it as one.
const emblemKey = () => `${plannerKey()}.emblems`;
// The comp the board was built from: the one whose units a click put on it. The planner offers
// its page while the board still holds `COMP_PART` of its core, and forgets it once it does not.
const compKey = () => `${plannerKey()}.comp`;
export const COMP_PART = 0.75;
export function plannedComp(units) {
  const comp = compOf(localStorage.getItem(compKey()));
  const held = comp ? comp.core.filter((id) => units.includes(id)).length / comp.core.length : 0;
  if (held >= COMP_PART) return comp;
  localStorage.removeItem(compKey());
  return null;
}
// Puts units on the board beside what is there. The comp they make, if any, becomes the board's comp.
export function addPlanned(ids, comp) {
  const board = plannerBoard();
  for (const id of ids) {
    const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  change(() => {
    if (comp) localStorage.setItem(compKey(), comp.id);
    localStorage.setItem(plannerKey(), JSON.stringify(board));
  });
  renderPlanner();
}
// Opens the planner on a whole board, in place of the one it holds. `save` is what the save form
// then offers: a name, a stage, and the id of the comp the board is for or null. `write` keeps what else
// belongs to the board, in the same step.
export function openPlanner(board, emblems, { name, stage, compId }, write = () => {}) {
  change(() => {
    write();
    localStorage.setItem(emblemKey(), JSON.stringify(emblems));
    localStorage.setItem(plannerKey(), JSON.stringify(board));
  });
  Object.assign(state, { saveName: name, saveStage: stage, saveComp: compId });
  setView("planner");
}
export function clearPlanner() {
  change(() => {
    for (const key of [emblemKey(), selectedKey(), compKey()]) localStorage.removeItem(key);
    localStorage.setItem(plannerKey(), "{}");
  });
  renderPlanner();
}
// Replaces the planner's board with the comp's board as its page draws it, the reader's own
// places included. Given `items`, they replace the planner's selected items; without, the
// selection stays.
export function openInPlanner(comp, items) {
  openPlanner(placesOf(comp), {}, { name: nameOf(comp), stage: "", compId: comp.id }, () => {
    localStorage.setItem(compKey(), comp.id);
    if (items) localStorage.setItem(selectedKey(), JSON.stringify(items));
  });
}
export function plannerEmblems() {
  try {
    const kept = JSON.parse(localStorage.getItem(emblemKey()) || "{}");
    return Object.fromEntries(
      Object.entries(kept || {})
        .filter(([trait, count]) => snap().traits[trait] && count > 0)
        .map(([trait]) => [trait, 1]),
    );
  } catch {
    return {};
  }
}
export function keepEmblems(emblems) {
  change(() => localStorage.setItem(emblemKey(), JSON.stringify(emblems)));
  renderPlanner();
}

export function togglePlanned(id) {
  const board = plannerBoard();
  const at = Object.keys(board).find((hex) => board[hex] === id);
  if (at) delete board[at];
  else {
    const hex = freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  keepPlanner(board);
}
// The items selected on the planner: ones the reader has or expects, on no unit in particular.
// They bring forward the comps that build them and the units that hold them.
const selectedKey = () => `${plannerKey()}.items`;
export function plannerItems() {
  try {
    const kept = JSON.parse(localStorage.getItem(selectedKey()) || "[]");
    return Array.isArray(kept) ? kept.filter((item) => snap().items[item]) : [];
  } catch {
    return [];
  }
}
export function keepItems(items) {
  change(() => localStorage.setItem(selectedKey(), JSON.stringify(items)));
  renderPlanner();
}
export function movePlanned(from, to) {
  const board = plannerBoard();
  if (from === to || !board[from]) return;
  const [moved, other] = [board[from], board[to]];
  board[to] = moved;
  if (other) board[from] = other;
  else delete board[from];
  keepPlanner(board);
}
