// The page by keyboard: what a click works on can be reached with Tab and pressed with Enter or Space,
// "/" goes to the open tab's search box, and 1 to 5 open the tabs, or the pinned comps in the game view.

import { el, redraw } from "js/html.js";
import { state } from "js/state.js";

// What a click works on that is no button. A thing drawn later is marked as it appears.
const PRESSED = `#comps li[data-id], #augments li, #slams :is([data-component], .slam, tbody tr), .explore-table tbody tr:not(.none), .to-filter,
  .pick, .package, .emblem, [data-give], .planner-board .hex[data-unit], .group-tiles[data-picks], .plays, .saved-row, .saved-card, .early-cell,
  .augment-chip .augment-name, .item-icon.plans, .pivot, section > h2`;
const typing = (at) => at.matches("input:not([type=checkbox]), select, textarea, [contenteditable]");

function mark() {
  for (const thing of document.querySelectorAll(`:is(${PRESSED}):not([tabindex])`)) thing.tabIndex = 0;
}
// The boxes a tab may have, the one that filters its list first.
const SEARCHES = ["filter", "game-find", "roster-find", "explore-find", "item-search"];

export function startKeys() {
  let due = 0;
  new MutationObserver(() => {
    if (!due) due = requestAnimationFrame(() => ((due = 0), mark()));
  }).observe(document.body, { childList: true, subtree: true });
  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey || typing(event.target)) return;
    if ((event.key === "Enter" || event.key === " ") && event.target.matches(PRESSED)) {
      event.preventDefault();
      redraw(document.body, () => {
        event.target.click();
        mark();
      });
    } else if (event.key === "/") {
      const box = SEARCHES.map(el).find((found) => found?.checkVisibility());
      if (!box) return;
      event.preventDefault();
      box.focus();
    } else (state.view === "game" ? el("game-pins") : el("tabs"))?.children[Number(event.key) - 1]?.click();
  });
}
