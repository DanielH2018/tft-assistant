// Elements by their id, text on its way into HTML, and drawing around a box the reader types in.

export const el = (id) => document.getElementById(id);
export const esc = (text) =>
  String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const pct = (share) => `${Math.round(share * 100)}%`;

// The text of a hover card, as a `data-tip` attribute: one line for each part that has something to say.
export const tipOf = (...lines) => `data-tip="${esc(lines.filter(Boolean).join("\n"))}"`;
// The "i" whose hover card explains the thing beside it, one line for each text.
export const infoMark = (...lines) => `<span class="info" tabindex="0" ${tipOf(...lines)}>i</span>`;
// A category of the reader's own is stored in lower case and shown with each word capitalised.
export const capitalised = (words) => words.replace(/(^|\s)\S/g, (first) => first.toUpperCase());

// Whether `redraw` is replacing part of the page. A box it takes away loses the focus, and the reader
// did not leave it.
export let redrawing = false;
// What finds a control again after its pane is drawn anew. Any other thing goes by its data, inside its own table.
function selectorOf(control) {
  if (control.id) return `#${control.id}`;
  if (control.matches("input")) return `.${control.className}`;
  if (control.matches("section > h2")) return `${selectorOf(control.parentElement)} > h2`;
  const data = [...control.attributes].find(({ name }) => name.startsWith("data-") && !name.startsWith("data-tip"));
  if (!data) return null;
  const table = control.closest("[data-table]");
  return `${table ? `[data-table="${table.dataset.table}"] ` : ""}[${data.name}="${CSS.escape(data.value)}"]`;
}
// Runs `draw`, which replaces what `pane` holds, and puts the focus back on the control that had it, with
// the caret of a box. The text of a box is for the module that draws it to keep.
export function redraw(pane, draw) {
  const box = document.activeElement;
  const selector = pane.contains(box) && selectorOf(box);
  const { selectionStart: from = null, selectionEnd: to } = box;
  redrawing = true;
  try {
    draw();
  } finally {
    redrawing = false;
  }
  const next = selector && document.querySelector(selector);
  if (!next) return;
  next.focus({ preventScroll: true });
  if (from !== null) next.setSelectionRange(from, to);
}
