// Which unit an item of the Explorer's filters is on, where the reader picked the item and no unit for it.
// The page moves only the holders it set: a filter from the address, a holder taken from the menu and a
// typed "unit: item" stay as they are.

import { loadedBoards } from "js/explorer-boards.js";
import { exploreCondition, phraseOf } from "js/explorer-filters.js";
import { mostHelped } from "js/explorer.js";
import { state } from "js/state.js";

// The texts of the filters whose holder is the page's to set. A text stays after its filter changes, so
// one that the back button brings back is still the page's to set.
const unset = new Set();

// The units that are filters of their own, each once.
export const pickedUnits = () => [...new Set(state.exploreFilters.map(exploreCondition).filter((asked) => asked?.kind === "unit").map((asked) => asked.unit))];

// Puts each item without a holder on the picked unit it helps most, and takes one off a unit that is no
// longer picked. Returns whether a filter changed.
export function settleHolders() {
  if (!loadedBoards()) return false;
  const units = pickedUnits();
  let changed = false;
  state.exploreFilters.forEach((filter, at) => {
    const asked = exploreCondition(filter);
    if (!unset.has(filter) || !asked?.item || units.includes(asked.unit)) return;
    const others = state.exploreFilters.filter((_, other) => other !== at).map(exploreCondition).filter(Boolean);
    const free = units.filter((unit) => !others.some((other) => other.item === asked.item && other.unit === unit));
    const unit = free.length ? mostHelped(asked.item, free, others) : null;
    if (!unit && !asked.unit) return;
    const settled = phraseOf({ kind: unit ? "holds" : "item", unit, item: asked.item });
    unset.add(settled);
    state.exploreFilters[at] = settled;
    changed = true;
  });
  return changed;
}
// Tells the page that the reader picked a filter, which is already among the filters.
export function filterPicked(filter) {
  if (exploreCondition(filter)?.kind === "item") unset.add(filter);
  else unset.delete(filter);
  settleHolders();
}
// Tells the page that the reader set a filter's holder.
export const holderChosen = (filter) => unset.delete(filter);
