// Dragging a unit to another hex, on a comp's page and in the planner.

import { showTip } from "js/hover.js";
import { el } from "js/html.js";
import { openedComp } from "js/lookups.js";
import { movePlanned } from "js/planner-board.js";
import { moveUnit } from "js/positions.js";
import { state } from "js/state.js";

// A unit is dragged from its hex to another hex of the same board.
let heldHex = null;
export function startDragging() {
  el("detail").addEventListener("dragstart", (event) => {
    const hex = event.target.closest(".hex[draggable]");
    if (!hex) return;
    heldHex = hex.dataset.hex;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", heldHex);
    showTip(null);
  });
  el("detail").addEventListener("dragover", (event) => {
    if (heldHex && event.target.closest(".board .hex")) event.preventDefault();
  });
  el("detail").addEventListener("drop", (event) => {
    const hex = event.target.closest(".board .hex");
    const comp = openedComp();
    if (!hex || !heldHex || !comp) return;
    event.preventDefault();
    if (state.view === "planner") movePlanned(heldHex, hex.dataset.hex);
    else moveUnit(comp, heldHex, hex.dataset.hex);
    heldHex = null;
  });
  el("detail").addEventListener("dragend", () => (heldHex = null));
}
