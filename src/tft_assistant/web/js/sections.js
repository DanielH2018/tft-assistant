// The sections of a page in the detail pane, which fold to their headings.

import { el, tipOf } from "js/html.js";
import { render } from "js/views.js";

// A click on a section's heading folds the section to its heading, or opens it again. The fold
// belongs to the section, not to one comp, so it holds as the comp changes and after a reload.
// The browser keeps the names of the folded sections, and of the opened ones among those that start folded.
const FOLDED = "tft-assistant.folded-sections";
const OPENED = "open ";
function keptFolds() {
  try {
    return new Set(JSON.parse(localStorage.getItem(FOLDED) || "[]"));
  } catch {
    return new Set();
  }
}
const kept = keptFolds();
// `width` says how a section shares a row with its neighbours. A section takes the width of its
// content laid on one line. "wraps" and "half" mark a section whose content wraps, so its content
// has no width of its own: it asks for a fixed width and takes what is left of the row.
// `info` explains how to read the section. It is the hover card of the "i" beside the heading,
// which stays on the line of the heading's last word. A `closed` section is folded until the reader opens it.
export function section(title, body, { width = "", info = "", closed = false } = {}) {
  const name = closed ? OPENED + title : title;
  const fold = kept.has(name) !== closed ? "folded" : "";
  const mark = info ? `<span class="info" tabindex="0" ${tipOf(info)}>i</span>` : "";
  const words = title.split(" ");
  const heading = `${words.slice(0, -1).join(" ")} <span class="last">${words.at(-1)}${mark}</span>`;
  return `<section class="${width} ${fold}" data-section="${title}" data-fold="${name}"><h2>${heading}</h2>${body}</section>`;
}

export function startSections() {
  el("detail").addEventListener("click", (event) => {
    const heading = !event.target.closest(".info") && event.target.closest("section > h2");
    if (!heading) return;
    const name = heading.parentElement.dataset.fold;
    if (!kept.delete(name)) kept.add(name);
    localStorage.setItem(FOLDED, JSON.stringify([...kept]));
    render();
  });
}
