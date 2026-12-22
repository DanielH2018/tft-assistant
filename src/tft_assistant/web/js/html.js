// Elements by their id, and text on its way into HTML.

export const el = (id) => document.getElementById(id);
export const esc = (text) =>
  String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const pct = (share) => `${Math.round(share * 100)}%`;

// The text of a hover card, as a `data-tip` attribute: one line for each part that has something to say.
export const tipOf = (...lines) => `data-tip="${esc(lines.filter(Boolean).join("\n"))}"`;
// A category of the reader's own is stored in lower case and shown with each word capitalised.
export const capitalised = (words) => words.replace(/(^|\s)\S/g, (first) => first.toUpperCase());
