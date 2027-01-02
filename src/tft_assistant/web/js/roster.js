// The planner's roster of units, in the groups the reader chose.

import { el, esc, redraw, tipOf } from "js/html.js";
import { keep, keptText } from "js/kept.js";
import { rosterUnits, traitName, unitOf, unitPasses } from "js/lookups.js";
import { renderPlanner } from "js/planner.js";
import { plannerBoard, togglePlanned } from "js/planner-board.js";
import { snap, state } from "js/state.js";
import { unitTile } from "js/tiles.js";

// A unit with a variant for each origin is named "Lux (Fae)". In the roster the variants stand in
// a row after the unit, so each is labelled with its origin alone, which fits under a tile.
const variantOf = (id) => (unitOf(id).name.match(/^.+ \((.+)\)$/) || [])[1];

// The roster groups its units by cost, by origin or by trait, where a trait is a class and a unit
// stands under each of its origins or traits. A unit with none of the kind stands in a last
// group. A set whose file names no origins has no Origin grouping, and its traits are all classes.
const ROSTER_BY = "roster-by";
const ROSTER_GROUPINGS = [
  ["cost", "Cost"],
  ["origin", "Origin"],
  ["trait", "Trait"],
];
const isOrigin = (trait) => Boolean((snap().traits[trait] || {}).origin);
const rosterGroupings = () => ROSTER_GROUPINGS.filter(([key]) => key !== "origin" || Object.keys(snap().traits).some(isOrigin));
state.rosterBy = keptText(ROSTER_BY) || "cost";
function rosterGroups() {
  if (!rosterGroupings().some(([key]) => key === state.rosterBy)) state.rosterBy = "cost";
  const groups = new Map();
  const add = (key, label, id) => groups.set(key, { label, ids: [...((groups.get(key) || {}).ids || []), id] });
  const none = { origin: "No origin", trait: "No trait" }[state.rosterBy];
  for (const id of rosterUnits()) {
    if (state.rosterBy === "cost") {
      add(unitOf(id).cost, `${unitOf(id).cost} cost`, id);
      continue;
    }
    const held = unitOf(id).traits.filter((trait) => isOrigin(trait) === (state.rosterBy === "origin"));
    for (const trait of held) add(trait, traitName(trait), id);
    if (!held.length) add(null, none, id);
  }
  const ordered = [...groups.values()];
  return state.rosterBy === "cost" ? ordered : ordered.sort((a, b) => (a.label === none) - (b.label === none) || a.label.localeCompare(b.label));
}

// The units the search box leaves, in the groups' order, so Enter takes the first one drawn.
state.rosterFind = "";
const found = () =>
  rosterGroups()
    .map(({ label, ids }) => ({ label, ids: ids.filter((id) => unitPasses(id, state.rosterFind)) }))
    .filter(({ ids }) => ids.length);

export function rosterHtml(board) {
  const on = new Set(Object.values(board));
  const buttons = rosterGroupings().map(([key, label]) => `<button data-roster-by="${key}" class="${key === state.rosterBy ? "on" : ""}">${label}</button>`).join("");
  return `<div class="stat-kinds roster-by"><span class="note">Group by</span>${buttons}<input id="roster-find" type="search" placeholder="unit, trait or cost" autocomplete="off" value="${esc(state.rosterFind)}" ${tipOf("Enter puts the first unit on the board, or takes it off.")}></div>${found()
    .map(
      ({ label, ids }) => `<div class="roster-cost"><span class="note">${esc(label)}</span><div class="roster-units">${ids
        .map((id) => `<span class="pick ${on.has(id) ? "on" : ""}" data-pick="${id}">${unitTile(id, "m", { label: variantOf(id), note: on.has(id) ? "Click to take it off the board." : "Click to put it on the board." })}</span>`)
        .join("")}</div></div>`,
    )
    .join("") || `<p class="note">No unit has that name, trait or cost.</p>`}`;
}

export function startRoster() {
  const find = (typed) => {
    state.rosterFind = typed;
    redraw(el("roster"), () => (el("roster").innerHTML = rosterHtml(plannerBoard())));
  };
  el("roster").addEventListener("input", ({ target }) => target.id === "roster-find" && find(target.value));
  el("roster").addEventListener("keydown", ({ target, key }) => {
    if (target.id !== "roster-find" || key !== "Enter" || !state.rosterFind.trim() || !found().length) return;
    const [first] = found()[0].ids;
    state.rosterFind = "";
    togglePlanned(first);
  });
  el("roster").addEventListener("click", (event) => {
    const pick = event.target.closest("[data-pick]");
    const by = event.target.closest("[data-roster-by]");
    if (pick) togglePlanned(pick.dataset.pick);
    else if (by) {
      state.rosterBy = by.dataset.rosterBy;
      keep(ROSTER_BY, state.rosterBy);
      renderPlanner();
    }
  });
}
