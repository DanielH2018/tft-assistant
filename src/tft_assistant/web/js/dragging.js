// Dragging a unit to another hex, on a comp's page and in the planner.

import { showTip } from "js/hover.js";
import { el } from "js/html.js";
import { openedComp } from "js/lookups.js";
import { movePlanned } from "js/planner-board.js";
import { moveUnit } from "js/positions.js";
import { state } from "js/state.js";

// A unit is dragged from its hex to another hex of the same board.
let heldHex = null;
// Whether the reader has pressed a unit and not let go of it, and what to draw once they have.
let pressed = false;
let waiting = null;
// Draws now, or once the unit the reader holds is down: a board drawn again under it loses the drag.
export function drawAfterDrag(draw) {
  if (pressed) waiting = draw;
  else draw();
}
function letGo() {
  heldHex = null;
  pressed = false;
  const draw = waiting;
  waiting = null;
  if (draw) draw();
}
export function startDragging() {
  el("detail").addEventListener("pointerdown", (event) => (pressed = Boolean(event.target.closest(".hex[draggable]"))));
  document.addEventListener("pointerup", letGo);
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
    if (!hex || !heldHex) return;
    event.preventDefault();
    if (state.view === "planner") movePlanned(heldHex, hex.dataset.hex);
    else moveUnit(openedComp(), heldHex, hex.dataset.hex);
    letGo();
  });
  el("detail").addEventListener("dragend", letGo);
}
