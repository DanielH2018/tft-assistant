// A comp's name in its heading, which a click turns into a box.

import { renderDetail } from "js/comp-page.js";
import { dropProblem, edits, nameOf, problemOf, putEdit } from "js/edits.js";
import { el, esc, redrawing, tipOf } from "js/html.js";
import { compOf, openedComp } from "js/lookups.js";
import { state } from "js/state.js";
import { render } from "js/views.js";

// On a page a server keeps edits for, a click on the name in the comp's heading turns it into a
// box. Enter or leaving the box keeps the name, Escape drops the change, and an empty box goes
// back to the derived name. `naming` is the open box, as { comp, text }: what is typed so far.
let naming = null;
// The names that were not saved, by comp id. The box opens again with the one typed.
const unsaved = new Map();
export function nameHtml(comp) {
  if (!edits) return esc(nameOf(comp));
  if (!naming || naming.comp !== comp.id) {
    return `<span id="comp-name" tabindex="0" ${tipOf("Click to rename this comp.")}>${esc(nameOf(comp))}</span>`;
  }
  return `<input id="name-edit" maxlength="60" value="${esc(naming.text)}" placeholder="${esc(comp.name)}" ${tipOf("Enter keeps the name. Escape leaves it as it was. Empty goes back to the derived name.")}>`;
}
// The line beside the name that says a name was not saved, and which.
export const nameStateHtml = (comp) =>
  problemOf(comp.id, "name") ? `<span class="note edit-state">${esc(`${unsaved.get(comp.id) || ""} ${problemOf(comp.id, "name")}`.trim())}</span>` : "";
function forgetUnsaved(compId) {
  unsaved.delete(compId);
  dropProblem(compId, "name");
}

function keepName(comp) {
  if (!naming || naming.comp !== comp.id) return;
  const typed = naming.text.trim();
  naming = null;
  const name = typed === comp.name ? "" : typed;
  forgetUnsaved(comp.id);
  if (name === ((edits[comp.id] || {}).name || "")) return render();
  putEdit(comp.id, "name", name, render, () => unsaved.set(comp.id, name));
}
// Keeps the name in the open box, for a change of page that the reader makes without leaving the box.
export function keepOpenName() {
  const comp = naming && compOf(naming.comp);
  if (comp) keepName(comp);
}

export function startCompName() {
  el("detail").addEventListener("click", (event) => {
    const comp = openedComp();
    if (!comp || !event.target.closest("#comp-name")) return;
    naming = { comp: comp.id, text: unsaved.get(comp.id) || nameOf(comp) };
    renderDetail();
    const box = el("name-edit");
    box.focus();
    box.select();
  });
  el("detail").addEventListener("input", (event) => {
    if (event.target.id === "name-edit") naming.text = event.target.value;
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
    const comp = openedComp();
    if (redrawing || !comp || event.target.id !== "name-edit") return;
    if (pressing) keepLater = () => keepName(comp);
    else keepName(comp);
  });
  el("detail").addEventListener("keydown", (event) => {
    const box = event.target;
    if (!openedComp()) return;
    if (box.id === "name-edit" && event.key === "Enter") keepName(openedComp());
    else if (box.id === "name-edit" && event.key === "Escape") {
      naming = null;
      forgetUnsaved(state.comp);
      renderDetail();
    } else if (box.id === "comp-name" && event.key === "Enter") box.click();
  });
}
