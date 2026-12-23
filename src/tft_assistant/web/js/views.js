// The tabs, and what drawing the open one takes.

import { renderAugments } from "js/augments-tab.js";
import { isListed, renderComps, visibleComps } from "js/comp-list.js";
import { renderExplorer } from "js/explorer.js";
import { hoursAgo } from "js/figures.js";
import { filterKeys, renderFilters } from "js/filter-box.js";
import { capitalised, el, esc, pct } from "js/html.js";
import { renderItems } from "js/items.js";
import { renderMeta } from "js/meta.js";
import { openPage, showList } from "js/phone.js";
import { renderPlanner } from "js/planner.js";
import { snap, SNAPSHOTS, state } from "js/state.js";

// The browser keeps the open view across a reload.
const VIEW = "tft-assistant.view";
state.view = ["items", "planner", "explorer", "augments", "meta"].includes(localStorage.getItem(VIEW)) ? localStorage.getItem(VIEW) : "comps";
// Shows one comp on the comps view. The list's filters go when they would leave the comp out,
// because the list opens its first comp in place of one it does not hold.
function openComp(id) {
  state.comp = id;
  if (!visibleComps().some((comp) => comp.id === id)) {
    state.filters = [];
    state.filter = "";
  }
  setView("comps");
}
export function setView(view) {
  state.view = view;
  localStorage.setItem(VIEW, view);
  showList();
  el("filter").value = state[filterKeys()[1]];
  renderFilters();
}

export function startViews() {
  el("selection").innerHTML = SNAPSHOTS.map((s, index) => `<option value="${index}">${esc(s.label)}</option>`).join("");
  el("selection").addEventListener("change", (event) => {
    state.snapshot = Number(event.target.value);
    render();
  });
  el("tabs").addEventListener("click", (event) => {
    const tab = event.target.closest("[data-view]");
    if (tab) setView(tab.dataset.view);
  });
  // The Meta tab names comps in the list pane too.
  for (const pane of ["detail", "meta"]) {
    el(pane).addEventListener("click", (event) => {
      const opened = event.target.closest("[data-open]");
      if (!opened) return;
      openPage(() => {
        // A comp on the meta read belongs to the live patch's snapshot, whatever the list shows.
        if (opened.dataset.snapshot) state.snapshot = Number(el("selection").value = opened.dataset.snapshot);
        openComp(opened.dataset.open);
      });
      document.querySelector("#comps li.selected")?.scrollIntoView({ block: "nearest" });
    });
  }
}

export function render() {
  document.body.dataset.view = state.view;
  for (const tab of el("tabs").children) tab.classList.toggle("on", tab.dataset.view === state.view);
  const s = snap();
  const age = s.newest_match ? `newest match ${hoursAgo(s.newest_match)}` : "no matches";
  // A crawl goes below Master when the top of the ladder is thin, as it is when a set starts.
  const ranks = (s.below_master || []).map(([platform, tier]) => `${capitalised(tier.split(" ")[0])} ${tier.split(" ")[1] || ""} on ${platform.toUpperCase()}`.replace("  ", " "));
  const floor = ranks.length ? ` · ranks down to ${ranks.join(", ")}` : "";
  el("version").textContent = s.version ? `v${s.version}` : "";
  el("health").textContent = `${s.boards.toLocaleString()} boards · ${pct(s.unclassified)} unclassified · ${age}${floor}`;
  el("health").title = ranks.length ? "The latest crawl found too few players in Master and above, so it read lower ranks too." : "";
  // Every view has an open comp, the one the comps tab shows: a click that opens a comp from
  // another tab changes it and goes there. A comp the list leaves out opens by itself only when a
  // filter finds no other.
  const comps = visibleComps();
  if (!comps.some((comp) => comp.id === state.comp)) state.comp = (comps.find(isListed) || comps[0])?.id ?? null;
  const views = { items: renderItems, planner: renderPlanner, explorer: renderExplorer, augments: renderAugments, meta: renderMeta };
  (views[state.view] || renderComps)();
}
