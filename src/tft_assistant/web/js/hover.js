// The one hover card of the page.

import { STAGE_NAMES, TIER_NAMES } from "js/augments.js";
import { esc } from "js/html.js";
import { augmentOf, itemHolders, rosterUnits, traitName, unitName, unitOf } from "js/lookups.js";
import { onPhone } from "js/phone.js";
import { snap } from "js/state.js";

export const tintedHtml = (text) => esc(text).replace(STAT_WORDS, (word) => `<b class="stat-${STAT_TINTS.find(([name]) => name === word)[1]}">${word}</b>`);

// One box is the hover card of the whole page. It shows the `data-tip` of the nearest thing under
// the pointer or the focus that has one. It is fixed to the window, not laid out in the page, so
// no pane's edge clips it. It goes under its thing, or above when there is no room under.
const tip = document.body.appendChild(Object.assign(document.createElement("div"), { id: "tip" }));
// The box put under its thing, or above it when there is no room under.
function placeTip(marked, parts) {
  tip.replaceChildren(...parts);
  tip.style.left = "0px";
  const at = marked.getBoundingClientRect();
  const below = at.bottom + 6;
  tip.style.left = `${Math.max(8, Math.min(at.left, innerWidth - tip.offsetWidth - 8))}px`;
  tip.style.top = `${below + tip.offsetHeight > innerHeight ? Math.max(8, at.top - 6 - tip.offsetHeight) : below}px`;
}
const made = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });

// A stat's name in the game's text takes the stat's colour, so a reader finds what an item or an
// ability gives without reading the sentence.
const STAT_TINTS = [
  ["Attack Damage", "ad"],
  ["Ability Power", "ap"],
  ["Attack Speed", "as"],
  ["Magic Resistance", "mr"],
  ["Magic Resist", "mr"],
  ["Armor", "armor"],
  ["Health", "health"],
  ["Mana Regen", "mana"],
  ["Mana", "mana"],
  ["Crit Chance", "crit"],
  ["Critical Strike Chance", "crit"],
  ["Crit Damage", "crit"],
  ["Durability", "armor"],
  ["Omnivamp", "health"],
];
const STAT_WORDS = new RegExp(`\\b(${STAT_TINTS.map(([name]) => name).join("|")})\\b`, "g");
// A picture for each stat, drawn in the stat's colour. An item's card gives the stats it adds
// as a picture and a number each, which reads faster than the stat's name.
const STAT_ICONS = {
  ad: "M13.6 1.4l1 1-7.3 8.4 1.4 1.4-1 1-1.6-1.6-2.3 2.3-1.3-1.3 2.3-2.3-1.6-1.6 1-1 1.4 1.4z",
  ap: "M8 1.3c1.2 2.7 4 4.4 4 7.6a4 4 0 11-8 0c0-1.6.8-2.6 1.6-3.6.3 1 .8 1.6 1.4 1.9C6.8 5.3 7.2 3.2 8 1.3z",
  as: "M9.6 1L3.4 9.1h3.7L5.9 15l6.7-8.6H8.9z",
  armor: "M8 1.4l5.6 2v4.3c0 3.2-2.3 5.7-5.6 6.9-3.3-1.2-5.6-3.7-5.6-6.9V3.4z",
  mr: "M8 1.4l5.6 2v4.3c0 3.2-2.3 5.7-5.6 6.9-3.3-1.2-5.6-3.7-5.6-6.9V3.4zM8 5.1a2.7 2.7 0 100 5.4 2.7 2.7 0 000-5.4z",
  health: "M8 14.2S2.4 10.5 2.4 6.6C2.4 4.6 3.9 3.1 5.7 3.1c1 0 1.8.5 2.3 1.3.5-.8 1.3-1.3 2.3-1.3 1.8 0 3.3 1.5 3.3 3.5 0 3.9-5.6 7.6-5.6 7.6z",
  mana: "M8 1.4s4.6 5.1 4.6 8.3a4.6 4.6 0 11-9.2 0C3.4 6.5 8 1.4 8 1.4z",
  crit: "M8 .9l1.9 4.5 4.7.6-3.6 3.1 1.2 4.8L8 11.3l-4.2 2.6L5 9.1 1.4 6l4.7-.6z",
};
// "+10% Attack Damage · +20 Armor" as a picture and a number for each stat. A stat with no
// picture keeps its name.
function statLine(text) {
  return String(text)
    .split(" · ")
    .filter(Boolean)
    .map((part) => {
      const [, amount, name] = part.match(/^(\S+) (.+)$/) || [null, "", part];
      const tint = (STAT_TINTS.find(([known]) => known === name) || [])[1];
      const one = made("span", `stat-amount ${tint ? `stat-${tint}` : ""}`);
      if (STAT_ICONS[tint]) one.innerHTML = `<svg viewBox="0 0 16 16" aria-label="${esc(name)}"><path fill-rule="evenodd" d="${STAT_ICONS[tint]}"/></svg>`;
      one.append(document.createTextNode(STAT_ICONS[tint] ? amount : part));
      one.title = name;
      return one;
    });
}
function tinted(text) {
  const pieces = String(text).split(STAT_WORDS);
  return pieces.map((piece, index) => (index % 2 ? made("b", `stat-${STAT_TINTS.find(([name]) => name === piece)[1]}`, piece) : document.createTextNode(piece)));
}

