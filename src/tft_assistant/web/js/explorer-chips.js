// A kept filter of the Explorer as the box draws it: its picture, its name, and a menu for each
// thing the filter can narrow.

import { exploreCondition, phraseOf } from "js/explorer-filters.js";
import { holderChosen, pickedUnits } from "js/explorer-holders.js";
import { el, esc } from "js/html.js";
import { renderFilters } from "js/filter-box.js";
import { itemName, traitName, unitName } from "js/lookups.js";
import { snap, state } from "js/state.js";

const STAR_LEVELS = [1, 2, 3];

const picture = (thing) => ((thing || {}).icon ? `<img src="${esc(thing.icon)}" alt="">` : "");
function menu(index, part, label, chosen, choices) {
  const options = choices.map(([value, text]) => `<option value="${esc(value)}" ${String(value) === String(chosen ?? "") ? "selected" : ""}>${esc(text)}</option>`);
  return `<select data-narrow="${part}" data-filter-at="${index}" aria-label="${esc(label)}">${options.join("")}</select>`;
}
function starMenu(index, { unit, stars }) {
  const levels = STAR_LEVELS.includes(stars) || !stars ? STAR_LEVELS : [...STAR_LEVELS, stars];
  return menu(index, "stars", `Star level of ${unitName(unit)}`, stars, [["", "any ★"], ...levels.map((level) => [level, "★".repeat(level)])]);
}
function holderMenu(index, { item, unit }) {
  const units = [...new Set([...pickedUnits(), ...(unit ? [unit] : [])])];
  if (!units.length) return `<span class="note">on any unit</span>`;
  return `<span class="note">on</span>${menu(index, "unit", `Unit that holds ${itemName(item)}`, unit, [["", "any unit"], ...units.map((id) => [id, unitName(id)])])}`;
}
function countMenu(index, { trait, at }) {
  const steps = snap().traits[trait].breakpoints;
  const reached = steps.find((step) => step >= at) ?? steps.at(-1);
  return menu(index, "at", `Units of ${traitName(trait)}`, reached, steps.map((step) => [step, `${step}+`]));
}

// The chip's inside, or null when the filter names nothing.
export function chipOf(filter, index) {
  const asked = exploreCondition(filter);
  if (!asked) return null;
  const s = snap();
  if (asked.kind === "level") return esc(`Level ${asked.level}`);
  if (asked.kind === "trait") return `${picture(s.traits[asked.trait])}${esc(traitName(asked.trait))}${countMenu(index, asked)}`;
  if (asked.kind === "unit") return `${picture(s.units[asked.unit])}${esc(unitName(asked.unit))}${starMenu(index, asked)}`;
  return `${picture(s.items[asked.item])}${esc(itemName(asked.item))}${holderMenu(index, asked)}${asked.unit ? starMenu(index, asked) : ""}`;
}

export function startExplorerChips() {
  el("chips").addEventListener("change", ({ target }) => {
    if (!target.dataset.narrow) return;
    const at = Number(target.dataset.filterAt);
    const asked = { ...exploreCondition(state.exploreFilters[at]) };
    if (target.dataset.narrow === "unit") Object.assign(asked, { kind: target.value ? "holds" : "item", unit: target.value });
    else asked[target.dataset.narrow] = Number(target.value) || null;
    state.exploreFilters[at] = phraseOf(asked);
    holderChosen(state.exploreFilters[at]);
    renderFilters();
  });
}
