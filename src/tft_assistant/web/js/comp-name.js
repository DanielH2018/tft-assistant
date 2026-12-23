// A comp's name in its heading, which a click turns into a box.

import { renderDetail } from "js/comp-page.js";
import { edits, nameOf, problemOf, putEdit } from "js/edits.js";
import { el, esc, tipOf } from "js/html.js";
import { openedComp } from "js/lookups.js";
import { state } from "js/state.js";
import { render } from "js/views.js";

// On a page a server keeps edits for, a click on the name in the comp's heading turns it into a
// box. Enter or leaving the box keeps the name, Escape drops the change, and an empty box goes
// back to the derived name.
let naming = null;
// The names that were not saved, by comp id. The box opens again with the one typed.
const unsaved = new Map();
export function nameHtml(comp) {
  if (!edits) return esc(nameOf(comp));
  if (naming !== comp.id) {
    return `<span id="comp-name" tabindex="0" ${tipOf("Click to rename this comp.")}>${esc(nameOf(comp))}</span>`;
  }
  const own = unsaved.get(comp.id) || (edits[comp.id] || {}).name || "";
  return `<input id="name-edit" maxlength="60" value="${esc(own || comp.name)}" placeholder="${esc(comp.name)}" ${tipOf("Enter keeps the name. Escape leaves it as it was. Empty goes back to the derived name.")}>`;
}
// The line beside the name that says a name was not saved, and which.
export const nameStateHtml = (comp) =>
  unsaved.has(comp.id) ? `<span class="note edit-state">${esc(`${unsaved.get(comp.id)} ${problemOf(comp.id, "name")}`)}</span>` : "";

function keepName(comp, box) {
  if (naming !== comp.id) return;
  naming = null;
  const typed = box.value.trim();
  const name = typed === comp.name ? "" : typed;
  unsaved.delete(comp.id);
  if (name === ((edits[comp.id] || {}).name || "")) return render();
  putEdit(comp.id, "name", name, render, () => unsaved.set(comp.id, name));
}

export function startCompName() {
  el("detail").addEventListener("click", (event) => {
    if (!openedComp() || !event.target.closest("#comp-name")) return;
    naming = state.comp;
    renderDetail();
    const box = el("name-edit");
    box.focus();
    box.select();
  });
  // A press elsewhere takes the focus before it is over. The name is kept after it, because drawing
  // the page in between would replace what the reader is pressing.
  let pressing = false;
  let keepLater = null;
  document.addEventListener("pointerdown", () => (pressing = true), true);
  // A press that becomes a drag ends in "pointercancel".
  for (const over of ["pointerup", "pointercancel"]) {
    document.addEventListener(
      over,
      () => {
        pressing = false;
        if (keepLater) setTimeout(keepLater);
        keepLater = null;
      },
      true,
    );
  }
  el("detail").addEventListener("focusout", (event) => {
    const [comp, box] = [openedComp(), event.target];
    if (!comp || box.id !== "name-edit") return;
    if (pressing) keepLater = () => keepName(comp, box);
    else keepName(comp, box);
  });
  el("detail").addEventListener("keydown", (event) => {
    const box = event.target;
    if (!openedComp()) return;
    if (box.id === "name-edit" && event.key === "Enter") keepName(openedComp(), box);
    else if (box.id === "name-edit" && event.key === "Escape") {
      naming = null;
      unsaved.delete(state.comp);
      renderDetail();
    } else if (box.id === "comp-name" && event.key === "Enter") box.click();
  });
}