// A card of text. One that opens on a name has the name as its title. A section's explanation
// opens on a sentence, and stays plain. Each block after the first starts with a line that names it.
function drawTip(marked, blocks) {
  const [first, ...rest] = blocks[0].split("\n");
  const titled = first.length <= 40 && !first.endsWith(".");
  const parts = [];
  if (titled) parts.push(made("b", "tip-title", first));
  parts.push(document.createTextNode(titled ? rest.join("\n") : blocks[0]));
  for (const block of blocks.slice(1)) {
    const [head, ...body] = block.split("\n");
    parts.push(made("span", "tip-block", body.length ? "" : block));
    if (body.length) parts[parts.length - 1].append(made("b", "", head), ...tinted(`\n${body.join("\n")}`));
  }
  placeTip(marked, parts);
}

// An item's card: its picture, name and stats, what it does, the components that make it, the
// note of the place it is drawn in, and the units that hold it most.
function drawItem(marked, item) {
  const picture = (src, className) => Object.assign(made("img", className), { src: src || "", alt: "" });
  const head = made("div", "tip-head");
  const words = made("div", "");
  const stats = made("span", "tip-stats");
  stats.append(...statLine(item.stats || ""));
  words.append(made("b", "tip-title", item.name), stats);
  head.append(picture(item.icon, "item-icon"), words);
  const parts = [head];
  if (item.desc) {
    parts.push(made("div", "tip-block"));
    parts[parts.length - 1].append(...tinted(item.desc));
  }
  const recipe = (snap().recipes || {})[marked.dataset.item] || [];
  if (recipe.length) {
    const row = made("div", "tip-recipe");
    recipe.forEach((part, index) => row.append(...(index ? [made("b", "", "+")] : []), picture((snap().items[part] || {}).icon, "item-icon")));
    parts.push(row);
  } else if ((item.recipe || []).length) parts.push(made("div", "tip-recipe", item.recipe.join(" + ")));
  if (marked.dataset.tipNote) parts.push(made("div", "tip-block", marked.dataset.tipNote));
  const units = itemHolders(marked.dataset.item);
  if (units.length) {
    const holders = made("div", "tip-holders");
    holders.append(made("b", "", "Recommended holders"), unitRow(units));
    parts.push(holders);
  }
  if (marked.classList.contains("plans")) parts.push(made("div", "tip-block", "Click to open the comp in the planner with this item selected."));
  placeTip(marked, parts);
}

// A row of unit pictures, each in its cost's colour. With `lit` units named, the others are dimmed.
function unitRow(units, lit = []) {
  const row = made("div", "tip-units");
  for (const id of units) {
    const tile = made("span", `cost${unitOf(id).cost} ${lit.length && !lit.includes(id) ? "dim" : ""}`);
    tile.append(Object.assign(made("img", ""), { src: unitOf(id).icon || "", alt: unitName(id) }));
    row.append(tile);
  }
  return row;
}

// A trait's card: its picture and name, what it does, a line for each breakpoint with the one
// reached here in full and the others dimmed, and the units that have the trait.
function drawTrait(marked, trait) {
  const head = made("div", "tip-head");
  const words = made("div", "");
  words.append(made("b", "tip-title", trait.name), made("span", "tip-stats", marked.dataset.tipNote || ""));
  head.append(Object.assign(made("img", "trait-icon"), { src: trait.icon || "", alt: "" }), words);
  const parts = [head];
  if (trait.desc) {
    parts.push(made("div", "tip-block"));
    parts[parts.length - 1].append(...tinted(trait.desc));
  }
  const reached = (trait.breakpoints || []).filter((needed) => needed <= Number(marked.dataset.traitCount)).length;
  const rows = made("div", "tip-rows");
  (trait.rows || []).forEach((line, index) => {
    if (!line) return;
    const row = made("div", index === reached - 1 ? "on" : "");
    row.append(...tinted(line));
    rows.append(row);
  });
  if (rows.children.length) parts.push(rows);
  const units = rosterUnits().filter((id) => unitOf(id).traits.includes(marked.dataset.trait));
  if (units.length) parts.push(unitRow(units, (marked.dataset.tipUnits || "").split(" ").filter(Boolean)));
  placeTip(marked, parts);
}

