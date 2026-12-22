// A comp's name in its heading, which a click turns into a box.

import { renderDetail } from "js/comp-page.js";
import { edits, nameOf, putEdit } from "js/edits.js";
import { el, esc, tipOf } from "js/html.js";
import { openedComp } from "js/lookups.js";
import { state } from "js/state.js";
import { render } from "js/views.js";

// On a page a server keeps edits for, a click on the name in the comp's heading turns it into a
// box. Enter or leaving the box keeps the name, Escape drops the change, and an empty box goes
// back to the derived name.
let naming = null;
export function nameHtml(comp) {
  if (!edits) return esc(nameOf(comp));
  if (naming !== comp.id) {
    return `<span id="comp-name" tabindex="0" ${tipOf("Click to rename this comp.")}>${esc(nameOf(comp))}</span>`;
  }
  const own = (edits[comp.id] || {}).name || "";
  return `<input id="name-edit" maxlength="60" value="${esc(own || comp.name)}" placeholder="${esc(comp.name)}" ${tipOf("Enter keeps the name. Escape leaves it as it was. Empty goes back to the derived name.")}>`;
}

function keepName(comp, box) {
  if (naming !== comp.id) return;
  naming = null;
  const typed = box.value.trim();
  const name = typed === comp.name ? "" : typed;
  if (name === ((edits[comp.id] || {}).name || "")) return renderDetail();
  putEdit(comp.id, "name", name)
    .then(render)
    .catch(() => renderDetail());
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
  el("detail").addEventListener("focusout", (event) => {
    if (openedComp() && event.target.id === "name-edit") keepName(openedComp(), event.target);
  });
  el("detail").addEventListener("keydown", (event) => {
    const box = event.target;
    if (!openedComp()) return;
    if (box.id === "name-edit" && event.key === "Enter") keepName(openedComp(), box);
    else if (box.id === "name-edit" && event.key === "Escape") {
      naming = null;
      renderDetail();
    } else if (box.id === "comp-name" && event.key === "Enter") box.click();
  });
}
