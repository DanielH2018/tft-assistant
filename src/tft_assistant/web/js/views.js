// The tabs, and what drawing the open one takes.

import { readAddress } from "js/address.js";
import { isListed, renderComps, visibleComps } from "js/comp-list.js";
import { loadProblem } from "js/edits.js";
import { renderExplorer } from "js/explorer.js";
import { retryBoards } from "js/explorer-boards.js";
import { settleHolders } from "js/explorer-holders.js";
import { hoursAgo } from "js/figures.js";
import { filterKeys, renderFilters } from "js/filter-box.js";
import { capitalised, el, esc, pct } from "js/html.js";
import { renderItems } from "js/items.js";
import { openPage, showList } from "js/phone.js";
import { renderPlanner } from "js/planner.js";
import { snap, SNAPSHOTS, state } from "js/state.js";
import { openTables, renderTables } from "js/tables-tab.js";

// The browser keeps the open view across a reload, and what the Tables tab shows. The augments had a
// tab of their own up to 0.2.64, so a browser may still hold its name.
const VIEW = "tft-assistant.view";
const TABLES = "tft-assistant.tables";
const lastView = localStorage.getItem(VIEW);
state.tables = lastView === "augments" ? "augments" : localStorage.getItem(TABLES);
state.view = lastView === "augments" ? "tables" : ["items", "planner", "explorer", "tables"].includes(lastView) ? lastView : "comps";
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
// How far down the right-hand pane was in each view, so a view opens where the reader left it and not
// where the last one was.
const tops = new Map();
const shownView = () => `${document.body.dataset.view} ${document.body.dataset.tables}`;
export function setView(view) {
  const left = shownView();
  tops.set(left, el("detail").scrollTop);
  state.view = view;
  localStorage.setItem(VIEW, view);
  if (state.tables) localStorage.setItem(TABLES, state.tables);
  showList();
  el("filter").value = state[filterKeys()[1]];
  retryBoards();
  renderFilters();
  if (shownView() !== left) el("detail").scrollTop = tops.get(shownView()) || 0;
}

export function startViews() {
  state.view = readAddress() || state.view;
  el("selection").innerHTML = SNAPSHOTS.map((s, index) => `<option value="${index}">${esc(s.label)}</option>`).join("");
  el("selection").addEventListener("change", (event) => {
    state.snapshot = Number(event.target.value);
    // The other patch can lack what a filter names, or give an item another holder.
    if (state.view === "explorer") settleHolders();
    renderFilters({ undoable: false });
  });
  el("tabs").addEventListener("click", (event) => {
    const tab = event.target.closest("[data-view]");
    if (tab) setView(tab.dataset.view);
  });
  el("detail").addEventListener("click", (event) => {
    const opened = event.target.closest("[data-open]");
    if (!opened) return;
    openPage(() => openComp(opened.dataset.open));
    document.querySelector("#comps li.selected")?.scrollIntoView({ block: "nearest" });
  });
}

export function render() {
  document.body.dataset.view = state.view;
  document.body.dataset.tables = state.view === "tables" ? openTables() : "";
  for (const tab of el("tabs").children) tab.classList.toggle("on", tab.dataset.view === state.view);
  const s = snap();
  const age = s.newest_match ? `newest match ${hoursAgo(s.newest_match)}` : "no matches";
  // A crawl goes below Master when the top of the ladder is thin, as it is when a set starts.
  const ranks = (s.below_master || []).map(([platform, tier]) => `${capitalised(tier.split(" ")[0])} ${tier.split(" ")[1] || ""} on ${platform.toUpperCase()}`.replace("  ", " "));
  const floor = ranks.length ? ` · ranks down to ${ranks.join(", ")}` : "";
  el("version").textContent = s.version ? `v${s.version}` : "";
  el("health").innerHTML = `${loadProblem && `<span class="edit-state">${esc(loadProblem)}</span> `}${s.boards.toLocaleString()} boards · ${pct(s.unclassified)} unclassified · ${age}${floor}`;
  el("health").title = ranks.length ? "The latest crawl found too few players in Master and above, so it read lower ranks too." : "";
  // Every view has an open comp, the one the comps tab shows: a click that opens a comp from
  // another tab changes it and goes there. A comp the list leaves out opens by itself only when a
  // filter finds no other.
  const comps = visibleComps();
  if (!comps.some((comp) => comp.id === state.comp)) state.comp = (comps.find(isListed) || comps[0])?.id ?? null;
  const views = { items: renderItems, planner: renderPlanner, explorer: renderExplorer, tables: renderTables };
  (views[state.view] || renderComps)();
}
