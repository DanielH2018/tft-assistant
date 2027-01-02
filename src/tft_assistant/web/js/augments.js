// A comp's augments, and what every list of augments on the page shares.

import { drawPicker } from "js/augment-picker.js";
import { edits, problemOf, problemsOf, putEdit } from "js/edits.js";
import { el, esc, tipOf } from "js/html.js";
import { augmentOf, compOf, traitName } from "js/lookups.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// No match says which augments a board took, so the page derives nothing about them. It lists
// the set's augments from the static data, and the reader says which ones a comp wants: a comp's
// edit holds their ids in its `augments` field, in the order they were added, or `NONE` when they took
// every augment off.
const NONE = ",";
export const TIER_NAMES = { 1: "Silver", 2: "Gold", 3: "Prismatic" };
// A game offers augments at three picks. The data marks which of them offer an augment.
export const STAGE_NAMES = { 1: "2-1", 2: "3-2", 3: "4-2" };
// The reader's own augments of a comp, or null when they left the comp its guide's.
function ownAugments(comp) {
  const kept = (edits && edits[comp.id] && edits[comp.id].augments) || "";
  const own = kept.split(",").filter(augmentOf);
  return own.length || kept === NONE ? own : null;
}
// A comp's augments: the reader's own, or else the ones of the guide the build found for it.
export const augmentsOf = (comp) => ownAugments(comp) ?? ((comp.guide && comp.guide.augments) || []).filter(augmentOf);
// Why a comp's augments were not saved, as a line; nothing when they were.
export const augmentsProblemHtml = (comp) => (comp && problemOf(comp.id, "augments") ? `<span class="note edit-state">${esc(problemOf(comp.id, "augments"))}</span>` : "");
// The same for every comp whose augments were not saved, for an augment's page.
export const allAugmentsProblemsHtml = () => `<span class="note edit-state">${esc(problemsOf("augments").join(" "))}</span>`;
function saveAugments(comp, augments) {
  putEdit(comp.id, "augments", augments, () => {
    render();
    if (state.picker) drawPicker();
  });
}
// Drops the reader's own augments for a comp, so the guide's show again.
const useGuideAugments = (comp) => saveAugments(comp, "");
export function setAugment(comp, id, member) {
  const others = augmentsOf(comp).filter((other) => other !== id);
  saveAugments(comp, (member ? [...others, id] : others).join(",") || NONE);
}
// Whether the set's data states a tier for any augment, and a pick. A set whose data states none has no
// buttons for it, since each would leave an empty list.
const statesTier = () => Object.values(snap().augments).some((augment) => augment.tier);
const statesStage = () => Object.values(snap().augments).some((augment) => augment.stages.length);
// Whether an augment is of the tier and the pick asked for and holds every phrase in its name,
// its text, its tier or a trait it is tied to. An augment the data marks no pick for passes only
// when no pick is asked for.
export function augmentMatches(id, { tier, stage, phrases }) {
  const augment = augmentOf(id);
  if (tier !== null && statesTier() && augment.tier !== tier) return false;
  if (stage !== null && statesStage() && !augment.stages.includes(stage)) return false;
  const words = [augment.name, augment.desc, TIER_NAMES[augment.tier] || "", ...augment.traits.map(traitName)].join(" ").toLowerCase();
  return phrases.every((phrase) => words.includes(phrase));
}
// The tier buttons and the pick buttons, for the tab's list and for the picker.
export function augmentButtons(tier, stage) {
  const row = (attribute, names, on, all) =>
    [[null, all], ...Object.entries(names).map(([value, name]) => [Number(value), name])]
      .map(([value, name]) => `<button ${attribute}="${value === null ? "" : value}" class="${value === on ? "on" : ""}">${name}</button>`)
      .join("");
  const tiers = statesTier() ? `<div class="stat-kinds">${row("data-augment-tier", TIER_NAMES, tier, "All tiers")}</div>` : "";
  const picks = `<div class="stat-kinds" ${tipOf("The pick that offers an augment: the first at stage 2-1, the second at 3-2, the third at 4-2.", "From marks in the game's data whose names are hidden, or from TFT Academy's list, so treat it as likely, not certain.")}>${row("data-augment-stage", STAGE_NAMES, stage, "Any stage")}</div>`;
  return `${tiers}${statesStage() ? picks : ""}`;
}

export function augmentIcon(id) {
  const augment = augmentOf(id);
  const picture = augment.icon ? `<img src="${esc(augment.icon)}" alt="" loading="lazy">` : `<span class="blank">${esc(augment.name.slice(0, 1))}</span>`;
  return `<span class="augment-icon tier${augment.tier || 0}" data-augment="${esc(id)}" ${tipOf(augment.name, augment.desc)}>${picture}</span>`;
}

// A comp's augments, each with a button that takes it off, and a box that adds one by name. On a
// page that cannot save, the list alone; nothing where it is empty.
export function augmentsHtml(comp) {
  const mine = augmentsOf(comp);
  if (!edits && !mine.length) return "";
  const chips = mine.map(
    (id) => `<span class="augment-chip">${augmentIcon(id)}<span class="augment-name" data-augment-open="${esc(id)}" ${tipOf("Click to see the augment and the comps it is on.")}>${esc(augmentOf(id).name)}</span>${
      edits ? `<button data-unaugment="${esc(id)}" data-comp="${comp.id}" data-tip="Take this augment off the comp">×</button>` : ""
    }</span>`,
  );
  const add = edits ? `<button class="pick-augments" data-pick-augments="${comp.id}" ${tipOf("Open the augments, with their pictures, to put some on this comp or take some off.")}>${mine.length ? "Edit" : "Add augments"}</button>` : "";
  const back =
    edits && comp.guide && ownAugments(comp)
      ? `<button class="pick-augments" data-guide-augments="${comp.id}" ${tipOf("These are your own augments for this comp.", "Click to drop them and show the guide's.")}>Use the guide's</button>`
      : "";
  return `<div class="augment-row">${chips.join("")}${add}${back}${augmentsProblemHtml(comp)}</div>`;
}
export const AUGMENTS_INFO = "The augments for this comp. No match records augments, so they come from TFT Academy's guide for the comp, where it has one, until you choose your own.\nThe guide's advice is in the comp's notes.\nThe button opens every augment with its picture: click one to put it on the comp, and again to take it off. An augment's × takes it off too.";

export function startAugments() {
  el("detail").addEventListener("click", (event) => {
    const off = event.target.closest("[data-unaugment]");
    const add = event.target.closest("[data-augment-add]");
    const guided = event.target.closest("[data-guide-augments]");
    if (guided) useGuideAugments(compOf(guided.dataset.guideAugments));
    else if (off) setAugment(compOf(off.dataset.comp), off.dataset.unaugment, false);
    else if (add) setAugment(compOf(add.dataset.comp), add.dataset.augmentAdd, true);
  });
}
// The tier or the pick a button of `augmentButtons` asks for, as the fields `augmentMatches` reads.
export function askedOf(target) {
  const button = target.closest("[data-augment-tier], [data-augment-stage]");
  if (!button) return null;
  const [[attribute, value]] = Object.entries(button.dataset);
  return { [attribute === "augmentTier" ? "tier" : "stage"]: value === "" ? null : Number(value) };
}
