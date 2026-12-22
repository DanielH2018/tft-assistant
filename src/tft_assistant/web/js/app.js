// Starts the page: each part of it first, then the open tab.

import { startAugmentPicker } from "js/augment-picker.js";
import { AUGMENTS_INFO, augmentsHtml, startAugments } from "js/augments.js";
import { startAugmentsTab } from "js/augments-tab.js";
import { activeTraits, CORNER_IN, freeHexFor, HEXES, miniBoardHtml } from "js/boards.js";
import { startCategories } from "js/categories.js";
import { SORTS, startCompList } from "js/comp-list.js";
import { startCompName } from "js/comp-name.js";
import { startCompPage } from "js/comp-page.js";
import { EARLY_STAGES, ownEarly, startEarlyBoards } from "js/early-boards.js";
import { edits, loadEdits, nameOf, putEdits } from "js/edits.js";
import { startExplorer } from "js/explorer.js";
import { explored, loadExplorer } from "js/explorer-boards.js";
import { startFilterBox } from "js/filter-box.js";
import { showTip, startHover } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { startItemGroups } from "js/item-groups.js";
import { startItems } from "js/items.js";
import { fitWidth, MAXIMIZE, startLayout } from "js/layout.js";
import {
  builtBy, compOf, hasTeamCodes, holdersOf, itemName, openedComp, rosterUnits, traitName, unitOf,
} from "js/lookups.js";
import { startNotes } from "js/notes.js";
import { moveUnit, placesOf, startPositions } from "js/positions.js";
import { section, startSections } from "js/sections.js";
import { snap, SNAPSHOTS, state } from "js/state.js";
import { copyText, TEAM_PLACES, teamCodeOf } from "js/team.js";
import { itemIcon, traitCard, unitTile, unitTip } from "js/tiles.js";
import { render, setView, startViews } from "js/views.js";

