// The boards a comp's page proposes for the early levels.

import { activeTraits, ROWS, standing } from "js/boards.js";
import { el, tipOf } from "js/html.js";
import { compOf, holdersOf, unitOf } from "js/lookups.js";
import { emblemKey, plannerKey } from "js/planner-board.js";
import { savedBoards } from "js/saved-boards.js";
import { snap, state } from "js/state.js";
import { unitTile } from "js/tiles.js";
import { setView } from "js/views.js";

export const EARLY_INFO =
  "Ways through the early levels, derived: no match records a board before the one a player ends on.\nA row is one way, and each level is the level before it with units added. The front row's units come first.\nA ringed unit holds items: one holds the carry's items and one the tank's, each a cheaper unit of the same item group, until the level buys the carry or the tank.\nA line takes the unit that shares the most traits with the units of its own row, and each row keeps at least 30% of a level's units.\nThe derivation does not measure how strong a board is.\nClick a level to open it in the planner. Save it there under its stage and it shows here as yours. Delete the saved board and it goes.";

// The early boards a comp's page proposes: the levels of each stage, and the dearest unit a board
// of that level fields without luck.
export const EARLY_STAGES = [
  ["Stage 2", [4, 5]],
  ["Stage 3", [6, 7]],
];
const EARLY_COST = { 4: 2, 5: 3, 6: 3, 7: 4 };
const EARLY_LEVELS = Object.keys(EARLY_COST).map(Number);
const EARLY_OPTIONS = 3;
const HOLDER_CHOICES = 2;
// The least share of an early board's units that stand in the front row, and in the back.
const ROW_SHARE = 0.3;
const isFront = (id) => (unitOf(id).row ?? ROWS - 1) === 0;
const sharedTraits = (id, others) => unitOf(id).traits.reduce((sum, trait) => sum + others.filter((other) => unitOf(other).traits.includes(trait)).length, 0);

