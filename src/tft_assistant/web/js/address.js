// The page's address: it names the Explorer with its filters or the Planner with its board, so a reload, a
// bookmark or a link sent to someone keeps them. Every other tab has the bare address.

import { place } from "js/phone.js";
import { boardAsked, openAsked } from "js/planner-board.js";
import { state } from "js/state.js";

// Takes what the address names, and returns the tab it names, or null.
export function readAddress() {
  const asked = new URLSearchParams(location.search);
  const view = asked.get("view");
  if (view === "explorer") state.exploreFilters = asked.getAll("f");
  else if (view === "planner") openAsked(asked);
  else return null;
  return view;
}

// Writes what the page shows into the address. A changed filter is a step the back button undoes;
// a change of tab is not, and neither is a change to the board, which has its own Undo. `undoable` is
// false for a filter the page changed by itself.
export function keepAddress(undoable) {
  if (location.protocol === "file:") return;
  const names = { explorer: () => state.exploreFilters.map((filter) => ["f", filter]), planner: boardAsked }[state.view];
  const asks = names ? new URLSearchParams([["view", state.view], ...names()]).toString() : "";
  const shown = new URLSearchParams(location.search);
  if (asks === shown.toString()) return;
  const address = location.pathname + (asks && `?${asks}`);
  if (undoable && state.view === "explorer" && shown.get("view") === "explorer") history.pushState(place(), "", address);
  else history.replaceState(history.state, "", address);
}
