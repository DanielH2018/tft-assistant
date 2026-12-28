// The page's address: it names the Explorer and its filters, so a reload, a bookmark and the
// browser's back button keep the question. Every other tab has the bare address.

import { place } from "js/phone.js";
import { state } from "js/state.js";

const named = () => {
  const asked = new URLSearchParams(location.search);
  return asked.get("view") === "explorer" ? asked : null;
};

// Takes the Explorer's filters from the address, and says whether it names the Explorer.
export function readAddress() {
  const asked = named();
  if (asked) state.exploreFilters = asked.getAll("f");
  return Boolean(asked);
}

// Writes what the page shows into the address. A changed filter is a step the back button undoes;
// a change of tab is not.
export function keepAddress() {
  if (location.protocol === "file:") return;
  const asks = state.view === "explorer" ? new URLSearchParams([["view", "explorer"], ...state.exploreFilters.map((filter) => ["f", filter])]).toString() : "";
  if (asks === new URLSearchParams(location.search).toString()) return;
  const address = location.pathname + (asks && `?${asks}`);
  if (asks && named()) history.pushState(place(), "", address);
  else history.replaceState(history.state, "", address);
}
