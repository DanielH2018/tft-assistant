// Elements by their id, text on its way into HTML, and drawing around a box the reader types in.

export const el = (id) => document.getElementById(id);
export const esc = (text) =>
  String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const pct = (share) => `${Math.round(share * 100)}%`;

// The text of a hover card, as a `data-tip` attribute: one line for each part that has something to say.
export const tipOf = (...lines) => `data-tip="${esc(lines.filter(Boolean).join("\n"))}"`;
// A category of the reader's own is stored in lower case and shown with each word capitalised.
export const capitalised = (words) => words.replace(/(^|\s)\S/g, (first) => first.toUpperCase());

// Whether `redraw` is replacing part of the page. A box it takes away loses the focus, and the reader
// did not leave it.
export let redrawing = false;
// Runs `draw`, which replaces what `pane` holds, and puts the focus and the caret back in the box
// the reader is typing in. The text of a box is for the module that draws it to keep.
export function redraw(pane, draw) {
  const box = document.activeElement;
  const typing = pane.contains(box) && box.matches("input") && { selector: box.id ? `#${box.id}` : `.${box.className}`, from: box.selectionStart, to: box.selectionEnd };
  redrawing = true;
  try {
    draw();
  } finally {
    redrawing = false;
  }
  const next = typing && el("detail").querySelector(typing.selector);
  if (!next) return;
  next.focus();
  if (typing.from !== null) next.setSelectionRange(typing.from, typing.to);
}
