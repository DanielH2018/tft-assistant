// The categories a comp is in.

import { edits, problemOf, putEdit } from "js/edits.js";
import { capitalised, el, esc, tipOf } from "js/html.js";
import { openedComp, traitName } from "js/lookups.js";
import { snap } from "js/state.js";
import { render } from "js/views.js";

// A category groups comps that want the same thing from a game. The snapshot derives each comp's
// categories by rule, and the reader's edit changes them: a list where `-reroll` takes the comp
// out of a derived category and any other entry puts it in one.
const CATEGORY_NAMES = { reroll: "Reroll", "fast-9": "Fast 9", items: "Item Dependent" };
const CATEGORY_TIPS = {
  reroll: "The comp takes units to three stars, so it rolls at a low level.",
  "fast-9": "The comp levels to 9 before it rolls.",
  items: "The comp's carry has an item its boards place clearly worse without.",
};
const TRAIT_CATEGORY = "trait:";
export const categoryName = (category) =>
  category.startsWith(TRAIT_CATEGORY) ? traitName(category.slice(TRAIT_CATEGORY.length)) : CATEGORY_NAMES[category] || capitalised(category);
const categoryTip = (category) =>
  category.startsWith(TRAIT_CATEGORY)
    ? `The comp fields ${categoryName(category)} as a vertical.`
    : CATEGORY_TIPS[category] || "A category you added.";
const ownCategories = (comp) =>
  ((edits && edits[comp.id] && edits[comp.id].categories) || "").split(",").map((entry) => entry.trim()).filter(Boolean);
export function categoriesOf(comp) {
  const own = ownCategories(comp);
  const kept = comp.categories.filter((category) => !own.includes(`-${category}`));
  return [...new Set([...kept, ...own.filter((entry) => !entry.startsWith("-"))])];
}

// The categories of the selection's comps with the count of comps in each, the fixed ones first
// and then the traits by name.
function categoryCounts() {
  const counts = new Map();
  for (const comp of snap().comps) for (const category of categoriesOf(comp)) counts.set(category, (counts.get(category) || 0) + 1);
  const rank = (category) => (category.startsWith(TRAIT_CATEGORY) ? 1 : 0);
  return [...counts].sort(([a], [b]) => rank(a) - rank(b) || categoryName(a).localeCompare(categoryName(b)));
}

// The category the reader named, as its stored form: a known category by its shown name, or else
// the text as a category of their own.
function categoryNamed(text) {
  const wanted = text.trim().toLowerCase().replace(/,/g, " ").replace(/^-+/, "");
  const traits = Object.keys(snap().traits).map((id) => `${TRAIT_CATEGORY}${id}`);
  return [...Object.keys(CATEGORY_NAMES), ...traits].find((category) => categoryName(category).toLowerCase() === wanted) || wanted;
}

// What stands in each comp's "add a category" box, by comp id. A category that was not saved goes
// back there, unless the reader has typed another since.
const drafts = new Map();
// The categories that were not saved since the reader last changed a comp's list, by comp id. The
// box holds one text, so the line beside it names them all.
const failed = new Map();

// Puts the comp in the category or takes it out, as the smallest change to the reader's list.
function changeCategory(category, member, typed = "") {
  const comp = openedComp();
  const derived = comp.categories.includes(category);
  const own = ownCategories(comp).filter((entry) => entry !== category && entry !== `-${category}`);
  if (member !== derived) own.push(member ? category : `-${category}`);
  if (typed) drafts.delete(comp.id);
  failed.delete(comp.id);
  putEdit(comp.id, "categories", own.join(","), render, () => {
    if (!typed) return;
    drafts.set(comp.id, drafts.get(comp.id) || typed);
    failed.set(comp.id, [...(failed.get(comp.id) || []), typed]);
  });
}

export function categoriesHtml(comp) {
  const mine = categoriesOf(comp);
  if (!edits && !mine.length) return "";
  const chips = mine.map((category) => {
    const remove = edits ? `<button data-uncategory="${esc(category)}" data-tip="Take this comp out of the category">×</button>` : "";
    return `<span class="filter-chip" ${tipOf(categoryTip(category))}>${esc(categoryName(category))}${remove}</span>`;
  });
  const known = categoryCounts().filter(([category]) => !mine.includes(category));
  const add = edits
    ? `<input id="add-category" list="known-categories" maxlength="40" placeholder="add a category" value="${esc(drafts.get(comp.id) || "")}" ${tipOf("Enter puts this comp in the category. A name no category has starts one.")}>
       <datalist id="known-categories">${known.map(([category]) => `<option value="${esc(categoryName(category))}">`).join("")}</datalist>`
    : "";
  const problem = problemOf(comp.id, "categories");
  return `<p class="categories">${chips.join("")}${add}<span class="note edit-state">${esc(problem && `${(failed.get(comp.id) || []).join(", ")} ${problem}`.trim())}</span></p>`;
}

export function startCategories() {
  el("detail").addEventListener("click", (event) => {
    const uncategory = event.target.closest("[data-uncategory]");
    if (uncategory) changeCategory(uncategory.dataset.uncategory, false);
  });
  el("detail").addEventListener("input", (event) => {
    if (event.target.id === "add-category") drafts.set(openedComp().id, event.target.value);
  });
  el("detail").addEventListener("keydown", (event) => {
    const named = event.target.id === "add-category" && event.key === "Enter" && categoryNamed(event.target.value);
    if (named) changeCategory(named, true, event.target.value);
  });
}
