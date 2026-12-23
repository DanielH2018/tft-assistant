// The picker that puts augments on a comp, over the page.

import { askedOf, augmentButtons, augmentIcon, augmentMatches, augmentsOf, augmentsProblemHtml, setAugment } from "js/augments.js";
import { nameOf } from "js/edits.js";
import { showTip } from "js/hover.js";
import { esc } from "js/html.js";
import { augmentOf, compOf } from "js/lookups.js";
import { snap, state } from "js/state.js";

state.picker = null;
// The picker: every augment as a picture with its name, over the page. A click puts an augment on
// the comp or takes it off, and the comp's page behind follows. The search box, the tier buttons
// and the pick buttons narrow the pictures.
function openPicker(compId) {
  state.picker = { comp: compId, search: "", tier: null, stage: null };
  const box = document.body.appendChild(Object.assign(document.createElement("div"), { id: "picker" }));
  box.innerHTML = `<div class="picker-box"><div class="picker-top"><input id="picker-search" type="search" placeholder="Search for an augment…" autocomplete="off"><button id="picker-close">Close</button></div>
    <div id="picker-buttons"></div><div id="picker-chosen"></div><div id="picker-grid"></div></div>`;
  drawPicker();
  box.querySelector("#picker-search").focus();
}
function closePicker() {
  state.picker = null;
  document.getElementById("picker")?.remove();
  showTip(null);
}
export function drawPicker() {
  const { comp: compId, search, tier, stage } = state.picker;
  const comp = compOf(compId);
  if (!comp) return closePicker();
  const mine = augmentsOf(comp);
  const phrases = search.toLowerCase().split(/\s+/).filter(Boolean);
  const tile = (id) => `<button class="picker-tile ${mine.includes(id) ? "on" : ""}" data-picker-toggle="${esc(id)}">${augmentIcon(id)}<span>${esc(augmentOf(id).name)}</span></button>`;
  const shown = Object.keys(snap().augments || {}).filter((id) => augmentMatches(id, { tier, stage, phrases }));
  document.getElementById("picker-buttons").innerHTML = augmentButtons(tier, stage);
  document.getElementById("picker-chosen").innerHTML = `<p class="note">${esc(nameOf(comp))}: ${mine.length} augment${mine.length === 1 ? "" : "s"} ${augmentsProblemHtml(comp)}</p><div class="picker-tiles">${mine.map(tile).join("") || `<span class="note">Click an augment below to put it on this comp.</span>`}</div>`;
  document.getElementById("picker-grid").innerHTML = `<div class="picker-tiles">${shown.map(tile).join("") || `<span class="note">No augment passes the search and the buttons.</span>`}</div>`;
}

export function startAugmentPicker() {
  document.addEventListener("click", (event) => {
    const picking = event.target.closest("[data-pick-augments]");
    const toggle = event.target.closest("[data-picker-toggle]");
    const asked = event.target.closest("#picker") && askedOf(event.target);
    if (event.target.id === "picker" || event.target.id === "picker-close") closePicker();
    else if (toggle) {
      const comp = compOf(state.picker.comp);
      setAugment(comp, toggle.dataset.pickerToggle, !augmentsOf(comp).includes(toggle.dataset.pickerToggle));
    } else if (picking) openPicker(picking.dataset.pickAugments);
    else if (asked) {
      Object.assign(state.picker, asked);
      drawPicker();
    }
  });
  document.addEventListener("input", (event) => {
    if (event.target.id !== "picker-search") return;
    state.picker.search = event.target.value;
    drawPicker();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.picker) closePicker();
  });
}