// The units that can hold a key unit's items from the first early level: the unit itself when
// that level buys it, or else the cheaper units of its item group, the final board's first.
function earlyHolders(comp, unit) {
  if (!unit) return [];
  const [first, second] = [...new Set(Object.values(EARLY_COST))].sort((a, b) => a - b);
  if (unitOf(unit).cost <= first) return [unit];
  const rank = (id) => Number(comp.core.includes(id));
  const under = (cap) => holdersOf(unit).filter((id) => unitOf(id).cost <= cap).sort((a, b) => rank(b) - rank(a) || unitOf(a).cost - unitOf(b).cost);
  return under(first).length ? under(first) : under(second);
}
// One way through the early levels, as { levels, holds }: `levels` is level → units, each level the
// one before it with units added, and `holds` is holder → the key unit whose items it holds.
// A line starts from the holder of the damage items and the holder of the tank items. It then
// takes the unit that shares the most traits with the units of its own row, from either row
// while each row keeps `ROW_SHARE` of the level's units. `core` is how much a unit of the final board counts for, and the line
// takes no unit of `avoid`.
function earlyLine(comp, damage, tank, core, avoid = new Set()) {
  const keys = [comp.carries[0], tankOf(comp)].filter(Boolean);
  const holds = {};
  if (damage && damage !== keys[0]) holds[damage] = comp.carries[0];
  if (tank && tank !== tankOf(comp)) holds[tank] = tankOf(comp);
  const holders = [...new Set([damage, tank].filter(Boolean))];
  const units = [];
  const wanted = new Set(activeTraits(comp.core).filter((trait) => trait.reached).map((trait) => trait.trait));
  const score = (id) => {
    const row = units.filter((other) => isFront(other) === isFront(id));
    const across = units.filter((other) => isFront(other) !== isFront(id));
    const final = unitOf(id).traits.some((trait) => wanted.has(trait)) ? 0.5 : 0;
    return 2 * sharedTraits(id, row) + 0.5 * sharedTraits(id, across) + (comp.core.includes(id) ? core : 0) + (keys.includes(id) ? 4 : 0) + final;
  };
  const levels = {};
  for (const level of EARLY_LEVELS) {
    const buyable = Object.keys(snap().units).filter((id) => unitOf(id).cost <= EARLY_COST[level] && unitOf(id).traits.length);
    // A holder joins at the first level that buys it.
    units.push(...holders.filter((id) => buyable.includes(id) && !units.includes(id)));
    while (units.length < level) {
      const front = units.filter(isFront).length;
      const free = buyable.filter((id) => !units.includes(id) && !avoid.has(id));
      // A row that needs every place left to reach its share takes the next unit.
      const least = Math.ceil(ROW_SHARE * level);
      const left = level - units.length;
      const owed = [least - front >= left, least - (units.length - front) >= left];
      const side = free.filter((id) => (owed[0] ? isFront(id) : owed[1] ? !isFront(id) : true));
      const [next] = (side.length ? side : free).sort((a, b) => score(b) - score(a) || unitOf(a).cost - unitOf(b).cost || (a < b ? -1 : 1));
      if (!next) break;
      units.push(next);
    }
    levels[level] = [...units];
  }
  return { levels, holds };
}
function tankOf(comp) {
  const key = comp.key_units.find((unit) => unit.role === "tank");
  return key && key.unit;
}
// The early lines of a comp, the likeliest first: one for each pairing of a damage holder and a
// tank holder, built around the final board's units and then around traits. Two lines that start
// with the same units are one line. A comp with one such line gets more, each built without the
// units the lines before it start with.
function earlyLines(comp) {
  const damages = earlyHolders(comp, comp.carries[0]).slice(0, HOLDER_CHOICES);
  const tanks = earlyHolders(comp, tankOf(comp)).slice(0, HOLDER_CHOICES);
  const lines = [];
  const seen = new Set();
  const add = (line) => {
    const key = [...line.levels[EARLY_LEVELS[1]]].sort().join();
    if (!seen.has(key)) lines.push(line);
    seen.add(key);
  };
  for (const core of [3, 1])
    for (const damage of damages.length ? damages : [undefined])
      for (const tank of tanks.length ? tanks : [undefined]) add(earlyLine(comp, damage, tank, core));
  const avoid = new Set();
  for (let more = 0; lines.length < EARLY_OPTIONS && more < EARLY_OPTIONS; more += 1) {
    const kept = new Set([damages[0], tanks[0], comp.carries[0], tankOf(comp)]);
    for (const id of lines[lines.length - 1].levels[EARLY_LEVELS[0]]) if (!kept.has(id)) avoid.add(id);
    add(earlyLine(comp, damages[0], tanks[0], 3, avoid));
  }
  return lines.slice(0, EARLY_OPTIONS);
}
// The saved board that stands in for a comp's derived board of one stage and level, as its place
// in the comp's list, or -1.
export function ownEarly(comp, stage, level) {
  return savedBoards(comp.id).findIndex((board) => board.stage === stage && (board.name === `Level ${level}` || Object.keys(board.units).length === level));
}
export function earlyBoardsHtml(comp) {
  // The front row's units, then the back row's.
  const tiles = (units, holds = {}) => {
    const tile = (id) => `<span class="${holds[id] ? "early-holder" : ""}">${unitTile(id, "s", { note: holds[id] ? `Holds ${unitOf(holds[id]).name}'s items.` : "" })}</span>`;
    const known = units.filter((id) => snap().units[id]);
    return `<span class="early-row">${known.filter(isFront).map(tile).join("")}</span><span class="early-row">${known.filter((id) => !isFront(id)).map(tile).join("")}</span>`;
  };
  const lines = earlyLines(comp);
  // A grid for each stage, so a pane too narrow for four levels puts the second stage under the first.
  return EARLY_STAGES.map(([stage, levels]) => {
    const head = levels.map((level) => `<span class="note"><b>Level ${level}</b> · ${stage}</span>`).join("");
    const options = lines.map(
      (line, option) =>
        `<span class="note">${option + 1}</span>` +
        levels.map((level) => `<div class="early-cell" data-early="${comp.id}:${level}:${option}" ${tipOf("Click to open it in the planner, where you can change it and save it for this comp.")}>${tiles(line.levels[level], line.holds)}</div>`).join(""),
    );
    const own = levels.map((level) => ownEarly(comp, stage, level));
    const yours = own.some((place) => place >= 0)
      ? `<span class="note">yours</span>` +
        own.map((place) => (place < 0 ? `<span></span>` : `<div class="early-cell" data-load="${comp.id}:${place}" ${tipOf("Your board. Click to open it in the planner.")}>${tiles(Object.values(savedBoards(comp.id)[place].units))}</div>`)).join("")
      : "";
    return `<div class="early-stage"><span></span>${head}${yours}${options.join("")}</div>`;
  }).join("");
}
// Opens one level of a comp's early line in the planner, named so that saving it stands in for that level.
function loadEarly(compId, level, option) {
  const comp = compOf(compId);
  const [stage] = EARLY_STAGES.find(([, levels]) => levels.includes(level));
  const line = earlyLines(comp)[option];
  localStorage.setItem(emblemKey(), "{}");
  localStorage.setItem(plannerKey(), JSON.stringify(standing(line.levels[level], [...comp.carries, ...Object.keys(line.holds)])));
  Object.assign(state, { saveName: `Level ${level}`, saveStage: stage, saveComp: compId });
  setView("planner");
}

export function startEarlyBoards() {
  el("detail").addEventListener("click", (event) => {
    const early = event.target.closest("[data-early]");
    if (!early) return;
    const [compId, level, option] = early.dataset.early.split(":");
    loadEarly(compId, Number(level), Number(option));
  });
}
