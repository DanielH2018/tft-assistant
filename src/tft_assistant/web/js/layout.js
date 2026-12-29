// How the list and the detail pane share the window, and the two switches that change every table.

import { nameOf } from "js/edits.js";
import { el } from "js/html.js";
import { onPhone } from "js/phone.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// The Comp column is as wide as the longest name in the snapshot, so a comp renamed to a longer
// name widens it. The names of every comp count, not only the listed ones, so the column keeps
// its width while a filter changes the list.
const NAME_WIDTHS = [90, 360];
const pen = document.createElement("canvas").getContext("2d");
let nameWidth = 0;
export function fitNames() {
  const row = getComputedStyle(el("comps"));
  pen.font = `${row.fontWeight} ${row.fontSize} ${row.fontFamily}`;
  const longest = Math.max(0, ...snap().comps.map((comp) => pen.measureText(nameOf(comp)).width));
  // The 18 pixels are the mark that opens a comp's subcomps.
  const width = Math.ceil(Math.min(Math.max(longest + 20, NAME_WIDTHS[0]), NAME_WIDTHS[1]));
  if (width === nameWidth) return;
  nameWidth = width;
  document.documentElement.style.setProperty("--name-width", `${width}px`);
  applyListWidth();
}

// The detail content keeps one size. It is laid out at the pane's width and wraps to it, and the
// pane scrolls down when the content is taller. Only a pane too narrow for the widest thing that
// cannot wrap draws the content smaller, so nothing reaches past the pane's right edge. A phone
// never does: text drawn smaller there is too small to read, so its style makes every part wrap.
export function fitWidth() {
  const sheet = el("sheet");
  if (!sheet) return;
  if (onPhone()) return sheet.removeAttribute("style");
  const pane = el("detail");
  const padding = getComputedStyle(pane);
  const width = pane.clientWidth - parseFloat(padding.paddingLeft) - parseFloat(padding.paddingRight);
  let scale = 1;
  for (let attempt = 0; attempt < 4; attempt += 1) {
    sheet.style.zoom = scale;
    sheet.style.width = `${width / scale}px`;
    if (sheet.scrollWidth <= sheet.clientWidth) break;
    scale *= sheet.clientWidth / sheet.scrollWidth;
  }
}

// The list's width is a number of pixels, or "" for the width the stylesheet gives it. At 0 the
// comp page is maximized: it has the whole window. The browser keeps the width, and the width to
// go back to from maximized. The body's `maximized` class follows the width however it was set,
// so the button in the comp page's corner reads the same after a click and after a drag.
const LIST_WIDTH = "tft-assistant.list-width";
const LIST_RESTORE = "tft-assistant.list-restore";
const NARROWEST_LIST = 260;
// The list is never wider than the width that shows all of its columns: the Comp column's width
// and what the stylesheet states for the rest. A wider list would only add empty space and take
// it from the comp page.
// The switch for the adjusted column changes this width, so it is read when it is used.
const otherColumns = () => parseFloat(getComputedStyle(document.body).getPropertyValue("--other-columns"));
// The comp page's least width leaves the list its full width in a window 1,024 pixels wide.
const NARROWEST_DETAIL = 300;
const storedWidth = (key) => (localStorage.getItem(key) ? Number(localStorage.getItem(key)) : "");
// The browser keeps the width that was asked for, so a list dragged to its full width has it
// again after a longer name widens the Comp column.
// The carry's items take their column only in a list that shows every column with it. A narrower one
// drops columns from the right, and a comp's figures say more than its items.
const fitCarry = () => document.body.classList.toggle("no-carry", !onPhone() && document.querySelector("aside").clientWidth + 1 < otherColumns() + nameWidth);
function applyListWidth() {
  const asked = storedWidth(LIST_WIDTH);
  if (asked === "") document.body.style.removeProperty("--list-width");
  else document.body.style.setProperty("--list-width", `${Math.min(asked, otherColumns() + nameWidth)}px`);
  document.body.classList.toggle("maximized", asked === 0);
  fitCarry();
  fitWidth();
}
function setListWidth(asked) {
  localStorage.setItem(LIST_WIDTH, asked);
  applyListWidth();
}
function maximize(from) {
  if (from !== 0) localStorage.setItem(LIST_RESTORE, from);
  setListWidth(0);
}
export const MAXIMIZE = `<button id="maximize">
  <span class="grow" data-tip="Give the comp page the whole window"><svg viewBox="0 0 16 16"><path d="M9.5 2H14v4.5M14 2 9 7M6.5 14H2V9.5M2 14l5-5"/></svg></span>
  <span class="shrink" data-tip="Bring the list back"><svg viewBox="0 0 16 16"><path d="M13.5 7H9V2.5M9 7l5-5M2.5 9H7v4.5M7 9l-5 5"/></svg></span>
</button>`;

// A drag that passes the middle of the narrowest list maximizes the comp page, and a drag back
// past it brings the list back. `draggedFrom` is the width to restore after such a drag.
let draggedFrom = "";
const ADJUSTED = "tft-assistant.adjusted";
// The switch shows a column of adjusted averages beside the measured ones, in every table.
// A table sorted by that column goes back to the measured average when the column goes.
const showAdjusted = (shown) => {
  el("adjusted").checked = state.adjusted = shown;
  document.body.classList.toggle("adjusted", shown);
  if (!shown && state.sort === "adj") Object.assign(state, { sort: "avg", column: "c-avg num" });
  if (!shown && state.statSort === "adj") state.statSort = "avg";
  if (!shown && state.exploreSort === "adj") state.exploreSort = "avg";
  if (!shown && state.pairSort === "adj") state.pairSort = "avg";
};
const HIDE_NAMES = "tft-assistant.hide-names";
const showNames = (shown) => {
  el("names").checked = shown;
  document.body.classList.toggle("hide-names", !shown);
};
export function startLayout() {
  applyListWidth();
  addEventListener("resize", () => {
    fitCarry();
    fitWidth();
  });
  el("divider").addEventListener("pointerdown", (event) => {
    event.target.setPointerCapture(event.pointerId);
    draggedFrom = storedWidth(LIST_WIDTH);
    document.body.classList.add("resizing");
  });
  el("divider").addEventListener("pointermove", (event) => {
    if (!document.body.classList.contains("resizing")) return;
    if (event.clientX < NARROWEST_LIST / 2) maximize(draggedFrom);
    else setListWidth(Math.round(Math.min(Math.max(event.clientX, NARROWEST_LIST), innerWidth - NARROWEST_DETAIL)));
  });
  el("divider").addEventListener("pointerup", () => document.body.classList.remove("resizing"));
  el("divider").addEventListener("dblclick", () => setListWidth(""));
  el("detail").addEventListener("click", (event) => {
    if (!event.target.closest("#maximize")) return;
    if (document.body.classList.contains("maximized")) setListWidth(storedWidth(LIST_RESTORE));
    else maximize(storedWidth(LIST_WIDTH));
  });
  showAdjusted(Boolean(localStorage.getItem(ADJUSTED)));
  el("adjusted").addEventListener("change", (event) => {
    showAdjusted(event.target.checked);
    if (state.adjusted) localStorage.setItem(ADJUSTED, "1");
    else localStorage.removeItem(ADJUSTED);
    applyListWidth();
    render();
  });
  showNames(!localStorage.getItem(HIDE_NAMES));
  el("names").addEventListener("change", (event) => {
    showNames(event.target.checked);
    if (event.target.checked) localStorage.removeItem(HIDE_NAMES);
    else localStorage.setItem(HIDE_NAMES, "1");
    fitWidth();
  });
}
