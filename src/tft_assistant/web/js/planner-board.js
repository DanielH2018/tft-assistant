// The planner's working board, what its units have, its emblems, its selected items and the comp it was
// built from. The browser keeps them, for each set, and this file alone reads and writes what it keeps.

import { ASSUMED_STARS, freeHexFor, HEXES } from "js/boards.js";
import { nameOf } from "js/edits.js";
import { compOf, unitOf } from "js/lookups.js";
import { renderPlanner } from "js/planner.js";
import { placesOf } from "js/positions.js";
import { snap, state } from "js/state.js";
import { setView } from "js/views.js";

// The reader builds a board from the roster. The board is "row,column" → unit.
const PLANNER = "tft-assistant.planner";
const plannerKey = () => `${PLANNER}.${snap().selection.set}`;
// Whether the open patch has a thing of this name. A name can come from an address, so "constructor" is none.
const has = (table, name) => Object.hasOwn(snap()[table], name);
export function plannerBoard() {
  try {
    const kept = JSON.parse(localStorage.getItem(plannerKey()) || "{}");
    const board = {};
    for (const hex of HEXES) if (kept && has("units", kept[hex])) board[hex] = kept[hex];
    return board;
  } catch {
    return {};
  }
}
// What each unit on the board has, as unit → { stars, items }. It goes by unit, so a unit that moves keeps
// it, and a unit that leaves the board loses it. A unit with no items at the usual star level has no entry.
const kitKey = () => `${plannerKey()}.kit`;
export const STAR_LEVELS = [1, 2, 3];
export const UNIT_ITEMS = 3;
const BARE = { stars: ASSUMED_STARS, items: [] };
function kitFor(units, given) {
  const kit = {};
  for (const id of units) {
    const { stars, items } = (given || {})[id] || BARE;
    const level = STAR_LEVELS.includes(stars) ? stars : ASSUMED_STARS;
    const held = (Array.isArray(items) ? items : []).filter((item) => has("items", item)).slice(0, UNIT_ITEMS);
    if (level !== ASSUMED_STARS || held.length) kit[id] = { stars: level, items: held };
  }
  return kit;
}
export function plannerKit() {
  try {
    return kitFor(Object.values(plannerBoard()), JSON.parse(localStorage.getItem(kitKey()) || "{}"));
  } catch {
    return {};
  }
}
export const kitOf = (id) => plannerKit()[id] || BARE;
function keepKit(id, kit) {
  change(() => localStorage.setItem(kitKey(), JSON.stringify({ ...plannerKit(), [id]: kit })));
  renderPlanner();
}
export const setStars = (id, stars) => keepKit(id, { ...kitOf(id), stars });
export const takeItem = (id, place) => keepKit(id, { ...kitOf(id), items: kitOf(id).items.filter((_, at) => at !== place) });
// Why a unit cannot take an item, or an empty text when it can.
export function refusal(id, item) {
  if (kitOf(id).items.length >= UNIT_ITEMS) return `${unitOf(id).name} holds ${UNIT_ITEMS} items. Take one off first.`;
  return unitOf(id).traits.includes((snap().items[item] || {}).emblem_of) ? `${unitOf(id).name} has this trait already.` : "";
}
export function giveItem(id, item) {
  if (!refusal(id, item)) keepKit(id, { ...kitOf(id), items: [...kitOf(id).items, item] });
}
// What a comp's units have on its boards: the items its key units hold most, and three stars where it rolls for them.
function compKit(comp) {
  const builds = new Map(comp.key_units.map((key) => [key.unit, key.build.slice(0, UNIT_ITEMS).map((pick) => pick.item)]));
  const units = [...builds.keys(), ...comp.three_stars];
  return Object.fromEntries(units.map((id) => [id, { stars: comp.three_stars.includes(id) ? 3 : ASSUMED_STARS, items: builds.get(id) || [] }]));
}
// What the board, its units' items, its emblems, its items and its comp were before each change, newest last, by set. It is
// for a slip, so it lasts until the page is left.
const past = new Map();
const kept = () => [plannerKey(), kitKey(), emblemKey(), selectedKey(), compKey()].map((key) => [key, localStorage.getItem(key)]);
export const undoable = () => Boolean(past.get(plannerKey())?.length);
// Writes a change of what the browser keeps, as one step to undo however many parts it has.
function change(write) {
  const before = kept();
  write();
  const kit = plannerKit();
  if (Object.keys(kit).length) localStorage.setItem(kitKey(), JSON.stringify(kit));
  else localStorage.removeItem(kitKey());
  // A patch that lacks the comp cannot tell whether the board still holds it.
  if (compOf(localStorage.getItem(compKey())) && !plannedComp(Object.values(plannerBoard()))) localStorage.removeItem(compKey());
  if (JSON.stringify(before) !== JSON.stringify(kept())) past.set(plannerKey(), [...(past.get(plannerKey()) || []), before]);
}
export function undoPlanner() {
  for (const [key, value] of past.get(plannerKey())?.pop() || []) {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  }
  renderPlanner();
}
function keepPlanner(board) {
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
  return held >= COMP_PART ? comp : null;
}
// Puts units on the board beside what is there. The comp they make, if any, becomes the board's comp, and
// the units it adds come with what they have in it.
export function addPlanned(ids, comp) {
  const board = plannerBoard();
  const kit = plannerKit();
  const usual = comp ? compKit(comp) : {};
  for (const id of ids) {
    const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
    if (!hex) continue;
    board[hex] = id;
    if (usual[id]) kit[id] = usual[id];
  }
  change(() => {
    if (comp) localStorage.setItem(compKey(), comp.id);
    localStorage.setItem(kitKey(), JSON.stringify(kit));
    localStorage.setItem(plannerKey(), JSON.stringify(board));
  });
  renderPlanner();
}
// Writes a whole board in place of the one the planner holds.
function replaceBoard({ units, kit = {}, emblems = {} }, write = () => {}) {
  change(() => {
    write();
    localStorage.setItem(emblemKey(), JSON.stringify(emblems));
    localStorage.setItem(kitKey(), JSON.stringify(kit));
    localStorage.setItem(plannerKey(), JSON.stringify(units));
  });
  state.plannedUnit = null;
}
// The board as the parts of an address, and back. A unit reads "03.id.stars.item.item", with its row and
// column first; an emblem on no unit is its trait.
export function boardAsked() {
  const board = plannerBoard();
  return [
    ...HEXES.filter((hex) => board[hex]).map((hex) => ["u", [hex.replace(",", ""), board[hex], kitOf(board[hex]).stars, ...kitOf(board[hex]).items].join(".")]),
    ...Object.keys(plannerEmblems()).sort().map((trait) => ["e", trait]),
  ];
}
// Puts the board an address names on the planner, as a step to undo. An address that names no unit of this
// set leaves the reader's board alone.
export function openAsked(asked) {
  const units = {};
  const kit = {};
  for (const [place, id, stars, ...items] of asked.getAll("u").map((part) => part.split("."))) {
    const hex = [...place].join(",");
    if (!HEXES.includes(hex) || !has("units", id) || Object.values(units).includes(id)) continue;
    units[hex] = id;
    kit[id] = { stars: Number(stars), items };
  }
  const same = String(new URLSearchParams(boardAsked())) === String(new URLSearchParams([...asked].filter(([name]) => name === "u" || name === "e")));
  if (!same && Object.keys(units).length) replaceBoard({ units, kit, emblems: Object.fromEntries(asked.getAll("e").map((trait) => [trait, 1])) });
}
// Opens the planner on a whole board: its units as "row,column" → unit, what they have, and its emblems.
// The second argument is what the save form then offers: a name, a stage, and the id of the comp the board
// is for or null. `write` keeps what else belongs to the board, in the same step.
export function openPlanner(board, { name, stage, compId }, write) {
  replaceBoard(board, write);
  Object.assign(state, { saveName: name, saveStage: stage, saveComp: compId });
  setView("planner");
}
export function clearPlanner() {
  change(() => {
    for (const key of [kitKey(), emblemKey(), selectedKey(), compKey()]) localStorage.removeItem(key);
    localStorage.setItem(plannerKey(), "{}");
  });
  renderPlanner();
}
// Replaces the planner's board with the comp's board as its page draws it, the reader's own
// places included. Given `items`, they replace the planner's selected items; without, the
// selection stays.
export function openInPlanner(comp, items) {
  openPlanner({ units: placesOf(comp), kit: compKit(comp) }, { name: nameOf(comp), stage: "", compId: comp.id }, () => {
    localStorage.setItem(compKey(), comp.id);
    if (items) localStorage.setItem(selectedKey(), JSON.stringify(items));
  });
}
export function plannerEmblems() {
  try {
    const kept = JSON.parse(localStorage.getItem(emblemKey()) || "{}");
    return Object.fromEntries(
      Object.entries(kept || {})
        .filter(([trait, count]) => has("traits", trait) && count > 0)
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
    return Array.isArray(kept) ? kept.filter((item) => has("items", item)) : [];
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
