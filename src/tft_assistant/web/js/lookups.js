// What the open snapshot says of a unit, an item, a trait, an augment or a comp, by its id.

import { snap, state } from "js/state.js";

// The tiers of an augment, and the stages of the three picks that offer one.
export const TIER_NAMES = { 1: "Silver", 2: "Gold", 3: "Prismatic" };
export const STAGE_NAMES = { 1: "2-1", 2: "3-2", 3: "4-2" };

export const unitOf = (id) => snap().units[id] || { name: id, cost: 0, traits: [] };
export const traitName = (id) => (snap().traits[id] || { name: id }).name;
// The name the page shows for each unit. Two units of a set can share a name, so such a unit's name
// carries a trait that only it has, as in "Lux (Fae)", or its id when no trait tells them apart.
function shownNames(units) {
  const sharing = new Map();
  for (const [id, { name }] of Object.entries(units)) sharing.set(name, [...(sharing.get(name) || []), id]);
  const names = new Map();
  for (const [name, ids] of sharing) {
    for (const id of ids) {
      if (ids.length === 1) {
        names.set(id, name);
        continue;
      }
      const own = units[id].traits.filter((trait) => !ids.some((other) => other !== id && units[other].traits.includes(trait)));
      const told = own.find((trait) => (snap().traits[trait] || {}).origin) || own[0];
      names.set(id, `${name} (${told ? traitName(told) : id})`);
    }
  }
  return names;
}
// Worked out once for each snapshot, since every picture of a unit asks for its name.
const namesOfSnapshot = new WeakMap();
export function unitName(id) {
  if (!namesOfSnapshot.has(snap())) namesOfSnapshot.set(snap(), shownNames(snap().units));
  return namesOfSnapshot.get(snap()).get(id) || id;
}

// The units that hold an item on the largest share of their itemised boards, the largest first.
const TIP_HOLDERS = 6;
export function itemHolders(item) {
  const shares = new Map();
  for (const group of snap().item_groups) {
    for (const [id, held] of Object.entries(group.held)) {
      if (held.items[item]) shares.set(id, Math.max(shares.get(id) || 0, held.items[item][0]));
    }
  }
  return [...shares].sort((a, b) => b[1] - a[1]).slice(0, TIP_HOLDERS).map(([id]) => id);
}
export const itemName = (id) => (snap().items[id] || { name: id }).name;
export const augmentOf = (id) => snap().augments[id];
export const compOf = (id) => snap().comps.find((comp) => comp.id === id);
// How many of a comp's boards are full, and their average placement. What a comp is, from its core
// to its subcomps, is read from its full boards, so the shares and placements there compare with
// these and not with the comp's own figures.
export const fullBoards = (comp) => ({ boards: comp.full_boards, avg: comp.full_avg });
// What makes a board a full one, in words.
export const fullBoardRule = () => `${snap().full_board_units} or more different units with a known trait`;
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

// The units a comp fields: its core, then every option of its flex slots.
export const fieldedBy = (comp) => [...comp.core, ...comp.flex.flat().flatMap((option) => option.units)];

// The units that build alike with a unit, its own included, or undefined when it holds too few items.
export const groupOf = (unit) => snap().item_groups.find((group) => group.units.includes(unit));
// The cheaper units of a unit's item group, cheapest first: what holds its items on the way up.
export function holdersOf(unit) {
  const { cost } = unitOf(unit);
  return (groupOf(unit)?.units ?? []).filter((id) => unitOf(id).cost < cost).sort((a, b) => unitOf(a).cost - unitOf(b).cost);
}

// Whether Riot's team planner lists this set, so a board has a team code.
export const hasTeamCodes = () => Object.values(snap().units).some((unit) => unit.planner_code);
// The units a player can buy, cheapest first.
export const rosterUnits = () =>
  Object.keys(snap().units)
    .filter((id) => unitOf(id).buyable)
    .sort((a, b) => unitOf(a).cost - unitOf(b).cost || unitOf(a).name.localeCompare(unitOf(b).name));

// A unit passes a filter that is part of its name, of one of its traits' names or of its cost:
// "4", "4 cost" and "cost 4" all list the 4-cost units.
export function unitPasses(id, phrase) {
  const unit = unitOf(id);
  const asked = phrase.toLowerCase().replace("-", " ").trim();
  if (/^\d+$/.test(asked)) return unit.cost === Number(asked);
  return [unit.name, `${unit.cost} cost`, `cost ${unit.cost}`, ...unit.traits.map(traitName)].some((name) => name.toLowerCase().includes(asked));
}
