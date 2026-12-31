// The filter box: the filters each tab keeps, and the names the box suggests.

import { keepAddress } from "js/address.js";
import { augmentsOf } from "js/augments.js";
import { visibleComps } from "js/comp-list.js";
import { chipOf } from "js/explorer-chips.js";
import { explorableUnits } from "js/explorer-filters.js";
import { filterPicked, settleHolders } from "js/explorer-holders.js";
import { el, esc } from "js/html.js";
import { unitName, unitOf } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// The filter box belongs to the view: the comps view filters its comps, the items view
// filters the units of the item groups, and the Tables view filters the augments. Each keeps its own filters and its own typed text.
export const filterKeys = () => ({ items: ["groupFilters", "groupFilter"], explorer: ["exploreFilters", "exploreFilter"], tables: ["augmentFilters", "augmentFilter"] })[state.view] || ["filters", "filter"];

// `undoable` is whether the back button takes back a change of the Explorer's filters.
export function renderFilters({ undoable = true } = {}) {
  const [kept] = filterKeys();
  const drawn = (filter, index) => (state.view === "explorer" ? chipOf(filter, index) : esc(filter));
  el("chips").innerHTML = state[kept]
    .map((filter, index) => `<span class="filter-chip ${drawn(filter, index) === null ? "unmatched" : ""}">${drawn(filter, index) ?? esc(filter)}<button data-remove="${index}" data-tip="Remove this filter">×</button></span>`)
    .join("");
  const asks = { items: "unit, cost or trait", explorer: "unit, item, trait, level 8, 3 star unit, or unit: item", tables: "name, text, trait or tier" }[state.view] || "unit, trait, item, augment or level";
  el("filter").placeholder = state[kept].length ? "add a filter" : asks;
  keepAddress(undoable);
  render();
}
// Adds a filter the reader picked to the open view's.
export function keepFilter(filter) {
  state[filterKeys()[0]].push(filter);
  if (state.view === "explorer") filterPicked(filter);
  renderFilters();
}
function dropFilter(at) {
  state[filterKeys()[0]].splice(at, 1);
  if (state.view === "explorer") settleHolders();
  renderFilters();
}