// The reader builds a board from the roster. The board is "row,column" → unit, kept in the
// browser for each set, so it is there after a reload and needs no server.
const PLANNER = "tft-assistant.planner";
export const plannerKey = () => `${PLANNER}.${snap().selection.set}`;
function plannerBoard() {
  try {
    const kept = JSON.parse(localStorage.getItem(plannerKey()) || "{}");
    const board = {};
    for (const hex of HEXES) if (kept && snap().units[kept[hex]]) board[hex] = kept[hex];
    return board;
  } catch {
    return {};
  }
}
function keepPlanner(board) {
  localStorage.setItem(plannerKey(), JSON.stringify(board));
  renderPlanner();
}
// The emblems the board holds, as trait → 1. An emblem gives its trait to a unit that lacks it,
// so the page keeps the traits and not which unit holds which. The value is a count because a
// saved board stores it as one.
export const emblemKey = () => `${plannerKey()}.emblems`;
// The comp the board was built from: the one whose units a click put on it. The planner offers
// its page while the board still holds `COMP_PART` of its core, and forgets it once it does not.
const compKey = () => `${plannerKey()}.comp`;
function plannedComp(units) {
  const comp = compOf(localStorage.getItem(compKey()));
  const held = comp ? comp.core.filter((id) => units.includes(id)).length / comp.core.length : 0;
  if (held >= COMP_PART) return comp;
  localStorage.removeItem(compKey());
  return null;
}
// Puts a comp's core on the board beside what is there, and makes it the board's comp.
function planComp(comp, extra = []) {
  const board = plannerBoard();
  for (const id of [...comp.core, ...extra]) {
    const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  localStorage.setItem(compKey(), comp.id);
  keepPlanner(board);
}
// Replaces the planner's board with the comp's board as its page draws it, the reader's own
// places included. Given `items`, they replace the planner's selected items; without, the
// selection stays.
export function openInPlanner(comp, items) {
  localStorage.setItem(plannerKey(), JSON.stringify(placesOf(comp)));
  localStorage.removeItem(emblemKey());
  localStorage.setItem(compKey(), comp.id);
  if (items) localStorage.setItem(selectedKey(), JSON.stringify(items));
  Object.assign(state, { saveName: nameOf(comp), saveStage: "", saveComp: comp.id });
  setView("planner");
}
function plannerEmblems() {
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
function keepEmblems(emblems) {
  localStorage.setItem(emblemKey(), JSON.stringify(emblems));
  renderPlanner();
}
// A saved board is a planner board with a name and a stage, kept by the server in the `boards`
// field of the comp it is attached to, or of NO_COMP when it is attached to none. A board saved
// under the name and stage of another of its comp replaces it.
const NO_COMP = "0000000000";
const STAGES = ["", "Stage 2", "Stage 3", "Stage 4", "Late"];
Object.assign(state, { saveName: "", saveStage: "", saveComp: null });
export function savedBoards(compId) {
  try {
    const kept = JSON.parse((edits && edits[compId] && edits[compId].boards) || "[]");
    return Array.isArray(kept) ? kept.filter((board) => board && board.units) : [];
  } catch {
    return [];
  }
}
// Every saved board, as [comp id, place in its comp's list, board], attached ones first.
function allSaved() {
  const known = new Set(snap().comps.map((comp) => comp.id));
  return Object.keys(edits || {})
    .filter((id) => id === NO_COMP || known.has(id))
    .sort((a, b) => Number(a === NO_COMP) - Number(b === NO_COMP))
    .flatMap((id) => savedBoards(id).map((board, place) => [id, place, board]));
}
function putBoards(compId, boards) {
  return putEdits(compId, { boards: boards.length ? JSON.stringify(boards) : "" })
    .then(render)
    .catch((error) => {
      const shown = el("save-state");
      if (shown) shown.textContent = `not saved: ${error.message}`;
    });
}
function savePlanned() {
  const compId = state.saveComp || NO_COMP;
  const entry = { name: state.saveName.trim() || "Board", stage: state.saveStage, units: plannerBoard(), emblems: plannerEmblems() };
  const boards = savedBoards(compId).filter((board) => board.name !== entry.name || board.stage !== entry.stage);
  return putBoards(compId, [...boards, entry]);
}
function loadSaved(compId, place) {
  const board = savedBoards(compId)[place];
  if (!board) return;
  localStorage.setItem(emblemKey(), JSON.stringify(board.emblems || {}));
  localStorage.setItem(plannerKey(), JSON.stringify(board.units));
  Object.assign(state, { saveName: board.name, saveStage: board.stage || "", saveComp: compId === NO_COMP ? null : compId });
  setView("planner");
}
function startSavedBoards() {
  el("detail").addEventListener("click", (event) => {
    const unsaved = event.target.closest("[data-unsave]");
    const loaded = event.target.closest("[data-load]");
    if (unsaved) {
      const [compId, place] = unsaved.dataset.unsave.split(":");
      putBoards(compId, savedBoards(compId).filter((_, index) => index !== Number(place)));
    } else if (loaded) {
      const [compId, place] = loaded.dataset.load.split(":");
      loadSaved(compId, Number(place));
    } else if (event.target.closest("#save-board")) savePlanned();
  });
  // The save form's boxes keep what was typed across the planner's redraws.
  el("detail").addEventListener("input", (event) => {
    if (event.target.id === "save-name") state.saveName = event.target.value;
    if (event.target.id === "save-stage") state.saveStage = event.target.value;
    if (event.target.id === "save-comp") state.saveComp = event.target.value || null;
  });
}
// The saved boards of one comp, on its page. A click opens one in the planner.
export function compBoardsHtml(comp) {
  const early = EARLY_STAGES.flatMap(([stage, levels]) => levels.map((level) => ownEarly(comp, stage, level)));
  return savedBoards(comp.id)
    .map((board, place) =>
      early.includes(place)
        ? ""
        : `<div class="saved-card" data-load="${comp.id}:${place}" ${tipOf("Click to open it in the planner.")}>
        ${miniBoardHtml(board.units)}<p class="note"><b>${esc(board.name)}</b>${board.stage ? ` · ${esc(board.stage)}` : ""}</p></div>`,
    )
    .join("");
}

// One emblem for each trait that has one, by the trait's name.
function emblemItems() {
  const found = new Map();
  for (const [id, item] of Object.entries(snap().items)) if (item.emblem_of && snap().traits[item.emblem_of] && !found.has(item.emblem_of)) found.set(item.emblem_of, id);
  return [...found].sort((a, b) => traitName(a[0]).localeCompare(traitName(b[0])));
}

function togglePlanned(id) {
  const board = plannerBoard();
  const at = Object.keys(board).find((hex) => board[hex] === id);
  if (at) delete board[at];
  else {
    const hex = freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  keepPlanner(board);
}

// The comps whose core the board shares most of, as [comp, shared units, missing units].
const CLOSEST_SHOWN = 6;
// A comp is close to the board when the board holds two of its core units or one of its key
// units, when a unit on the board is an early holder for its main carry, or when it builds an
// item selected on the planner. A row is [comp, shared core units, missing core units, holders
// on the board, selected items it builds, closeness], the closest first. Closeness is the share
// of the core on the board, plus a part for the main carry or another key unit, a part for a
// holder and a part for the selected items it builds.
function closestComps(units, items = []) {
  const on = new Set(units);
  return snap()
    .comps.map((comp) => {
      const shared = comp.core.filter((id) => on.has(id));
      const held = comp.carries[0] && !on.has(comp.carries[0]) ? holdersOf(comp.carries[0]).filter((id) => on.has(id)) : [];
      const builds = builtBy(comp);
      const built = items.filter((item) => builds.has(item));
      const keyed = on.has(comp.carries[0]) ? 0.4 : comp.key_units.some((key) => on.has(key.unit)) ? 0.2 : 0;
      const close = shared.length / comp.core.length + keyed + (held.length ? 0.3 : 0) + (items.length ? (0.4 * built.length) / items.length : 0);
      return [comp, shared, comp.core.filter((id) => !on.has(id)), held, built, close, keyed];
    })
    .filter(([, shared, , held, built, , keyed]) => shared.length >= 2 || keyed || held.length || built.length)
    .sort((a, b) => b[5] - a[5] || a[0].avg_placement - b[0].avg_placement)
    .slice(0, CLOSEST_SHOWN);
}
// The items selected on the planner: ones the reader has or expects, on no unit in particular.
// They bring forward the comps that build them and the units that hold them.
const selectedKey = () => `${plannerKey()}.items`;
function plannerItems() {
  try {
    const kept = JSON.parse(localStorage.getItem(selectedKey()) || "[]");
    return Array.isArray(kept) ? kept.filter((item) => snap().items[item]) : [];
  } catch {
    return [];
  }
}
function keepItems(items) {
  localStorage.setItem(selectedKey(), JSON.stringify(items));
  renderPlanner();
}
// The items the planner offers: the craftable ones the item stats list, most held first.
export const offeredItems = () => (snap().item_stats || []).filter((stat) => stat.kind === "craftable").map((stat) => stat.item);

// The units worth adding next, each with why, the strongest reason first. A unit is suggested
// because a comp the board is close to has it in its core or plays it often, or because it takes
// a trait on the board to its next breakpoint.
const SUGGESTED = 8;

// What the real boards that hold every unit on the planner add to it. `adds` is each other unit
// with its boards and their placements summed, `rests` each set of two or more units a board
// adds, `extra` how many boards add each number of units, and `room` the most units a tenth of
// the boards add. It is null with nothing on the board, before the boards load, and when fewer
// than `LIKE_BOARDS` hold the units: the comps then decide what is suggested.
const LIKE_BOARDS = 20;
const LIKE_SHARE = 0.05;
function plannerContext(units) {
  const boards = explored.get(snap().explorer);
  const on = new Set(units);
  if (!Array.isArray(boards) || !on.size) return null;
  const like = boards.filter((board) => [...on].every((id) => board.units.some((unit) => unit.id === id)));
  if (like.length < LIKE_BOARDS) return null;
  const buyable = new Set(rosterUnits());
  const adds = new Map();
  const rests = new Map();
  const extra = new Map();
  let placed = 0;
  for (const board of like) {
    const rest = [...new Set(board.units.map((unit) => unit.id))].filter((id) => !on.has(id) && buyable.has(id)).sort();
    placed += board.placement;
    extra.set(rest.length, (extra.get(rest.length) || 0) + 1);
    for (const id of rest) {
      const seen = adds.get(id) || [0, 0];
      adds.set(id, [seen[0] + 1, seen[1] + board.placement]);
    }
    if (rest.length < 2) continue;
    const seen = rests.get(rest.join(",")) || { add: rest, boards: 0, placed: 0 };
    rests.set(rest.join(","), { ...seen, boards: seen.boards + 1, placed: seen.placed + board.placement });
  }
  const room = Math.max(0, ...[...extra].filter(([, count]) => count / like.length >= 0.1).map(([size]) => size));
  return { on: on.size, boards: like.length, avg: placed / like.length, adds, rests, extra, room };
}
// The selected items a unit holds on real boards, as [item, share of its itemised boards,
// placement with it], from its item group, the most held first.
function selectedOn(id, items) {
  const held = (snap().item_groups.find((group) => group.units.includes(id)) || { held: {} }).held[id];
  return items
    .filter((item) => held && held.items[item])
    .map((item) => [item, ...held.items[item]])
    .sort((a, b) => b[1] - a[1]);
}
const theseUnits = (context) => (context.on === 1 ? "this unit" : `these ${context.on} units`);

// With real boards that hold the planner's units, the units those boards add come first, each
// with the share of the boards that add it. The comps fill the list only while the boards still
// add more than two units: on a nearly whole board a unit from another comp's core is noise.
function suggestions(units, emblems, items, context) {
  const on = new Set(units);
  const buyable = new Set(rosterUnits());
  const fromBoards = context
    ? [...context.adds]
        .filter(([, [count]]) => count / context.boards >= LIKE_SHARE)
        .sort((a, b) => b[1][0] - a[1][0])
        .slice(0, SUGGESTED)
        .map(([id, [count, placed]]) => ({
          id,
          share: count / context.boards,
          reasons: [`On ${pct(count / context.boards)} of the ${context.boards.toLocaleString()} boards that hold ${theseUnits(context)}.`, `Those boards place ${(placed / count).toFixed(2)}; all the boards that hold ${theseUnits(context)} place ${context.avg.toFixed(2)}.`],
        }))
    : [];
  if (context && context.room <= 2) return fromBoards;
  const found = new Map();
  const add = (id, score, reason) => {
    if (on.has(id) || !buyable.has(id)) return;
    const entry = found.get(id) || { id, score: 0, reasons: [] };
    entry.score += score;
    entry.reasons.push([score, reason]);
    found.set(id, entry);
  };
  for (const [comp, shared, , held, built, close] of closestComps(units, items)) {
    const why = [
      shared.length && `this board holds ${shared.length} of its ${comp.core.length} core units`,
      held.length && `${unitOf(held[0]).name} holds items for its carry`,
      built.length && `it builds ${built.map(itemName).join(" and ")}`,
    ].filter(Boolean);
    for (const id of comp.core) add(id, 2 * close, `In the core of ${nameOf(comp)}: ${why.join(", ")}.`);
    for (const flexed of comp.flex.flat()) for (const id of flexed.units) add(id, close * flexed.share, `On ${pct(flexed.share)} of ${nameOf(comp)} boards.`);
  }
  for (const item of items) {
    for (const group of snap().item_groups) {
      for (const id of group.units) {
        const held = (group.held || {})[id];
        if (held && held.items[item]) add(id, held.items[item][0], `Holds ${itemName(item)} on ${pct(held.items[item][0])} of its itemised boards, placing ${held.items[item][1].toFixed(2)}.`);
      }
    }
  }
  for (const { trait, count, next } of activeTraits(units, emblems)) {
    if (next - count !== 1) continue;
    for (const id of buyable) if (unitOf(id).traits.includes(trait)) add(id, 0.5, `Takes ${traitName(trait)} to ${next}.`);
  }
  const fromComps = [...found.values()]
    .filter((entry) => !fromBoards.some((listed) => listed.id === entry.id))
    .map((entry) => ({ ...entry, reasons: entry.reasons.sort((a, b) => b[0] - a[0]).map(([, reason]) => reason) }))
    .sort((a, b) => b.score - a.score || unitOf(a.id).cost - unitOf(b.id).cost);
  return [...fromBoards, ...fromComps].slice(0, SUGGESTED);
}

// Groups of units worth adding together, from the comps the board is closest to: the rest of a
// comp's core, and its most played subcomp, which fills its board. A group lists only the units the
// board lacks, and needs two of them.
const BOARD_GROUPS = 3;
const WHOLE_BOARDS = 2;
const COMP_PART = 0.75;
const REST_BOARDS = 5;
const REST_SHARE = 0.02;
function suggestedGroups(units, items, context) {
  const on = new Set(units);
  const buyable = new Set(rosterUnits());
  const adding = (ids) => [...new Set(ids)].filter((id) => !on.has(id) && buyable.has(id));
  const coreWith = (comp, add) => comp.core.filter((id) => on.has(id) || add.includes(id)).length;
  // The comp a set of units makes with the board: the one whose core they fill most of, when
  // they add to it and fill `COMP_PART` of it.
  const madeWith = (add) => {
    const part = (comp) => coreWith(comp, add) / comp.core.length;
    const best = snap()
      .comps.filter((comp) => add.some((id) => comp.core.includes(id)))
      .sort((a, b) => part(b) - part(a))[0];
    return best && part(best) >= COMP_PART ? best : null;
  };
  const rows = [];
  const seen = new Set();
  const push = (row) => {
    const key = row.add.length ? [...row.add].sort().join(",") : `comp ${row.comp.id}`;
    if (!seen.has(key)) rows.push(row);
    seen.add(key);
  };
  const fromBoards = context
    ? [...context.rests.values()].filter((rest) => rest.boards >= REST_BOARDS && rest.boards / context.boards >= REST_SHARE).sort((a, b) => b.boards - a.boards)
    : [];
  for (const rest of fromBoards.slice(0, BOARD_GROUPS)) {
    const comp = madeWith(rest.add);
    push({
      add: rest.add,
      comp,
      note: comp ? `makes ${coreWith(comp, rest.add)} of ${comp.core.length} core` : "",
      why: `${rest.boards.toLocaleString()} of the ${context.boards.toLocaleString()} boards that hold ${theseUnits(context)} add exactly these: ${pct(rest.boards / context.boards)} of them, placing ${(rest.placed / rest.boards).toFixed(2)}.`,
    });
  }
  closestComps(units, items).forEach(([comp, shared, missing, held, built], index) => {
    const add = adding(missing);
    const note = [
      `${shared.length} of ${comp.core.length} core`,
      held.length && `${unitOf(held[0]).name} holds for ${unitOf(comp.carries[0]).name}`,
      built.length && `builds ${built.length} of your item${items.length === 1 ? "" : "s"}`,
    ].filter(Boolean);
    push({ add, comp, note: note.join(" · "), why: add.length ? `The rest of the core of ${nameOf(comp)}.` : "" });
    // One whole board a comp, its most played, for the closest comps, where the real boards leave room for it.
    const sub = index < WHOLE_BOARDS && (comp.subcomps || [])[0];
    const whole = sub ? adding([...missing, ...sub.units]) : [];
    if (whole.length > add.length && (!context || whole.length <= context.room)) {
      push({ add: whole, comp, note: "a whole board", why: `The core of ${nameOf(comp)} with the units on ${pct(sub.share)} of its boards, which place ${sub.avg_placement.toFixed(2)}.` });
    }
  });
  return rows;
}

// What a unit on the board usually holds, and the comps it matters in. The items are the ones it
// holds most on real boards, from its item group. A comp lists it when it is one of the comp's
// key units or holds one of the comp's priority items.
const ROLE_ORDER = ["Main carry", "Carry", "Main tank", "Holds items"];
function unitAdvice(id) {
  const group = snap().item_groups.find((candidate) => candidate.held && candidate.units.includes(id));
  const items = group
    ? Object.entries(group.held[id].items)
        .map(([item, [share, avg]]) => [item, share, avg])
        .sort((a, b) => b[1] - a[1])
        .slice(0, 4)
    : [];
  const comps = [...snap().comps]
    .sort(SORTS.play)
    .map((comp) => {
      const key = comp.key_units.find((candidate) => candidate.unit === id);
      const role = key ? (comp.carries[0] === id ? "Main carry" : key.role === "tank" ? "Main tank" : "Carry") : comp.items.some((pick) => pick.holder === id) ? "Holds items" : null;
      return [comp, role];
    })
    .filter(([, role]) => role)
    .sort((a, b) => ROLE_ORDER.indexOf(a[1]) - ROLE_ORDER.indexOf(b[1]))
    .slice(0, 3);
  // The comps whose main carry is a costlier unit of this unit's item group: it holds their items early.
  const holds = [...snap().comps]
    .sort(SORTS.play)
    .filter((comp) => comp.carries[0] && !comps.some(([own]) => own === comp) && holdersOf(comp.carries[0]).includes(id))
    .slice(0, 3)
    .map((comp) => [comp, `Early holder for ${unitOf(comp.carries[0]).name}`]);
  return { items, comps: [...comps, ...holds] };
}

// A unit with a variant for each origin is named "Lux (Fae)". In the roster the variants stand in
// a row after the unit, so each is labelled with its origin alone, which fits under a tile.
const variantOf = (id) => (unitOf(id).name.match(/^.+ \((.+)\)$/) || [])[1];

// The roster groups its units by cost, by origin or by trait, where a trait is a class and a unit
// stands under each of its origins or traits. A unit with none of the kind stands in a last
// group. A set whose file names no origins has no Origin grouping, and its traits are all classes.
const ROSTER_BY = "tft-assistant.roster-by";
const ROSTER_GROUPINGS = [
  ["cost", "Cost"],
  ["origin", "Origin"],
  ["trait", "Trait"],
];
const isOrigin = (trait) => Boolean((snap().traits[trait] || {}).origin);
const rosterGroupings = () => ROSTER_GROUPINGS.filter(([key]) => key !== "origin" || Object.keys(snap().traits).some(isOrigin));
state.rosterBy = localStorage.getItem(ROSTER_BY) || "cost";
function rosterGroups() {
  if (!rosterGroupings().some(([key]) => key === state.rosterBy)) state.rosterBy = "cost";
  const groups = new Map();
  const add = (key, label, id) => groups.set(key, { label, ids: [...((groups.get(key) || {}).ids || []), id] });
  const none = { origin: "No origin", trait: "No trait" }[state.rosterBy];
  for (const id of rosterUnits()) {
    if (state.rosterBy === "cost") {
      add(unitOf(id).cost, `${unitOf(id).cost} cost`, id);
      continue;
    }
    const held = unitOf(id).traits.filter((trait) => isOrigin(trait) === (state.rosterBy === "origin"));
    for (const trait of held) add(trait, traitName(trait), id);
    if (!held.length) add(null, none, id);
  }
  const ordered = [...groups.values()];
  return state.rosterBy === "cost" ? ordered : ordered.sort((a, b) => (a.label === none) - (b.label === none) || a.label.localeCompare(b.label));
}

function rosterHtml(board) {
  const on = new Set(Object.values(board));
  const buttons = rosterGroupings().map(([key, label]) => `<button data-roster-by="${key}" class="${key === state.rosterBy ? "on" : ""}">${label}</button>`).join("");
  return `<div class="stat-kinds roster-by"><span class="note">Group by</span>${buttons}</div>${rosterGroups()
    .map(
      ({ label, ids }) => `<div class="roster-cost"><span class="note">${esc(label)}</span>${ids
        .map((id) => `<span class="pick ${on.has(id) ? "on" : ""}" data-pick="${id}">${unitTile(id, "m", { label: variantOf(id), note: on.has(id) ? "Click to take it off the board." : "Click to put it on the board." })}</span>`)
        .join("")}</div>`,
    )
    .join("")}`;
}

function plannerHtml(board) {
  const units = Object.values(board);
  const lines = [0, 1, 2, 3].map((row) => {
    const hexes = CORNER_IN.map((column) => {
      const id = board[`${row},${column}`];
      const unit = id && unitOf(id);
      const image = unit && unit.icon ? `<img src="${esc(unit.icon)}" alt="" draggable="false">` : "";
      return `<span class="hex" data-hex="${row},${column}" ${id ? `draggable="true" data-unit="${esc(id)}" ${unitTip(id, "Drag to move it. Click to take it off the board.")}` : ""}>${image}</span>`;
    });
    return `<div class="line">${hexes.join("")}</div>`;
  });
  const emblems = plannerEmblems();
  const emblemRow = emblemItems()
    .map(([trait, item]) => {
      const held = emblems[trait] || 0;
      return `<span class="emblem ${held ? "on" : ""}" data-emblem="${esc(trait)}" >${itemIcon(item, { note: held ? "On the board. Click to take it off." : "Click to add it." })}</span>`;
    })
    .join("");
  const selected = plannerItems();
  const context = plannerContext(units);
  const suggested = suggestions(units, emblems, selected, context)
    .map(
      ({ id, reasons, share }) =>
        `<span class="pick offer" data-pick="${id}">${unitTile(id, "m", { note: [...reasons.slice(0, 4), ...selectedOn(id, selected).map(([item, held, avg]) => `Holds ${itemName(item)} on ${pct(held)} of its itemised boards, placing ${avg.toFixed(2)}.`), "Click to add it."].join("\n") })}${share ? `<span class="note offer-share">${pct(share)}</span>` : ""}<span class="offer-items">${selectedOn(id, selected).map(([item]) => itemIcon(item)).join("")}</span></span>`,
    )
    .join("");
  const boardComp = plannedComp(units);
  const groups = suggestedGroups(units, selected, context)
    .map(({ add, comp, note, why }) => {
      const tiles = add.length
        ? `<span class="group-tiles" data-picks="${add.join(",")}" data-picks-comp="${comp ? comp.id : ""}" ${tipOf(why, add.length > 1 ? "Click to add them all." : "Click to add it.")}>${add.map((id) => unitTile(id, "s")).join("")}</span>`
        : `<span class="group-tiles note">core on the board</span>`;
      const chip = comp ? `<span class="plays" data-plan-comp="${comp.id}" ${tipOf(nameOf(comp), "Click to put its core on the board.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>` : "";
      return `<div class="suggest-group">${tiles}${chip}${note ? `<span class="note">${esc(note)}</span>` : ""}</div>`;
    })
    .join("");
  const fielded = [...new Set(units)]
    .sort((a, b) => unitOf(b).cost - unitOf(a).cost || unitOf(a).name.localeCompare(unitOf(b).name))
    .map((id) => {
      const { items, comps } = unitAdvice(id);
      const held = items.map(([item, share, avg]) => itemIcon(item, { note: `${itemName(item)}: on ${pct(share)} of its itemised boards, placing ${avg.toFixed(2)} there.` })).join("");
      const plays = comps
        .map(([comp, role]) => `<span class="plays" data-plan-comp="${comp.id}" ${tipOf(`${role} in ${nameOf(comp)}.`, "Click to put its core on the board.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>`)
        .join("");
      return `<div class="fielded">${unitTile(id, "s")}<span class="suggest-name">${esc(unitOf(id).name)}</span>
        <span class="fielded-items">${held || `<span class="note">no usual items</span>`}</span><span class="fielded-comps">${plays}</span></div>`;
    })
    .join("");
  const traits = activeTraits(units, emblems)
    .map(({ trait, count, breakpoints, reached, next }) => {
      const { icon } = snap().traits[trait] || {};
      const tip = traitCard(trait, {
        count,
        units: units.filter((id) => unitOf(id).traits.includes(trait)),
        note: [reached ? `${count} reaches ${breakpoints[reached - 1]}` : `${count} of the ${breakpoints[0] || "?"} it needs`, next ? `${next - count} more for ${next}` : ""].filter(Boolean).join(" · "),
      });
      return `<span class="trait ${reached ? "top" : ""}" ${tip}>${icon ? `<img src="${esc(icon)}" alt="">` : ""}${count}${next ? `/${next}` : ""} ${esc(traitName(trait))}</span>`;
    })
    .join("");
  // A carry's items come first: they decide the comp, and a tank takes what is left.
  const offered = (items) =>
    items
      .map((item) => `<span class="emblem ${selected.includes(item) ? "on" : ""}" data-select-item="${esc(item)}" ${tipOf(itemName(item), selected.includes(item) ? "Click to unselect it." : "Click to select it: an item you have or expect.")}>${itemIcon(item)}</span>`)
      .join("");
  const itemRow = [
    ["Carry", offeredItems().filter((item) => !snap().items[item].defensive)],
    ["Tank", offeredItems().filter((item) => snap().items[item].defensive)],
  ]
    .filter(([, items]) => items.length)
    .map(([kind, items]) => `<div class="item-kind"><span class="note">${kind}</span><div class="row emblems">${offered(items)}</div></div>`)
    .join("");
  const attachable = [...snap().comps].sort((a, b) => nameOf(a).localeCompare(nameOf(b)));
  const saved = allSaved()
    .map(([compId, place, kept]) => {
      const comp = compOf(compId);
      const about = [kept.stage, comp ? nameOf(comp) : "no comp", `${Object.keys(kept.units).length} units`].filter(Boolean).join(" · ");
      return `<div class="saved-row" data-load="${compId}:${place}" ${tipOf("Click to put it on the board.")}>
        <span class="saved-name">${esc(kept.name)}</span><span class="note">${esc(about)}</span>
        <button class="line-button" data-unsave="${compId}:${place}" ${tipOf("Delete this saved board.")}>×</button></div>`;
    })
    .join("");
  const saving = edits
    ? `<div class="save-form">
        <input id="save-name" maxlength="40" placeholder="name" value="${esc(state.saveName)}">
        <select id="save-stage">${STAGES.map((stage) => `<option value="${stage}" ${stage === state.saveStage ? "selected" : ""}>${stage || "any stage"}</option>`).join("")}</select>
        <select id="save-comp"><option value="">no comp</option>${attachable.map((comp) => `<option value="${comp.id}" ${comp.id === state.saveComp ? "selected" : ""}>${esc(nameOf(comp))}</option>`).join("")}</select>
        <button id="save-board" ${units.length ? "" : "disabled"} ${tipOf("Keep this board under the name and stage. A board of the same name, stage and comp is replaced.")}>Save</button>
        <span class="note" id="save-state"></span></div>
      <div>${saved || `<span class="note">No saved board yet.</span>`}</div>`
    : "";
  const cut = units.length > TEAM_PLACES ? `the first ${TEAM_PLACES} of ${units.length} units` : `${units.length} units`;
  return `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>Planner</h1>
      ${hasTeamCodes() ? `<button id="copy-plan" ${tipOf(teamCodeOf(units), cut)}>Copy team code</button>` : ""}
      <button id="clear-plan" ${tipOf("Take every unit off the board.")}>Clear</button>${
        boardComp ? `<button id="open-comp" data-open="${boardComp.id}" ${tipOf(`The board holds ${boardComp.core.filter((id) => units.includes(id)).length} of the ${boardComp.core.length} core units of ${nameOf(boardComp)}.`, "Click to open its page.")}>Open ${esc(nameOf(boardComp))}</button>` : ""
      }</div>
      <p class="stats">${units.length} unit${units.length === 1 ? "" : "s"} on the board. Click a unit in the roster to add it, and drag it on the board to place it.</p></header>
    <div class="flow">
      ${section("Board", `<div class="board planner-board" ${tipOf("The front row is at the top.")}>${lines.join("")}</div>`)}
      ${section("Traits", `<div class="row">${traits || `<span class="note">no unit on the board</span>`}</div>`, { width: "wraps" })}
      ${itemRow ? section("Items", `<div>${itemRow}</div>`, { width: "wraps wide", info: "Items you have or expect, on no unit in particular, each kind with its most held first.\nTank: the recipe has a defensive component and no offensive one. Carry: every other item.\nA selected item brings forward the comps that build it and the units that hold it." }) : ""}
      ${section("Emblems", `<div class="row emblems">${emblemRow || `<span class="note">This set's data names no emblem.</span>`}</div>`, { width: "wraps" })}
      ${boardComp && augmentsHtml(boardComp) ? section("Augments", `<div><span class="note">${esc(nameOf(boardComp))}</span>${augmentsHtml(boardComp)}</div>`, { info: AUGMENTS_INFO }) : ""}
      ${fielded ? section("On the board", `<div>${fielded}</div>`, { info: "Each unit on the board, with the items it holds most on real boards and the comps it carries, tanks or holds items for.\nClick a comp to put its core on the board." }) : ""}
      ${section("Suggested groups", `<div>${groups || `<span class="note">No comp is close to this board.</span>`}</div>`, {
        info: "Units worth adding together, each row with the comp it makes.\nThe first rows are sets the real boards that hold every unit here add, exactly; the hover card gives the share and the placement. A comp is named beside one when the board and the set hold three quarters of its core.\nThe other rows are the comps this board is close to, each with the core units still missing, and for the two closest a whole board. A comp is close when the board holds two of its core units or one of its key units, when a unit on the board is an early holder for its carry, or when it builds a selected item.\nClick the units to add them all, and the comp to put its core on the board. A button at the top then opens the comp's page, for as long as the board holds three quarters of its core.",
      })}
      ${section("Suggested units", `<div><div class="row suggested">${suggested || `<span class="note">${context ? "The boards that hold these units add no unit often enough to name." : "Put a unit on the board or select an item."}</span>`}</div></div>`, {
        info: "Units worth adding next.\nA unit with a share under it is one the real boards that hold every unit here add, on a twentieth of them or more. When those boards add two units or fewer, only such units are listed.\nA unit with no share is listed because a comp this board is close to has it in its core or plays it often, because it holds a selected item, or because it takes a trait on the board to its next breakpoint.\nA selected item is drawn under each unit that holds it on real boards.\nClick one to add it.",
        width: "wraps",
      })}
      ${saving ? section("Saved boards", `<div>${saving}</div>`, { info: "Boards kept by the server, each with a name and a stage.\nA board attached to a comp also shows on that comp's page." }) : ""}
    </div></div>`;
}

export function renderPlanner() {
  showTip(null);
  loadExplorer();
  const board = plannerBoard();
  el("roster").innerHTML = rosterHtml(board);
  el("detail").innerHTML = plannerHtml(board);
  fitWidth();
}

function movePlanned(from, to) {
  const board = plannerBoard();
  if (from === to || !board[from]) return;
  const [moved, other] = [board[from], board[to]];
  board[to] = moved;
  if (other) board[from] = other;
  else delete board[from];
  keepPlanner(board);
}

function startRoster() {
  el("roster").addEventListener("click", (event) => {
    const pick = event.target.closest("[data-pick]");
    const by = event.target.closest("[data-roster-by]");
    if (pick) togglePlanned(pick.dataset.pick);
    else if (by) {
      state.rosterBy = by.dataset.rosterBy;
      localStorage.setItem(ROSTER_BY, state.rosterBy);
      renderPlanner();
    }
  });
}

function startPlanner() {
  el("detail").addEventListener("click", (event) => {
    if (state.view !== "planner") return;
    const hex = event.target.closest(".planner-board .hex[data-tip]");
    if (hex) {
      const board = plannerBoard();
      delete board[hex.dataset.hex];
      keepPlanner(board);
    } else if (event.target.closest("[data-select-item]")) {
      const item = event.target.closest("[data-select-item]").dataset.selectItem;
      const items = plannerItems();
      keepItems(items.includes(item) ? items.filter((other) => other !== item) : [...items, item]);
    } else if (event.target.closest("[data-emblem]")) {
      const trait = event.target.closest("[data-emblem]").dataset.emblem;
      const emblems = plannerEmblems();
      if (emblems[trait]) delete emblems[trait];
      else emblems[trait] = 1;
      keepEmblems(emblems);
    } else if (event.target.closest("[data-plan-comp]")) {
      planComp(compOf(event.target.closest("[data-plan-comp]").dataset.planComp));
    } else if (event.target.closest("[data-picks]")) {
      const picked = event.target.closest("[data-picks]").dataset;
      const comp = compOf(picked.picksComp);
      const board = plannerBoard();
      for (const id of picked.picks.split(",")) {
        const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
        if (hex) board[hex] = id;
      }
      if (comp) localStorage.setItem(compKey(), comp.id);
      keepPlanner(board);
    } else if (event.target.closest("[data-pick]")) {
      togglePlanned(event.target.closest("[data-pick]").dataset.pick);
    } else if (event.target.closest("#clear-plan")) {
      localStorage.removeItem(emblemKey());
      localStorage.removeItem(selectedKey());
      localStorage.removeItem(compKey());
      keepPlanner({});
    } else if (event.target.closest("#copy-plan")) {
      copyText(teamCodeOf(Object.values(plannerBoard()))).then(() => {
        const button = el("copy-plan");
        if (button) button.textContent = "Copied";
      });
    }
  });
}

// A unit is dragged from its hex to another hex of the same board.
let heldHex = null;
function startDragging() {
  el("detail").addEventListener("dragstart", (event) => {
    const hex = event.target.closest(".hex[draggable]");
    if (!hex) return;
    heldHex = hex.dataset.hex;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", heldHex);
    showTip(null);
  });
  el("detail").addEventListener("dragover", (event) => {
    if (heldHex && event.target.closest(".board .hex")) event.preventDefault();
  });
  el("detail").addEventListener("drop", (event) => {
    const hex = event.target.closest(".board .hex");
    const comp = openedComp();
    if (!hex || !heldHex || !comp) return;
    event.preventDefault();
    if (state.view === "planner") movePlanned(heldHex, hex.dataset.hex);
    else moveUnit(comp, heldHex, hex.dataset.hex);
    heldHex = null;
  });
  el("detail").addEventListener("dragend", () => (heldHex = null));
}

startLayout();
startHover();
startViews();
startSections();
startCompName();
startNotes();
startPositions();
startCategories();
startCompPage();
startRoster();
startPlanner();
startSavedBoards();
startEarlyBoards();
startExplorer();
startDragging();
startFilterBox();
startCompList();
startItems();
startItemGroups();
startAugments();
startAugmentPicker();
startAugmentsTab();
if (SNAPSHOTS.length) {
  render();
  loadEdits();
}
else el("detail").innerHTML = `<p class="empty">No snapshot yet. A snapshot needs 1,000 boards of the live patch, and a new store gets them within its first crawl.</p>`;
