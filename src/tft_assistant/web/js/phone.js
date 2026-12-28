// What a phone does that a wide window does not: it shows a comp or an augment in place of the
// list it was picked from, and its back gesture returns there.

import { readAddress } from "js/address.js";
import { keepOpenName } from "js/comp-name.js";
import { el } from "js/html.js";
import { state } from "js/state.js";
import { setView } from "js/views.js";

// The stylesheet's phone rules hold the same query.
const PHONE = matchMedia("(max-width: 700px), (max-width: 960px) and (max-height: 500px)");
export const onPhone = () => PHONE.matches;

export const place = () => ({ view: state.view, comp: state.comp, augment: state.augment, tables: state.tables, reading: document.body.classList.contains("reading"), top: scrollY });
// The whole page scrolls on a phone, so a view would otherwise open as far down as the last one was.
export function showList() {
  document.body.classList.remove("reading");
  if (onPhone()) scrollTo(0, 0);
}
function showPage(top) {
  document.body.classList.add("reading");
  scrollTo(0, top);
}

// Makes a change that opens a page. On a phone the page takes the list's place, and the browser's
// history keeps where the reader was.
export function openPage(change) {
  if (!onPhone()) return change();
  history.replaceState(place(), "");
  change();
  showPage(0);
  history.pushState(place(), "");
}

export function startPhone() {
  history.scrollRestoration = "manual";
  el("back").addEventListener("click", () => history.back());
  addEventListener("popstate", ({ state: was }) => {
    const asked = readAddress();
    if (!was || !onPhone()) return asked && setView("explorer");
    keepOpenName();
    Object.assign(state, { comp: was.comp, augment: was.augment, tables: was.tables });
    setView(was.view);
    if (was.reading) showPage(was.top);
    else scrollTo(0, was.top);
  });
}