// The names the filter box can complete in the open view, each as { kind, name, icon }: a name
// is offered only where the view's filter can match it.
const COMPLETIONS = 8;
const SUGGEST_KINDS = ["unit", "trait", "item", "augment"];
function completable() {
  const s = snap();
  const of = {
    unit: (id) => s.units[id] && { kind: "unit", name: state.view === "explorer" ? unitName(id) : s.units[id].name, icon: s.units[id].icon, cost: s.units[id].cost },
    trait: (id) => s.traits[id] && { kind: "trait", name: s.traits[id].name, icon: s.traits[id].icon },
    item: (id) => s.items[id] && { kind: "item", name: s.items[id].name, icon: s.items[id].icon },
    augment: (id) => s.augments[id] && { kind: "augment", name: s.augments[id].name, icon: s.augments[id].icon, tier: s.augments[id].tier },
  };
  const grouped = s.item_groups.flatMap((group) => group.units);
  // The comps the kept filters leave, so a name taken from the list never empties it.
  const left = () => {
    const typed = state.filter;
    state.filter = "";
    const comps = visibleComps();
    state.filter = typed;
    return comps;
  };
  const ids = {
    comps: (comps = left()) => ({
      unit: comps.flatMap((comp) => [...comp.core, ...comp.flex.flat().flatMap((p) => p.units)]),
      trait: comps.flatMap((comp) => comp.traits.map((trait) => trait.trait)),
      item: comps.flatMap((comp) => [...comp.items.map((pick) => pick.item), ...comp.key_units.flatMap((key) => key.build.map((note) => note.item)), ...comp.specials.map((special) => special.item)]),
      augment: comps.flatMap(augmentsOf),
    }),
    items: () => ({ unit: grouped, trait: grouped.flatMap((id) => unitOf(id).traits) }),
    tables: () => ({ augment: Object.keys(s.augments), trait: Object.values(s.augments).flatMap((augment) => augment.traits) }),
    explorer: () => ({ unit: Object.keys(explorableUnits()), trait: Object.keys(s.traits), item: (s.item_stats || []).map((stat) => stat.item) }),
  }[state.view];
  if (!ids) return [];
  const found = new Map();
  for (const [kind, list] of Object.entries(ids())) {
    for (const id of new Set(list)) {
      const entry = of[kind](id);
      if (entry && !found.has(`${kind} ${entry.name}`)) found.set(`${kind} ${entry.name}`, entry);
    }
  }
  return [...found.values()];
}
// The names that complete what is typed: the ones that start with it, then the ones with a word
// that starts with it, then the ones that hold it.
function completions(typed) {
  const text = typed.trim().toLowerCase();
  // An empty box the reader opened offers everything, units first and by cost.
  if (!text) return state.browsing ? completable().sort((a, b) => SUGGEST_KINDS.indexOf(a.kind) - SUGGEST_KINDS.indexOf(b.kind) || (a.cost || 0) - (b.cost || 0) || a.name.localeCompare(b.name)) : [];
  const rank = (name) => (name.startsWith(text) ? 0 : name.split(/\s+/).some((word) => word.startsWith(text)) ? 1 : name.includes(text) ? 2 : 3);
  return completable()
    .map((entry) => [rank(entry.name.toLowerCase()), entry])
    .filter(([ranked]) => ranked < 3)
    .sort((a, b) => a[0] - b[0] || SUGGEST_KINDS.indexOf(a[1].kind) - SUGGEST_KINDS.indexOf(b[1].kind) || a[1].name.localeCompare(b[1].name))
    .slice(0, COMPLETIONS)
    .map(([, entry]) => entry);
}
// `browsing` is whether the reader opened the Explorer's empty box, which then lists every name.
Object.assign(state, { suggested: [], suggestAt: -1, browsing: false });
function drawSuggestions(open = document.activeElement === el("filter")) {
  state.suggested = open ? completions(el("filter").value) : [];
  state.suggestAt = Math.min(state.suggestAt, state.suggested.length - 1);
  const list = el("suggestions");
  list.hidden = !state.suggested.length;
  list.innerHTML = state.suggested
    .map((entry, at) => {
      const picture = entry.icon ? `<img src="${esc(entry.icon)}" alt="" loading="lazy">` : `<span class="blank">${esc(entry.name.slice(0, 1))}</span>`;
      return `<li data-suggest="${at}" class="${at === state.suggestAt ? "on" : ""}"><span class="suggest-icon suggest-${entry.kind}">${picture}</span><span class="suggest-name">${esc(entry.name)}</span><span class="note">${entry.kind}</span></li>`;
    })
    .join("");
  list.querySelector(".on")?.scrollIntoView({ block: "nearest" });
}
const browse = (open) => (state.browsing = open && state.view === "explorer" && !el("filter").value);
// Keeps a suggestion as a filter, in place of what is typed. A trait of the Explorer is kept with a
// count, as a click on its row keeps it, so it stays a trait where a unit or an item shares its name.
function takeSuggestion(at) {
  const { kind, name } = state.suggested[at];
  el("filter").value = state[filterKeys()[1]] = "";
  state.suggestAt = -1;
  browse(false);
  keepFilter(state.view === "explorer" && kind === "trait" ? `1 ${name}` : name);
  drawSuggestions();
}
export function startFilterBox() {
  el("suggestions").addEventListener("mousedown", (event) => {
    const picked = event.target.closest("[data-suggest]");
    // The box keeps its focus, so a second filter can follow.
    event.preventDefault();
    if (picked) takeSuggestion(Number(picked.dataset.suggest));
  });
  el("filter").addEventListener("focus", () => drawSuggestions(true));
  el("filter").addEventListener("blur", () => {
    browse(false);
    drawSuggestions(false);
  });
  el("filter").addEventListener("click", () => {
    browse(true);
    drawSuggestions(true);
  });
  el("filter").addEventListener("input", (event) => {
    state[filterKeys()[1]] = event.target.value;
    state.suggestAt = -1;
    browse(false);
    render();
    drawSuggestions();
  });
  // Enter keeps the typed filter and starts another. Backspace in an empty box removes the last kept one.
  // The arrow keys move through the suggestions, Enter or Tab takes the marked one, and Escape closes them.
  el("filter").addEventListener("keydown", (event) => {
    const box = event.target;
    const [kept, typed] = filterKeys();
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step && !state.suggested.length && browse(true)) {
      event.preventDefault();
      drawSuggestions();
    } else if (step && state.suggested.length) {
      event.preventDefault();
      state.suggestAt = (state.suggestAt + step + state.suggested.length + (state.suggestAt < 0 && step < 0 ? 1 : 0)) % state.suggested.length;
      drawSuggestions();
    } else if ((event.key === "Enter" || event.key === "Tab") && state.suggestAt >= 0) {
      event.preventDefault();
      takeSuggestion(state.suggestAt);
    } else if (event.key === "Escape" && state.suggested.length) {
      browse(false);
      drawSuggestions(false);
    } else if (event.key === "Enter" && box.value.trim()) {
      const filter = box.value.trim();
      box.value = state[typed] = "";
      keepFilter(filter);
      drawSuggestions();
    } else if (event.key === "Backspace" && !box.value && state[kept].length) {
      dropFilter(state[kept].length - 1);
    }
  });
  el("filters").addEventListener("click", (event) => {
    const remove = event.target.closest("[data-remove]");
    if (remove) dropFilter(Number(remove.dataset.remove));
    // A chip's menu keeps the focus it was given.
    if (event.target.closest("select")) return;
    el("filter").focus();
  });
}
