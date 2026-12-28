// The pictures of units, items and traits, each with what its hover card reads.

import { esc, tipOf } from "js/html.js";
import { traitName, unitName, unitOf } from "js/lookups.js";
import { snap } from "js/state.js";

// What a trait does, from the game's own text: its opening, then a line for each breakpoint.
function traitText(trait) {
  const found = snap().traits[trait] || {};
  return [found.desc, ...(found.rows || [])].filter(Boolean).join("\n");
}

// What a trait's picture or chip hands its hover card: the trait, how many units field it here,
// the units of it to light, and a line about this place on the page.
export const traitCard = (trait, { count = 0, units = [], note = "" } = {}) =>
  `${tipOf(traitName(trait), note, traitText(trait))} data-trait="${esc(trait)}" data-trait-count="${count}" data-tip-units="${esc(units.join(" "))}" data-tip-note="${esc(note)}"`;

// A unit's hover card names the unit, its cost and its traits. `note` adds what this place on the
// page says about the unit.
export function unitTip(id, note = "") {
  const unit = unitOf(id);
  return tipOf(unitName(id), [unit.cost && `${unit.cost} cost`, ...unit.traits.map(traitName)].filter(Boolean).join(" · "), note);
}

export function unitTile(id, size = "l", options = {}) {
  const unit = unitOf(id);
  const image = unit.icon ? `<img src="${esc(unit.icon)}" alt="" loading="lazy">` : `<span class="blank"></span>`;
  const stars = options.threeStar ? `<b class="stars">★★★</b>` : "";
  return `<span class="unit ${size} cost${unit.cost}" data-unit="${esc(id)}" ${unitTip(id, options.note)}>${image}${stars}<span class="unit-name">${esc(options.label || unitName(id))}</span></span>`;
}

// An item's hover card names the item and the components it is built from, says what it gives,
// then `note`. The card draws the units that hold the item most.
export function itemIcon(id, { note = "" } = {}) {
  const item = snap().items[id] || { name: id };
  const tip = tipOf(item.name, (item.recipe || []).join(" + "), item.desc, note);
  const drawn = `data-item="${esc(id)}" data-tip-note="${esc(note)}"`;
  return item.icon ? `<img class="item-icon" src="${esc(item.icon)}" alt="" ${tip} ${drawn} loading="lazy">` : "";
}
