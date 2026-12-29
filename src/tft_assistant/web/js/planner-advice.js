// What the planner suggests for a board, from the comps it is close to and the real boards that hold its units.

import { activeTraits } from "js/boards.js";
import { SORTS } from "js/comp-list.js";
import { nameOf } from "js/edits.js";
import { loadedBoards } from "js/explorer-boards.js";
import { pct } from "js/html.js";
import { builtBy, holdersOf, itemName, rosterUnits, traitName, unitName, unitOf } from "js/lookups.js";
import { COMP_PART } from "js/planner-board.js";
import { snap } from "js/state.js";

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
export function plannerContext(units) {
  const boards = loadedBoards();
  const on = new Set(units);
  if (!boards || !on.size) return null;
  const { units: names, placement, unitsAt, unit } = boards;
  const wanted = [...on].map((id) => names.indexOf(id));
  const buyable = new Set(rosterUnits());
  const addable = names.map((id) => !on.has(id) && buyable.has(id));
  const added = names.map(() => [0, 0]);
  const rests = new Map();
  const extra = new Map();
  let placed = 0;
  let like = 0;
  for (let board = 0; board < boards.count; board += 1) {
    const fielded = unit.subarray(unitsAt[board], unitsAt[board + 1]);
    if (!wanted.every((id) => fielded.includes(id))) continue;
    // A board's units are in the order of their numbers, so copies of one stand together.
    const rest = fielded.filter((id, at) => addable[id] && id !== fielded[at - 1]);
    like += 1;
    placed += placement[board];
    extra.set(rest.length, (extra.get(rest.length) || 0) + 1);
    for (const id of rest) {
      added[id][0] += 1;
      added[id][1] += placement[board];
    }
    if (rest.length < 2) continue;
    const key = rest.join(",");
    const seen = rests.get(key);
    if (seen) {
      seen.boards += 1;
      seen.placed += placement[board];
    } else rests.set(key, { add: Array.from(rest, (id) => names[id]), boards: 1, placed: placement[board] });
  }
  if (like < LIKE_BOARDS) return null;
  const adds = new Map(names.map((id, number) => [id, added[number]]).filter(([, [count]]) => count));
  const room = Math.max(0, ...[...extra].filter(([, count]) => count / like >= 0.1).map(([size]) => size));
  return { on: on.size, boards: like, avg: placed / like, adds, rests, extra, room };
}
// The selected items a unit holds on real boards, as [item, share of its itemised boards,
// placement with it], from its item group, the most held first.
export function selectedOn(id, items) {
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
export function suggestions(units, emblems, items, context, kit = {}) {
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
      held.length && `${unitName(held[0])} holds items for its carry`,
      built.length && `it builds ${built.map(itemName).join(" and ")}`,
    ].filter(Boolean);
    for (const id of comp.core) add(id, 2 * close, `In the core of ${nameOf(comp)}: ${why.join(", ")}.`);
    for (const flexed of comp.flex.flat()) for (const id of flexed.units) add(id, close * flexed.share, `On ${pct(flexed.share)} of full ${nameOf(comp)} boards.`);
  }
  for (const item of items) {
    for (const group of snap().item_groups) {
      for (const id of group.units) {
        const held = (group.held || {})[id];
        if (held && held.items[item]) add(id, held.items[item][0], `Holds ${itemName(item)} on ${pct(held.items[item][0])} of its itemised boards, placing ${held.items[item][1].toFixed(2)}.`);
      }
    }
  }
  for (const { trait, count, next, each } of activeTraits(units, emblems, kit)) {
    if (!next || next - count > each) continue;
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
const REST_BOARDS = 5;
const REST_SHARE = 0.02;
export function suggestedGroups(units, items, context) {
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
      held.length && `${unitName(held[0])} holds for ${unitName(comp.carries[0])}`,
      built.length && `builds ${built.length} of your item${items.length === 1 ? "" : "s"}`,
    ].filter(Boolean);
    push({ add, comp, note: note.join(" · "), why: add.length ? `The rest of the core of ${nameOf(comp)}.` : "" });
    // One whole board a comp, its most played, for the closest comps, where the real boards leave room for it.
    const sub = index < WHOLE_BOARDS && (comp.subcomps || [])[0];
    const whole = sub ? adding([...missing, ...sub.units]) : [];
    if (whole.length > add.length && (!context || whole.length <= context.room)) {
      push({ add: whole, comp, note: "a whole board", why: `The core of ${nameOf(comp)} with the units on ${pct(sub.share)} of its full boards, which place ${sub.avg_placement.toFixed(2)}.` });
    }
  });
  return rows;
}

// What a unit on the board usually holds, and the comps it matters in. The items are the ones it
// holds most on real boards, from its item group. A comp lists it when it is one of the comp's
// key units or holds one of the comp's priority items.
const ROLE_ORDER = ["Main carry", "Carry", "Main tank", "Holds items"];
export function unitAdvice(id) {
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
    .map((comp) => [comp, `Early holder for ${unitName(comp.carries[0])}`]);
  return { items, comps: [...comps, ...holds] };
}
