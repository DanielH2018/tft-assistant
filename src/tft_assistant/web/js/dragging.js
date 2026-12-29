// Dragging a unit to another hex, on a comp's page and in the planner, and an item onto a unit of the planner.

import { showTip } from "js/hover.js";
import { el } from "js/html.js";
import { openedComp } from "js/lookups.js";
import { giveItem, movePlanned } from "js/planner-board.js";
import { moveUnit } from "js/positions.js";
import { state } from "js/state.js";

// A unit is dragged from its hex to another hex of the same board.
let heldHex = null;
// An item is dragged from the planner's rows of items and emblems onto a unit.
let heldItem = null;
// Whether the reader has pressed a unit or an item and not let go of it, and what to draw once they have.
let pressed = false;
let waiting = null;
// Draws now, or once what the reader holds is down: a board drawn again under it loses the drag.
export function drawAfterDrag(draw) {
  if (pressed) waiting = draw;
  else draw();
}
function letGo() {
  heldHex = null;
  heldItem = null;
  pressed = false;
  const draw = waiting;
  waiting = null;
  if (draw) draw();
}
export function startDragging() {
  el("detail").addEventListener("pointerdown", (event) => (pressed = Boolean(event.target.closest('[draggable="true"]'))));
  document.addEventListener("pointerup", letGo);
  el("detail").addEventListener("dragstart", (event) => {
    const hex = event.target.closest(".hex[draggable]");
    const item = event.target.closest("[data-drag-item]");
    if (!hex && !item) return;
    heldHex = hex && hex.dataset.hex;
    heldItem = item && item.dataset.dragItem;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", heldHex || heldItem);
    showTip(null);
  });
  el("detail").addEventListener("dragover", (event) => {
    if (event.target.closest(heldItem ? ".planner-board .hex[data-unit]" : ".board .hex") && (heldHex || heldItem)) event.preventDefault();
  });
  el("detail").addEventListener("drop", (event) => {
    const hex = event.target.closest(".board .hex");
    if (!hex || !(heldHex || heldItem)) return;
    event.preventDefault();
    if (heldItem) giveItem(hex.dataset.unit, heldItem);
    else if (state.view === "planner") movePlanned(heldHex, hex.dataset.hex);
    else moveUnit(openedComp(), heldHex, hex.dataset.hex);
    letGo();
  });
  el("detail").addEventListener("dragend", letGo);
}
