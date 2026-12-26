// What a filter of the Explorer tab asks of a board.

import { itemName, traitName, unitOf } from "js/lookups.js";
import { snap } from "js/state.js";

// The thing a name names: the one whose name is the text, or starts with it, or holds it, the
// shortest name first.
function named(table, text, nameOf_) {
  const found = Object.keys(table)
    .map((id) => [id, nameOf_(id).toLowerCase()])
    .filter(([, name]) => name.includes(text))
    .sort((a, b) => Number(b[1] === text) - Number(a[1] === text) || Number(b[1].startsWith(text)) - Number(a[1].startsWith(text)) || a[1].length - b[1].length);
  return found.length ? found[0][0] : null;
}
// A unit's name in the Explorer. Two units of a set can share a name, so such a unit's name carries
// a trait that only it has, as in "Lux (Fae)", or its id when no trait tells them apart.
export function explorerName(id) {
  const { name, traits } = unitOf(id);
  const others = Object.keys(snap().units).filter((other) => other !== id && unitOf(other).name === name);
  if (!others.length) return name;
  const own = traits.filter((trait) => !others.some((other) => unitOf(other).traits.includes(trait)));
  const told = own.find((trait) => (snap().traits[trait] || {}).origin) || own[0];
  return `${name} (${told ? traitName(told) : id})`;
}
// A unit as a filter names it: its name, with a star level before or after it or none.
const STARRED = /^(?:(\d)\s*(?:\*|★|-?\s*stars?)\s+(.+)|(.+?)\s+(\d)\s*(?:\*|★|-?\s*stars?))$/;
function namedUnit(text) {
  const starred = text.match(STARRED);
  const unit = named(explorableUnits(), (starred ? starred[2] || starred[3] : text).trim(), explorerName);
  return unit ? { unit, stars: starred ? Number(starred[1] || starred[4]) : null } : null;
}
const explorableUnits = () => Object.fromEntries(Object.entries(snap().units).filter(([, unit]) => unit.playable));
// A filter, or null when it names nothing. A filter is one of:
//   a unit's name          boards that field the unit
//   an item's name         boards where a unit holds the item
//   a trait's name         boards where the trait reaches a breakpoint; "4 elderwood" asks for 4
//   "level 8"              boards at that level
//   "unit: item"           boards where that unit holds that item
//   "3 star unit"          boards that field the unit at that star level; "unit 3*" too, and
//                          "3 star unit: item" for the unit at that level holding the item
// A text that is the whole name of a unit, an item or a trait names that one. Any other text names
// the first of the three, in that order, whose name holds it.
export function exploreCondition(phrase) {
  const s = snap();
  const text = phrase.toLowerCase().trim();
  if (!text) return null;
  const level = text.match(/^(?:level|lvl)\s*(\d+)$/);
  if (level) return { kind: "level", level: Number(level[1]) };
  const counted = text.match(/^(\d+)\s+(.+)$/);
  // A trait's name can start with "Star", which would read as a unit's star level.
  const asked = counted && Object.keys(s.traits).find((id) => traitName(id).toLowerCase() === counted[2]);
  if (asked) return { kind: "trait", trait: asked, at: Number(counted[1]) };
  if (text.includes(":")) {
    const [unitText, itemText] = text.split(":").map((part) => part.trim());
    const unit = namedUnit(unitText);
    const item = itemText && named(s.items, itemText, itemName);
    return unit && item ? { kind: "holds", ...unit, item } : null;
  }
  if (STARRED.test(text)) {
    const unit = namedUnit(text);
    return unit ? { kind: "unit", ...unit } : null;
  }
  if (counted) {
    const trait = named(s.traits, counted[2], traitName);
    return trait ? { kind: "trait", trait, at: Number(counted[1]) } : null;
  }
  const unit = namedUnit(text);
  const item = named(s.items, text, itemName);
  const trait = named(s.traits, text, traitName);
  const found = [
    unit && [explorerName(unit.unit), { kind: "unit", ...unit }],
    item && [itemName(item), { kind: "item", item }],
    trait && [traitName(trait), { kind: "trait", trait, at: 1 }],
  ].filter(Boolean);
  const [, condition] = found.find(([name]) => name.toLowerCase() === text) || found[0] || [];
  return condition || null;
}
// What tells whether a board, by its place in the columns of `boards`, passes a condition.
export function boardTest(boards, condition) {
  const { units, items, traits, level, unitsAt, unit, stars, itemsAt, item, traitsAt, trait } = boards;
  if (condition.kind === "level") return (board) => level[board] === condition.level;
  if (condition.kind === "trait") {
    const reaches = traits.map(([name, at]) => name === condition.trait && at >= condition.at);
    return (board) => {
      for (let at = traitsAt[board]; at < traitsAt[board + 1]; at += 1) if (reaches[trait[at]]) return true;
      return false;
    };
  }
  const askedUnit = condition.unit ? units.indexOf(condition.unit) : null;
  const askedItem = condition.item ? items.indexOf(condition.item) : null;
  const unitPasses = (at) => askedUnit === null || (unit[at] === askedUnit && (!condition.stars || stars[at] === condition.stars));
  if (askedItem === null) {
    return (board) => {
      for (let at = unitsAt[board]; at < unitsAt[board + 1]; at += 1) if (unitPasses(at)) return true;
      return false;
    };
  }
  return (board) => {
    for (let at = unitsAt[board]; at < unitsAt[board + 1]; at += 1) {
      if (!unitPasses(at)) continue;
      for (let held = itemsAt[at]; held < itemsAt[at + 1]; held += 1) if (item[held] === askedItem) return true;
    }
    return false;
  };
}
