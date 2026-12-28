// Starts the page: each part of it first, then the open tab.

import { startAugmentPicker } from "js/augment-picker.js";
import { startAugments } from "js/augments.js";
import { startAugmentsTab } from "js/augments-tab.js";
import { startCategories } from "js/categories.js";
import { startCompList } from "js/comp-list.js";
import { startCompName } from "js/comp-name.js";
import { startCompPage } from "js/comp-page.js";
import { startDragging } from "js/dragging.js";
import { startEarlyBoards } from "js/early-boards.js";
import { loadEdits } from "js/edits.js";
import { startExplorer } from "js/explorer.js";
import { startExplorerChips } from "js/explorer-chips.js";
import { renderFilters, startFilterBox } from "js/filter-box.js";
import { startHover } from "js/hover.js";
import { el } from "js/html.js";
import { startItemGroups } from "js/item-groups.js";
import { startItems } from "js/items.js";
import { startLayout } from "js/layout.js";
import { startNotes } from "js/notes.js";
import { startPhone } from "js/phone.js";
import { startPlanner } from "js/planner.js";
import { startPositions } from "js/positions.js";
import { startRoster } from "js/roster.js";
import { startSavedBoards } from "js/saved-boards.js";
import { startSections } from "js/sections.js";
import { SNAPSHOTS } from "js/state.js";
import { startViews } from "js/views.js";

startLayout();
startPhone();
startHover();
startViews();
startSections();
startCompName();
startNotes();
startPositions();
startCategories();
startCompPage();
startRoster();
startPlanner();
startSavedBoards();
startEarlyBoards();
startExplorer();
startExplorerChips();
startDragging();
startFilterBox();
startCompList();
startItems();
startItemGroups();
startAugments();
startAugmentPicker();
startAugmentsTab();
if (SNAPSHOTS.length) {
  renderFilters();
  loadEdits();
}
else el("detail").innerHTML = `<p class="empty">No snapshot yet. A snapshot needs 1,000 boards of the live patch, and a new store gets them within its first crawl.</p>`;
