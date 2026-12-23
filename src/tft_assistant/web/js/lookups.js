// What the open snapshot says of a unit, an item, a trait, an augment or a comp, by its id.

import { snap, state } from "js/state.js";

export const unitOf = (id) => snap().units[id] || { name: id, cost: 0, traits: [] };
export const traitName = (id) => (snap().traits[id] || { name: id }).name;

// The units that hold an item on the largest share of their itemised boards, the largest first.
const TIP_HOLDERS = 6;
export function itemHolders(item) {
  const shares = new Map();
  for (const group of snap().item_groups || []) {
    for (const [id, held] of Object.entries(group.held || {})) {
      if (held.items[item]) shares.set(id, Math.max(shares.get(id) || 0, held.items[item][0]));
    }
  }
  return [...shares].sort((a, b) => b[1] - a[1]).slice(0, TIP_HOLDERS).map(([id]) => id);
}
export const itemName = (id) => (snap().items[id] || { name: id }).name;
export const augmentOf = (id) => (snap().augments || {})[id];
export const compOf = (id) => snap().comps.find((comp) => comp.id === id);
// How many of a comp's boards are full, and their average placement. What a comp is, from its core
// to its subcomps, is read from its full boards, so the shares and placements there compare with
// these and not with the comp's own figures. A build before 0.2.56 counted full boards alone.
export const fullBoards = (comp) => ({ boards: comp.full_boards ?? comp.boards, avg: comp.full_avg ?? comp.avg_placement });
// What makes a board a full one, in words, or "" for a build before 0.2.56.
export const fullBoardRule = () => (snap().full_board_units ? `${snap().full_board_units} or more different units with a known trait` : "");
// The comp the reader has open, or undefined when the filters leave none.
export const openedComp = () => compOf(state.comp);

// Every item a comp's boards build: its item priority, its key units' builds and its emblems.
export function builtBy(comp) {
  const holders = new Map();
  for (const key of comp.key_units) for (const note of key.build) holders.set(note.item, key.unit);
  for (const special of comp.specials) holders.set(special.item, special.holder);
  for (const pick of comp.items) holders.set(pick.item, pick.holder);
  return holders;
}

// The cheaper units of a unit's item group, cheapest first: what holds its items on the way up.
export function holdersOf(unit) {
  const group = snap().item_groups.find((g) => g.units.includes(unit));
  const cost = unitOf(unit).cost;
  return (group ? group.units : []).filter((id) => unitOf(id).cost < cost).sort((a, b) => unitOf(a).cost - unitOf(b).cost);
}

// Whether Riot's team planner lists this set, so a board has a team code.
export const hasTeamCodes = () => Object.values(snap().units).some((unit) => unit.planner_code);
// The units a player can buy, cheapest first: the playable ones Riot's team planner lists, or
// every playable unit of a set it does not list.
export const rosterUnits = () =>
  Object.keys(snap().units)
    .filter((id) => (unitOf(id).planner_code || !hasTeamCodes()) && unitOf(id).playable)
    .sort((a, b) => unitOf(a).cost - unitOf(b).cost || unitOf(a).name.localeCompare(unitOf(b).name));
