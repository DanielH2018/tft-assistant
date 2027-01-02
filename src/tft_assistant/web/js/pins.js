// The comps the reader pinned for the next game. The game view switches between them in one click.

import { nameOf } from "js/edits.js";
import { esc, redraw, tipOf } from "js/html.js";
import { keep, kept, whenKeptElsewhere } from "js/kept.js";
import { compOf } from "js/lookups.js";
import { render } from "js/views.js";

const PINS = "pins";
// The pinned comps the open snapshot holds, in the order they were pinned.
export const pinnedComps = () => kept(PINS, []).map(compOf).filter(Boolean);

const PIN = `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 1.5h6l-1 5 2.5 2.5v1.5h-9V9L6 6.5zM8 10.5V15"/></svg>`;
export function pinHtml(comp) {
  const pinned = kept(PINS, []).includes(comp.id);
  const does = pinned ? "Unpin" : "Pin";
  return `<button class="pin ${pinned ? "on" : ""}" data-pin="${comp.id}" aria-pressed="${pinned}" aria-label="${does} ${esc(nameOf(comp))}" ${tipOf(pinned ? "Unpin this comp." : "Pin this comp for your next game. The game view switches between the pinned comps.")}>${PIN}</button>`;
}

export function startPins() {
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-pin]");
    if (!button) return;
    const id = button.dataset.pin;
    const pins = kept(PINS, []);
    keep(PINS, pins.includes(id) ? pins.filter((pin) => pin !== id) : [...pins, id]);
    redraw(document.body, render);
  });
  whenKeptElsewhere(PINS, () => redraw(document.body, render));
}