// A unit's card: its picture, name, cost and traits, the note of the place it is drawn in, and
// its ability. The ability is the same wherever the unit is drawn, so it is read here and not
// written into every tile.
function drawUnit(marked, unit) {
  const head = made("div", "tip-head");
  const words = made("div", "");
  const [, , ...note] = marked.dataset.tip.split("\n");
  const facts = made("span", "tip-stats tip-traits");
  if (unit.cost) facts.append(made("span", "", `${unit.cost} cost`));
  for (const trait of unit.traits) {
    const named = made("span", "tip-trait");
    const { icon } = snap().traits[trait] || {};
    if (icon) named.append(Object.assign(made("img", ""), { src: icon, alt: "" }));
    named.append(document.createTextNode(traitName(trait)));
    facts.append(named);
  }
  words.append(made("b", "tip-title", unitName(marked.dataset.unit)), facts);
  const face = made("span", `tip-face cost${unit.cost}`);
  face.append(Object.assign(made("img", ""), { src: unit.icon || "", alt: "" }));
  head.append(face, words);
  const parts = [head];
  if (note.length) parts.push(made("div", "tip-block", note.join("\n")));
  if (unit.ability) {
    const [name, ...lines] = unit.ability.split("\n");
    const block = made("div", "tip-block");
    block.append(made("b", "", name), ...tinted(`\n${lines.join("\n")}`));
    parts.push(block);
  }
  placeTip(marked, parts);
}

// An augment's card: its picture, name, tier and traits, then what it does.
function drawAugment(marked, augment) {
  const head = made("div", "tip-head");
  const words = made("div", "");
  words.append(made("b", "tip-title", augment.name), made("span", "tip-stats", [TIER_NAMES[augment.tier], augment.stages.length ? `at ${augment.stages.map((stage) => STAGE_NAMES[stage]).join(", ")}` : "", ...augment.traits.map(traitName)].filter(Boolean).join(" · ")));
  const face = made("span", `augment-icon tier${augment.tier || 0}`);
  face.append(augment.icon ? Object.assign(made("img", ""), { src: augment.icon, alt: "" }) : made("span", "blank", augment.name.slice(0, 1)));
  head.append(face, words);
  const parts = [head];
  if (augment.desc) {
    parts.push(made("div", "tip-block"));
    parts[parts.length - 1].append(...tinted(augment.desc));
  }
  placeTip(marked, parts);
}

export function showTip(target) {
  const marked = target && target.closest ? target.closest("[data-tip]") : null;
  tip.style.display = marked ? "block" : "none";
  if (!marked) return;
  const augment = marked.dataset.augment && augmentOf(marked.dataset.augment);
  if (augment) return drawAugment(marked, augment);
  const item = marked.dataset.item && snap().items[marked.dataset.item];
  if (item) return drawItem(marked, item);
  const trait = marked.dataset.trait && snap().traits[marked.dataset.trait];
  if (trait) return drawTrait(marked, trait);
  const unit = marked.dataset.unit && snap().units[marked.dataset.unit];
  if (unit) return drawUnit(marked, unit);
  drawTip(marked, [marked.dataset.tip]);
}
export function startHover() {
  // A touch sends these two before its click, so on a phone the card would open under the finger and take the click.
  const point = (event) => onPhone() || showTip(event.target);
  document.addEventListener("mouseover", point);
  document.addEventListener("focusin", point);
  document.addEventListener("focusout", () => showTip(null));
  document.addEventListener("scroll", (event) => event.target !== tip && showTip(null), true);
  // A phone has no pointer to rest on a thing, so a tap shows its card, unless the tap
  // took the thing off the screen. A tap elsewhere closes it.
  document.addEventListener("click", (event) => onPhone() && showTip(event.target.checkVisibility() ? event.target : null));
  document.documentElement.addEventListener("mouseleave", () => showTip(null));
}
