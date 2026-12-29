// The augments of the Tables tab.

import {
  allAugmentsProblemsHtml, askedOf, augmentButtons, augmentIcon, augmentMatches, augmentsOf, setAugment, STAGE_NAMES, TIER_NAMES,
} from "js/augments.js";
import { SORTS } from "js/comp-list.js";
import { edits, nameOf } from "js/edits.js";
import { showTip, tintedHtml } from "js/hover.js";
import { el, esc, redraw, tipOf } from "js/html.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { augmentOf, traitName } from "js/lookups.js";
import { openPage } from "js/phone.js";
import { section } from "js/sections.js";
import { snap, state } from "js/state.js";
import { setView } from "js/views.js";

Object.assign(state, { augmentFilters: [], augmentFilter: "", augmentTier: null, augmentStage: null, augment: null });

const augmentPhrases = () => [...state.augmentFilters, state.augmentFilter].map((phrase) => phrase.trim().toLowerCase()).filter(Boolean);
const augmentPasses = (id) => augmentMatches(id, { tier: state.augmentTier, stage: state.augmentStage, phrases: augmentPhrases() });

// What the reader has typed in the box that puts an augment on a comp, by augment id.
const drafts = new Map();

// The list of augments beside one augment's page: what it does, the comps it is on, and the
// comps of the traits the data ties it to.
export function renderAugments() {
  showTip(null);
  const all = Object.keys(snap().augments || {});
  const users = new Map();
  for (const comp of snap().comps) for (const id of augmentsOf(comp)) users.set(id, [...(users.get(id) || []), comp]);
  const listed = all.filter(augmentPasses);
  if (!listed.includes(state.augment)) state.augment = listed[0] || null;
  const rows = listed
    .map((id) => {
      const count = (users.get(id) || []).length;
      const augment = augmentOf(id);
      return `<li data-augment-pick="${esc(id)}" class="${id === state.augment ? "selected" : ""}">${augmentIcon(id)}<span class="augment-name">${esc(augment.name)}</span>
        <span class="augment-does note">${esc(augment.desc.split("\n")[0])}</span>
        ${count ? `<span class="augment-count">${count} comp${count === 1 ? "" : "s"}</span>` : ""}${augment.tier ? `<span class="augment-tier tier${augment.tier}">${TIER_NAMES[augment.tier]}</span>` : ""}</li>`;
    })
    .join("");
  el("augments").innerHTML = `${augmentButtons(state.augmentTier, state.augmentStage)}<ol>${rows || `<li class="note">No augment passes the filters.</li>`}</ol>`;
  const id = state.augment;
  if (!id) {
    el("detail").innerHTML = `<p class="empty">${MAXIMIZE} ${all.length ? "No augment passes the filters." : "This snapshot lists no augments."}</p>`;
    return;
  }
  const augment = augmentOf(id);
  const on = users.get(id) || [];
  const chips = on
    .map(
      (comp) => `<span class="augment-chip"><span class="plays" data-open="${comp.id}" ${tipOf(nameOf(comp), "Click to open the comp.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>${
        edits ? `<button data-unaugment="${esc(id)}" data-comp="${comp.id}" data-tip="Take the augment off this comp">×</button>` : ""
      }</span>`,
    )
    .join("");
  const others = snap().comps.filter((comp) => !on.includes(comp));
  const add = edits
    ? `<input class="add-augment-comp" data-augment-for="${esc(id)}" list="known-comps" maxlength="60" placeholder="add to a comp" value="${esc(drafts.get(id) || "")}" ${tipOf("Type a comp's name and press Enter to put this augment on it.")}>
       <datalist id="known-comps">${others.map((comp) => `<option value="${esc(nameOf(comp))}">`).join("")}</datalist>`
    : `<span class="note">${on.length ? "" : "On no comp. "}This page cannot save: open it from its server to add augments to comps.</span>`;
  // The comps of a trait the data ties the augment to, as places it is likely to belong.
  const suggested = others.filter((comp) => comp.traits.some((trait) => augment.traits.includes(trait.trait))).sort(SORTS.play);
  const offers = suggested
    .map(
      (comp) => `<span class="augment-chip"><span class="plays" data-open="${comp.id}" ${tipOf(nameOf(comp), "Click to open the comp.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>${
        edits ? `<button data-augment-add="${esc(id)}" data-comp="${comp.id}" data-tip="Put the augment on this comp">+</button>` : ""
      }</span>`,
    )
    .join("");
  const facts = [TIER_NAMES[augment.tier], augment.stages.length ? `offered at ${augment.stages.map((stage) => STAGE_NAMES[stage]).join(", ")}` : "", ...augment.traits.map(traitName)].filter(Boolean).join(" · ");
  const sheet = `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>${augmentIcon(id)}${esc(augment.name)}</h1></div>${facts ? `<p class="stats">${esc(facts)}</p>` : ""}</header>
    ${section("What it does", `<div class="augment-text">${tintedHtml(augment.desc || "The data has no text for this augment.")}</div>`)}
    ${section("Comps", `<div class="augment-row">${chips}${add}${allAugmentsProblemsHtml()}</div>`, { info: "The comps you recommend this augment for.\nNo match records augments, so the page derives none: the list is yours." })}
    ${offers ? section("Trait comps", `<div class="augment-row">${offers}</div>`, { info: "Comps that field a trait the data ties this augment to, the most played first." }) : ""}
  </div>`;
  redraw(el("detail"), () => (el("detail").innerHTML = sheet));
  fitWidth();
}

export function startAugmentsTab() {
  el("augments").addEventListener("click", (event) => {
    const asked = askedOf(event.target);
    const pick = event.target.closest("[data-augment-pick]");
    if (asked) Object.assign(state, "tier" in asked ? { augmentTier: asked.tier } : { augmentStage: asked.stage });
    else if (pick)
      return openPage(() => {
        state.augment = pick.dataset.augmentPick;
        renderAugments();
      });
    else return;
    renderAugments();
  });
  // An augment's name on a comp's page opens it, with no filter that would leave it out.
  el("detail").addEventListener("click", (event) => {
    const open = event.target.closest("[data-augment-open]");
    if (!open) return;
    openPage(() => {
      Object.assign(state, { augment: open.dataset.augmentOpen, augmentFilters: [], augmentFilter: "", augmentTier: null, augmentStage: null, tables: "augments" });
      setView("tables");
    });
  });
  el("detail").addEventListener("keydown", (event) => {
    const box = event.target;
    if (event.key !== "Enter" || !box.classList.contains("add-augment-comp")) return;
    const comp = snap().comps.find((candidate) => nameOf(candidate).toLowerCase() === box.value.trim().toLowerCase());
    if (!comp) return;
    drafts.delete(box.dataset.augmentFor);
    setAugment(comp, box.dataset.augmentFor, true);
  });
  el("detail").addEventListener("input", (event) => {
    if (event.target.classList.contains("add-augment-comp")) drafts.set(event.target.dataset.augmentFor, event.target.value);
  });
}
