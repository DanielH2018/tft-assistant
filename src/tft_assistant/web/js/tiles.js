// The pictures of units, items and traits, each with what its hover card reads.

import { nameOf } from "js/edits.js";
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

// A unit's star level, drawn instead of typed: a browser's minimum font size makes a small typed star wider
// than its picture. `className` places the mark and gives its height, and its width follows.
export function starMark(count, className) {
  const stars = Array.from({ length: count }, (_, at) => `M${at * 10 + 5} 0.5l1.2 3.1 3.3 0.2 -2.6 2.1 0.8 3.2 -2.8 -1.8 -2.8 1.8 0.8 -3.2 -2.6 -2.1 3.3 -0.2z`).join("");
  return `<svg class="star-mark ${className}" viewBox="0 0 ${count * 10} 10" role="img" aria-label="${count} star${count === 1 ? "" : "s"}"><path d="${stars}"/></svg>`;
}

export function unitTile(id, size = "l", options = {}) {
  const unit = unitOf(id);
  const image = unit.icon ? `<img src="${esc(unit.icon)}" alt="" loading="lazy">` : `<span class="blank"></span>`;
  const stars = options.threeStar ? starMark(3, "stars") : "";
  const note = [options.threeStar && "The comp takes it to three stars.", options.note].filter(Boolean).join("\n");
  return `<span class="unit ${size} cost${unit.cost}" data-unit="${esc(id)}" ${unitTip(id, note)}>${image}${stars}<span class="unit-name">${esc(options.label || unitName(id))}</span></span>`;
}

// A comp's tier, and its tier and name as a chip. `data` is the attribute that says what a click on the chip does
// with the comp, and the texts after it are the lines of its hover card.
export const tierMark = (comp) => `<span class="tier t${comp.tier}">${comp.tier}</span>`;
export const compChip = (comp, data, ...tip) => `<span class="plays" ${data}="${comp.id}" ${tipOf(...tip)}>${tierMark(comp)}${esc(nameOf(comp))}</span>`;

// An item's hover card names the item and the components it is built from, says what it gives,
// then `note`. The card draws the units that hold the item most.
export function itemIcon(id, { note = "" } = {}) {
  const item = snap().items[id] || { name: id };
  const tip = tipOf(item.name, (item.recipe || []).join(" + "), item.desc, note);
  const drawn = `data-item="${esc(id)}" data-tip-note="${esc(note)}"`;
  return item.icon ? `<img class="item-icon" src="${esc(item.icon)}" alt="" ${tip} ${drawn} loading="lazy">` : "";
}
