// Starts the page: each part of it first, then the open tab.

import { activeTraits, CORNER_IN, freeHexFor, HEXES, miniBoardHtml } from "js/boards.js";
import { startCategories } from "js/categories.js";
import { SORTS, startCompList } from "js/comp-list.js";
import { startCompName } from "js/comp-name.js";
import { startCompPage } from "js/comp-page.js";
import { EARLY_STAGES, ownEarly, startEarlyBoards } from "js/early-boards.js";
import { edits, loadEdits, nameOf, putEdit, putEdits } from "js/edits.js";
import { ADJ_TIP, adjusted, deltaCell, hoursAgo, windowText } from "js/figures.js";
import { renderFilters, startFilterBox } from "js/filter-box.js";
import { showTip, startHover, tintedHtml } from "js/hover.js";
import { el, esc, pct, tipOf } from "js/html.js";
import { fitWidth, MAXIMIZE, startLayout } from "js/layout.js";
import {
  augmentOf, builtBy, compOf, hasTeamCodes, holdersOf, itemHolders, itemName, openedComp, rosterUnits,
  traitName, unitOf,
} from "js/lookups.js";
import { startNotes } from "js/notes.js";
import { moveUnit, placesOf, startPositions } from "js/positions.js";
import { section, startSections } from "js/sections.js";
import { snap, SNAPSHOTS, state } from "js/state.js";
import { copyText, TEAM_PLACES, teamCodeOf } from "js/team.js";
import { itemIcon, traitCard, unitTile, unitTip } from "js/tiles.js";
import { render, setView, startViews, VIEW } from "js/views.js";

const STAT_HOLDERS = 4;

// No match says which augments a board took, so the page derives nothing about them. It lists
// the set's augments from the static data, and the reader says which ones a comp wants: a comp's
// edit holds their ids in its `augments` field, in the order they were added.
export const TIER_NAMES = { 1: "Silver", 2: "Gold", 3: "Prismatic" };
// A game offers augments at three picks. The data marks which of them offer an augment.
export const STAGE_NAMES = { 1: "2-1", 2: "3-2", 3: "4-2" };
Object.assign(state, { augmentFilters: [], augmentFilter: "", augmentTier: null, augmentStage: null, augment: null });
let augmentSaves = Promise.resolve();
const ownAugments = (comp) => ((edits && edits[comp.id] && edits[comp.id].augments) || "").split(",").filter(augmentOf);
// A comp's augments: the reader's own, or else the ones of the guide the build found for it.
export const augmentsOf = (comp) => (ownAugments(comp).length ? ownAugments(comp) : ((comp.guide && comp.guide.augments) || []).filter(augmentOf));
// Drops the reader's own augments for a comp, so the guide's show again.
function useGuideAugments(comp) {
  edits[comp.id] = { ...edits[comp.id], augments: "" };
  render();
  augmentSaves = augmentSaves.then(() => putEdit(comp.id, "augments", "")).catch(loadEdits);
  return augmentSaves;
}
// The page's own copy changes at once, and the request follows, each after the one before it: a second click made before the
// server answers the first then builds on the first, and does not undo it. A request the server
// refuses is followed by a fresh read of what it holds.
function setAugment(comp, id, member) {
  const kept = augmentsOf(comp).filter((other) => other !== id);
  const augments = (member ? [...kept, id] : kept).join(",");
  edits[comp.id] = { ...edits[comp.id], augments };
  render();
  if (state.picker) drawPicker();
  augmentSaves = augmentSaves.then(() => putEdit(comp.id, "augments", augments)).catch(loadEdits);
  return augmentSaves;
}
// Whether an augment is of the tier and the pick asked for and holds every phrase in its name,
// its text, its tier or a trait it is tied to. An augment the data marks no pick for passes only
// when no pick is asked for.
function augmentMatches(id, { tier, stage, phrases }) {
  const augment = augmentOf(id);
  if (tier !== null && augment.tier !== tier) return false;
  if (stage !== null && !augment.stages.includes(stage)) return false;
  const words = [augment.name, augment.desc, TIER_NAMES[augment.tier] || "", ...augment.traits.map(traitName)].join(" ").toLowerCase();
  return phrases.every((phrase) => words.includes(phrase));
}
// The tier buttons and the pick buttons, for the tab's list and for the picker.
function augmentButtons(tier, stage) {
  const row = (attribute, names, on, all) =>
    [[null, all], ...Object.entries(names).map(([value, name]) => [Number(value), name])]
      .map(([value, name]) => `<button ${attribute}="${value === null ? "" : value}" class="${value === on ? "on" : ""}">${name}</button>`)
      .join("");
  return `<div class="stat-kinds">${row("data-augment-tier", TIER_NAMES, tier, "All tiers")}</div>
    <div class="stat-kinds" ${tipOf("The pick that offers an augment: the first at stage 2-1, the second at 3-2, the third at 4-2.", "Read from marks in the game's data whose names are hidden, so treat it as likely, not certain.")}>${row("data-augment-stage", STAGE_NAMES, stage, "Any stage")}</div>`;
}

function augmentIcon(id) {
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
    edits && comp.guide && ownAugments(comp).length
      ? `<button class="pick-augments" data-guide-augments="${comp.id}" ${tipOf("These are your own augments for this comp.", "Click to drop them and show the guide's.")}>Use the guide's</button>`
      : "";
  return `<div class="augment-row">${chips.join("")}${add}${back}</div>`;
}
export const AUGMENTS_INFO = "The augments for this comp. No match records augments, so they come from TFT Academy's guide for the comp, where it has one, until you choose your own.\nThe guide's advice is in the comp's notes.\nThe button opens every augment with its picture: click one to put it on the comp, and again to take it off. An augment's × takes it off too.";

function startAugments() {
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
function askedOf(target) {
  const button = target.closest("[data-augment-tier], [data-augment-stage]");
  if (!button) return null;
  const [[attribute, value]] = Object.entries(button.dataset);
  return { [attribute === "augmentTier" ? "tier" : "stage"]: value === "" ? null : Number(value) };
}

state.picker = null;
// The picker: every augment as a picture with its name, over the page. A click puts an augment on
// the comp or takes it off, and the comp's page behind follows. The search box, the tier buttons
// and the pick buttons narrow the pictures.
function openPicker(compId) {
  state.picker = { comp: compId, search: "", tier: null, stage: null };
  const box = document.body.appendChild(Object.assign(document.createElement("div"), { id: "picker" }));
  box.innerHTML = `<div class="picker-box"><div class="picker-top"><input id="picker-search" type="search" placeholder="Search for an augment…" autocomplete="off"><button id="picker-close">Close</button></div>
    <div id="picker-buttons"></div><div id="picker-chosen"></div><div id="picker-grid"></div></div>`;
  drawPicker();
  box.querySelector("#picker-search").focus();
}
function closePicker() {
  state.picker = null;
  document.getElementById("picker")?.remove();
  showTip(null);
}
function drawPicker() {
  const { comp: compId, search, tier, stage } = state.picker;
  const comp = compOf(compId);
  if (!comp) return closePicker();
  const mine = augmentsOf(comp);
  const phrases = search.toLowerCase().split(/\s+/).filter(Boolean);
  const tile = (id) => `<button class="picker-tile ${mine.includes(id) ? "on" : ""}" data-picker-toggle="${esc(id)}">${augmentIcon(id)}<span>${esc(augmentOf(id).name)}</span></button>`;
  const shown = Object.keys(snap().augments || {}).filter((id) => augmentMatches(id, { tier, stage, phrases }));
  document.getElementById("picker-buttons").innerHTML = augmentButtons(tier, stage);
  document.getElementById("picker-chosen").innerHTML = `<p class="note">${esc(nameOf(comp))}: ${mine.length} augment${mine.length === 1 ? "" : "s"}</p><div class="picker-tiles">${mine.map(tile).join("") || `<span class="note">Click an augment below to put it on this comp.</span>`}</div>`;
  document.getElementById("picker-grid").innerHTML = `<div class="picker-tiles">${shown.map(tile).join("") || `<span class="note">No augment passes the search and the buttons.</span>`}</div>`;
}

function startAugmentPicker() {
  document.addEventListener("click", (event) => {
    const picking = event.target.closest("[data-pick-augments]");
    const toggle = event.target.closest("[data-picker-toggle]");
    const asked = event.target.closest("#picker") && askedOf(event.target);
    if (event.target.id === "picker" || event.target.id === "picker-close") closePicker();
    else if (toggle) {
      const comp = compOf(state.picker.comp);
      setAugment(comp, toggle.dataset.pickerToggle, !augmentsOf(comp).includes(toggle.dataset.pickerToggle));
    } else if (picking) openPicker(picking.dataset.pickAugments);
    else if (asked) {
      Object.assign(state.picker, asked);
      drawPicker();
    }
  });
  document.addEventListener("input", (event) => {
    if (event.target.id !== "picker-search") return;
    state.picker.search = event.target.value;
    drawPicker();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.picker) closePicker();
  });
}

const augmentPhrases = () => [...state.augmentFilters, state.augmentFilter].map((phrase) => phrase.trim().toLowerCase()).filter(Boolean);
const augmentPasses = (id) => augmentMatches(id, { tier: state.augmentTier, stage: state.augmentStage, phrases: augmentPhrases() });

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
        ${count ? `<span class="augment-count">${count} comp${count === 1 ? "" : "s"}</span>` : ""}<span class="augment-tier tier${augment.tier || 0}">${TIER_NAMES[augment.tier] || ""}</span></li>`;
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
    ? `<input class="add-augment-comp" data-augment-for="${esc(id)}" list="known-comps" maxlength="60" placeholder="add to a comp" ${tipOf("Type a comp's name and press Enter to put this augment on it.")}>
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
  const facts = [TIER_NAMES[augment.tier] || "tier not stated", augment.stages.length ? `offered at ${augment.stages.map((stage) => STAGE_NAMES[stage]).join(", ")}` : "", ...augment.traits.map(traitName)].filter(Boolean).join(" · ");
  el("detail").innerHTML = `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>${augmentIcon(id)}${esc(augment.name)}</h1></div><p class="stats">${esc(facts)}</p></header>
    ${section("What it does", `<div class="augment-text">${tintedHtml(augment.desc || "The data has no text for this augment.")}</div>`)}
    ${section("Comps", `<div class="augment-row">${chips}${add}</div>`, { info: "The comps you recommend this augment for.\nNo match records augments, so the page derives none: the list is yours." })}
    ${offers ? section("Trait comps", `<div class="augment-row">${offers}</div>`, { info: "Comps that field a trait the data ties this augment to, the most played first." }) : ""}
  </div>`;
  fitWidth();
}

function startAugmentsTab() {
  el("augments").addEventListener("click", (event) => {
    const asked = askedOf(event.target);
    const pick = event.target.closest("[data-augment-pick]");
    if (asked) Object.assign(state, "tier" in asked ? { augmentTier: asked.tier } : { augmentStage: asked.stage });
    else if (pick) state.augment = pick.dataset.augmentPick;
    else return;
    renderAugments();
  });
  // An augment's name on a comp's page opens it, with no filter that would leave it out.
  el("detail").addEventListener("click", (event) => {
    const open = event.target.closest("[data-augment-open]");
    if (!open) return;
    Object.assign(state, { augment: open.dataset.augmentOpen, augmentFilters: [], augmentFilter: "", augmentTier: null, augmentStage: null });
    setView("augments");
  });
  el("detail").addEventListener("keydown", (event) => {
    const box = event.target;
    if (event.key !== "Enter" || !box.classList.contains("add-augment-comp")) return;
    const comp = snap().comps.find((candidate) => nameOf(candidate).toLowerCase() === box.value.trim().toLowerCase());
    if (comp) setAugment(comp, box.dataset.augmentFor, true);
  });
}

Object.assign(state, { exploreFilters: [], exploreFilter: "", exploreSort: "play", exploreAscending: false, exploreHolder: true, exploreKind: "craftable" });
// Each board file by its path: its boards, "loading" or "failed". The page loads the file when a tab
// that reads it first opens: a line a board, as `explorer.py` writes them.
const explored = new Map();
// A row needs this many boards and this share of the boards that pass, so one board does not
// read as a 1.00 average.
const EXPLORE_BOARDS = 20;
const EXPLORE_SHARE = 0.005;
const EXPLORE_ROWS = 40;

// The traits a board has active, as trait → the breakpoint its count reaches. An emblem counts on
// a unit that lacks its trait.
function boardTraits(units) {
  const s = snap();
  const counts = new Map();
  const seen = new Set();
  for (const unit of units) {
    const own = s.units[unit.id].traits;
    if (!seen.has(unit.id)) for (const trait of own) counts.set(trait, (counts.get(trait) || 0) + 1);
    seen.add(unit.id);
    for (const item of unit.items) {
      const trait = s.items[item].emblem_of;
      if (trait && !own.includes(trait)) counts.set(trait, (counts.get(trait) || 0) + 1);
    }
  }
  const active = new Map();
  for (const [trait, count] of counts) {
    const reached = ((s.traits[trait] || {}).breakpoints || []).filter((at) => at <= count).pop();
    if (reached) active.set(trait, reached);
  }
  return active;
}

function decodeBoards(doc) {
  const s = snap();
  const symbols = new Map([...doc.alphabet].map((symbol, number) => [symbol, number]));
  const two = (line, at) => symbols.get(line[at]) * symbols.size + symbols.get(line[at + 1]);
  const boards = doc.boards
    .split("\n")
    .filter(Boolean)
    .map((line) => {
      const units = [];
      for (let at = 2; at < line.length; ) {
        const code = symbols.get(line[at + 2]);
        const held = code % 4;
        const id = doc.units[two(line, at)];
        const items = [];
        for (let n = 0; n < held; n += 1) {
          const item = doc.items[two(line, at + 3 + 2 * n)];
          if (s.items[item]) items.push(s.items[item].radiant_of && s.items[s.items[item].radiant_of] ? s.items[item].radiant_of : item);
        }
        if (s.units[id]) units.push({ id, stars: Math.floor(code / 4), items });
        at += 3 + 2 * held;
      }
      return { placement: Number(line[0]), level: symbols.get(line[1]), units, traits: boardTraits(units) };
    });
  const levels = new Map();
  for (const board of boards) {
    const [count, sum] = levels.get(board.level) || [0, 0];
    levels.set(board.level, [count + 1, sum + board.placement]);
  }
  boards.overall = boards.reduce((sum, board) => sum + board.placement, 0) / (boards.length || 1);
  for (const board of boards) board.apart = board.placement - levels.get(board.level)[1] / levels.get(board.level)[0];
  return boards;
}

function loadExplorer() {
  const path = snap().explorer;
  if (!path || explored.has(path)) return;
  explored.set(path, "loading");
  fetch(path)
    .then((reply) => (reply.ok ? reply.json() : Promise.reject(new Error(`the server answered ${reply.status}`))))
    .then((doc) => explored.set(path, decodeBoards(doc)))
    .catch(() => explored.set(path, "failed"))
    .then(() => (state.view === "planner" ? renderPlanner() : ["explorer", "items"].includes(state.view) && render()));
}

// The thing a name names: the one whose name is the text, or starts with it, or holds it, the
// shortest name first.
function named(table, text, nameOf_) {
  const found = Object.keys(table)
    .map((id) => [id, nameOf_(id).toLowerCase()])
    .filter(([, name]) => name.includes(text))
    .sort((a, b) => Number(b[1] === text) - Number(a[1] === text) || Number(b[1].startsWith(text)) - Number(a[1].startsWith(text)) || a[1].length - b[1].length);
  return found.length ? found[0][0] : null;
}
// A unit as a filter names it: its name, with a star level before or after it or none.
const STARRED = /^(?:(\d)\s*(?:\*|★|-?\s*stars?)\s+(.+)|(.+?)\s+(\d)\s*(?:\*|★|-?\s*stars?))$/;
function namedUnit(text) {
  const starred = text.match(STARRED);
  const unit = named(explorableUnits(), (starred ? starred[2] || starred[3] : text).trim(), (id) => unitOf(id).name);
  return unit ? { unit, stars: starred ? Number(starred[1] || starred[4]) : null } : null;
}
const starsPass = (unit, condition) => unit.id === condition.unit && (!condition.stars || unit.stars === condition.stars);
const explorableUnits = () => Object.fromEntries(Object.entries(snap().units).filter(([, unit]) => unit.traits.length));
// A filter, or null when it names nothing. A filter is one of:
//   a unit's name          boards that field the unit
//   an item's name         boards where a unit holds the item
//   a trait's name         boards where the trait reaches a breakpoint; "4 elderwood" asks for 4
//   "level 8"              boards at that level
//   "unit: item"           boards where that unit holds that item
//   "3 star unit"          boards that field the unit at that star level; "unit 3*" too, and
//                          "3 star unit: item" for the unit at that level holding the item
export function exploreCondition(phrase) {
  const s = snap();
  const text = phrase.toLowerCase().trim();
  if (!text) return null;
  const level = text.match(/^(?:level|lvl)\s*(\d+)$/);
  if (level) return { kind: "level", level: Number(level[1]) };
  if (text.includes(":")) {
    const [unitText, itemText] = text.split(":").map((part) => part.trim());
    const unit = namedUnit(unitText);
    const item = itemText && named(s.items, itemText, itemName);
    return unit && item ? { kind: "holds", ...unit, item } : null;
  }
  if (STARRED.test(text)) {
    const unit = namedUnit(text);
    return unit ? { kind: "unit", ...unit } : null;
  }
  const counted = text.match(/^(\d+)\s+(.+)$/);
  if (counted) {
    const trait = named(s.traits, counted[2], traitName);
    return trait ? { kind: "trait", trait, at: Number(counted[1]) } : null;
  }
  const unit = namedUnit(text);
  if (unit) return { kind: "unit", ...unit };
  const item = named(s.items, text, itemName);
  if (item) return { kind: "item", item };
  const trait = named(s.traits, text, traitName);
  return trait ? { kind: "trait", trait, at: 1 } : null;
}
function boardPasses(board, condition) {
  if (condition.kind === "level") return board.level === condition.level;
  if (condition.kind === "unit") return board.units.some((unit) => starsPass(unit, condition));
  if (condition.kind === "item") return board.units.some((unit) => unit.items.includes(condition.item));
  if (condition.kind === "holds") return board.units.some((unit) => starsPass(unit, condition) && unit.items.includes(condition.item));
  return (board.traits.get(condition.trait) || 0) >= condition.at;
}

// How many boards hold each thing and how they place, as key → [boards, placements summed, top 4s, wins].
function tally(counts, key, board) {
  const row = counts.get(key) || [0, 0, 0, 0, 0];
  row[0] += 1;
  row[4] += board.apart;
  row[1] += board.placement;
  row[2] += Number(board.placement <= 4);
  row[3] += Number(board.placement === 1);
  counts.set(key, row);
}
// `holder` limits the items to the ones that unit holds, and `starred` is the unit whose star
// levels are counted.
function exploreStats(boards, holder, starred) {
  const levels = new Map();
  const all = new Map();
  const units = new Map();
  const items = new Map();
  const traits = new Map();
  for (const board of boards) {
    tally(all, "all", board);
    for (const id of new Set(board.units.map((unit) => unit.id))) tally(units, id, board);
    const held = new Set(board.units.filter((unit) => !holder || unit.id === holder).flatMap((unit) => unit.items));
    for (const item of held) tally(items, item, board);
    for (const [trait, at] of board.traits) tally(traits, `${at} ${trait}`, board);
    for (const stars of new Set(board.units.filter((unit) => unit.id === starred).map((unit) => unit.stars))) tally(levels, stars, board);
  }
  return { all: all.get("all") || [0, 0, 0, 0, 0], units, items, traits, levels };
}

const EXPLORE_COLUMNS = [
  ["play", "Play", (a, b) => b[1][0] - a[1][0]],
  ["avg", "Avg", (a, b) => a[1][1] / a[1][0] - b[1][1] / b[1][0]],
  // A row holds how far its boards place from the boards of their levels, which orders the adjusted averages.
  ["adj", "Adj", (a, b) => a[1][4] / a[1][0] - b[1][4] / b[1][0]],
  // The delta is the average less one number for the whole table, so it sorts as the average does.
  ["delta", "Delta", (a, b) => a[1][1] / a[1][0] - b[1][1] / b[1][0]],
  ["top4", "Top 4", (a, b) => b[1][2] / b[1][0] - a[1][2] / a[1][0]],
  ["win", "Win", (a, b) => b[1][3] / b[1][0] - a[1][3] / a[1][0]],
];
// One table of the explorer. `show` gives a row's picture and name, and `ask` the filter a click adds.
function exploreTable(title, counts, total, show, ask) {
  const overall = total[1] / total[0];
  // An adjusted average is a distance from the boards of the same level, shown from the average of every board.
  const base = explored.get(snap().explorer).overall;
  const floor = Math.max(EXPLORE_BOARDS, EXPLORE_SHARE * total[0]);
  const order = EXPLORE_COLUMNS.find(([key]) => key === state.exploreSort)[2];
  const rows = [...counts]
    .filter(([, row]) => row[0] >= floor)
    .sort((a, b) => (state.exploreAscending ? -1 : 1) * order(a, b))
    .slice(0, EXPLORE_ROWS)
    .map(([key, row]) => {
      const avg = row[1] / row[0];
      const apart = avg - overall;
      return `<tr data-explore="${esc(ask(key))}" ${tipOf(`On ${row[0].toLocaleString()} of these ${total[0].toLocaleString()} boards.`, "Click to add it to the filters.")}>
        <td><span class="explore-name">${show(key)}</span></td>
        <td>${pct(row[0] / total[0])}</td>
        <td>${avg.toFixed(2)}</td><td class="adj">${(base + row[4] / row[0]).toFixed(2)}</td>${deltaCell(apart)}
        <td>${pct(row[2] / row[0])}</td><td>${pct(row[3] / row[0])}</td></tr>`;
    });
  const head = EXPLORE_COLUMNS.map(([key, label]) => {
    const arrow = key === state.exploreSort ? `<span class="arrow">${state.exploreAscending ? "▲" : "▼"}</span>` : "";
    const tip = key === "delta" ? tipOf("The average placement less that of all these boards.") : key === "adj" ? tipOf(ADJ_TIP) : "";
    return `<th class="${key === "adj" ? "adj" : ""} ${key === state.exploreSort ? "sorted" : ""}" ${tip}><button data-explore-sort="${key}">${label}${arrow}</button></th>`;
  }).join("");
  return `<table class="explore-table"><caption>${title}</caption><thead><tr><th></th>${head}</tr></thead>
    <tbody>${rows.join("") || `<tr><td colspan="7" class="note">Nothing is on ${Math.ceil(floor)} of these boards.</td></tr>`}</tbody></table>`;
}

export function renderExplorer() {
  showTip(null);
  loadExplorer();
  const s = snap();
  const boards = explored.get(s.explorer);
  const help = "Type a filter in the box and press Enter. A filter is one of:\na unit: sivir\nan item: infinity edge\na trait, with a count if you want one: elderwood, 4 elderwood\na level: level 8\na unit at a star level: 3 star sivir\na unit that holds an item: sivir: infinity edge\nEvery filter has to pass. A click on a row adds it as a filter, and a click on a column sorts by it.";
  const shell = (body) => `<div id="sheet"><header><h1>${MAXIMIZE} Explorer <span class="info" tabindex="0" ${tipOf(help)}>i</span></h1></header>${body}</div>`;
  if (!Array.isArray(boards)) {
    const why = !s.explorer
      ? "This page was built without its boards."
      : boards === "failed"
        ? "The boards did not load. A page opened from a file cannot load them: the explorer needs the page's server."
        : "Loading the boards…";
    el("explore").innerHTML = "";
    el("detail").innerHTML = shell(`<p class="empty">${why}</p>`);
    return;
  }
  const conditions = [...state.exploreFilters, state.exploreFilter].map(exploreCondition).filter(Boolean);
  const passing = boards.filter((board) => conditions.every((condition) => boardPasses(board, condition)));
  // With one unit in the filters, the items table can list what that unit holds.
  const one = [...new Set(conditions.filter((condition) => condition.kind === "unit" || condition.kind === "holds").map((condition) => condition.unit))];
  const holder = one.length === 1 && state.exploreHolder ? one[0] : null;
  const { all, units, items, traits, levels } = exploreStats(passing, holder, one.length === 1 ? one[0] : null);
  // A unit the filters name is on every board that passes, so its row would say nothing.
  for (const id of one) units.delete(id);
  const whose = one.length === 1
    ? `<label class="switch" ${tipOf("On: only the items that unit holds. Off: the items any unit on the board holds.")}><input id="explore-holder" type="checkbox" ${state.exploreHolder ? "checked" : ""}><i></i>Items on ${esc(unitOf(one[0]).name)} only</label>`
    : "";
  const traitOf = (key) => key.slice(key.indexOf(" ") + 1);
  // The two long tables fill the page. The short ones go under the figures in the list pane,
  // which is otherwise empty below them.
  const short = `${one.length === 1 ? exploreTable(`${esc(unitOf(one[0]).name)} by stars`, levels, all, (stars) => `${unitTile(one[0], "s")}${"★".repeat(stars)}`, (stars) => `${stars} star ${unitOf(one[0]).name}`) : ""}
    ${exploreTable("Traits", traits, all, (key) => ((s.traits[traitOf(key)] || {}).icon ? `<img src="${esc(s.traits[traitOf(key)].icon)}" alt="" ${traitCard(traitOf(key), { count: parseInt(key, 10) })}>${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}` : `${parseInt(key, 10)} ${esc(traitName(traitOf(key)))}`), (key) => `${parseInt(key, 10)} ${traitName(traitOf(key))}`)}`;
  el("explore").innerHTML = all[0]
    ? `<p class="big">${all[0].toLocaleString()} boards</p>
       <p class="note">of ${boards.length.toLocaleString()} in ${esc(s.label)}: ${pct(all[0] / boards.length)}</p>
       <dl><dt>Average placement</dt><dd>${(all[1] / all[0]).toFixed(2)}</dd><dt>Top 4</dt><dd>${pct(all[2] / all[0])}</dd><dt>Win</dt><dd>${pct(all[3] / all[0])}</dd></dl>${whose}${short}`
    : `<p class="big">No board</p><p class="note">No board of ${boards.length.toLocaleString()} passes every filter.</p>`;
  // The kind buttons of the Items tab's stats. An item too rare for a row there is under "Other".
  const kindOf = new Map((s.item_stats || []).map((stat) => [stat.item, stat.kind]));
  const ofKind = new Map([...items].filter(([item]) => state.exploreKind === null || (kindOf.get(item) || "other") === state.exploreKind));
  const kindButtons = `<span class="stat-kinds">${KINDS.map(([kind, label]) => `<button data-explore-kind="${kind || ""}" class="${kind === state.exploreKind ? "on" : ""}">${label}</button>`).join("")}</span>`;
  const tables = all[0]
    ? `<div class="explore-tables">
        ${exploreTable("Units", units, all, (id) => `${unitTile(id, "s")}<span class="row-name">${esc(unitOf(id).name)}</span>`, (id) => unitOf(id).name)}
        ${exploreTable(`${holder ? `Items on ${esc(unitOf(holder).name)}` : "Items"}${kindButtons}`, ofKind, all, (item) => `${itemIcon(item)}<span class="row-name">${itemName(item)}</span>`, (item) => (holder ? `${unitOf(holder).name}: ${itemName(item)}` : itemName(item)))}
      </div>`
    : `<p class="empty">Remove a filter to see boards.</p>`;
  el("detail").innerHTML = shell(tables);
  fitWidth();
}

// The filter box belongs to the view: the comps view filters its comps, and the items view
// filters the units of the item groups. Each keeps its own filters and its own typed text.
Object.assign(state, { groupFilters: [], groupFilter: "" });
// A unit passes a filter that is part of its name, of one of its traits' names or of its cost:
// "4", "4 cost" and "cost 4" all list the 4-cost units.
function unitPasses(id, phrase) {
  const unit = unitOf(id);
  const asked = phrase.toLowerCase().replace("-", " ").trim();
  if (/^\d+$/.test(asked)) return unit.cost === Number(asked);
  return [unit.name, `${unit.cost} cost`, `cost ${unit.cost}`, ...unit.traits.map(traitName)].some((name) => name.toLowerCase().includes(asked));
}
const groupPhrases = () => [...state.groupFilters, state.groupFilter].filter((phrase) => phrase.trim());

// A comp counts toward a slam when its boards place well enough to copy.
const isStrong = (comp) => comp.tier !== "C";

// The number on a grid item can be hidden; the browser keeps the choice.
const SLAM_COUNTS = "tft-assistant.hide-slam-counts";
state.slamCounts = !localStorage.getItem(SLAM_COUNTS);
// The grid has a row and a column for each component, and the item two components build stands
// where they cross. The number on an item is how many strong comps build it. An item a third of
// them build is marked safe: it fits whichever of them the game turns into.
function slamGridHtml() {
  const s = snap();
  const strong = s.comps.filter(isStrong).sort(SORTS.play);
  const users = new Map();
  for (const comp of strong) {
    for (const [item, holder] of builtBy(comp)) users.set(item, [...(users.get(item) || []), [comp, holder]]);
  }
  const made = new Map(Object.entries(s.recipes || {}).map(([item, parts]) => [[...parts].sort().join("+"), item]));
  const components = s.components || [];
  const cell = (first, second) => {
    const item = made.get([first, second].sort().join("+"));
    const lit = first === state.component || second === state.component ? "lit" : "";
    if (!item) return `<td class="${lit}"></td>`;
    const built = users.get(item) || [];
    const tone = built.length >= strong.length / 3 ? "safe" : built.length ? "" : "unused";
    return `<td class="slam ${tone} ${lit} ${state.items.includes(item) ? "picked" : ""}" data-slam="${esc(item)}">${itemIcon(item)}<b>${built.length || ""}</b></td>`;
  };
  const part = (id) =>
    `<th class="${id === state.component ? "lit" : ""}" data-component="${esc(id)}">${itemIcon(id, { note: "Click to light up its row and column." })}</th>`;
  const head = `<tr><th></th>${components.map(part).join("")}</tr>`;
  const rows = components.map((row, at) => {
    const blank = (column) => `<td class="${row === state.component || column === state.component ? "lit" : ""}"></td>`;
    return `<tr>${part(row)}${components.map((column, across) => (across < at ? blank(column) : cell(row, column))).join("")}</tr>`;
  });
  const counts = `<div class="recipes-head"><h3 class="stats-title first">Recipes <span class="info" tabindex="0" ${tipOf("Each item at the crossing of the two components that make it.\nAn item a strong comp builds is outlined, and one none builds is dimmed. Click an item to list the units that hold it, and a component to see what it goes into.")}>i</span></h3><label class="switch slam-switch" ${tipOf("The number on an item is how many strong comps build it.")}><input id="slam-counts" type="checkbox" ${state.slamCounts ? "checked" : ""}><i></i>Numbers on the items</label></div>`;
  return `${counts}<table class="slams ${state.slamCounts ? "" : "no-counts"}">${head}${rows.join("")}</table>`;
}

const PICKED_ITEMS = 2;
state.items = [];
// A radiant item is picked as its base: the groups count a radiant item as the item it upgrades.
function pickItem(asked) {
  const item = (snap().items[asked] || {}).radiant_of || asked;
  const kept = state.items.filter((other) => other !== item);
  state.items = kept.length < state.items.length ? kept : [...kept, item].slice(-PICKED_ITEMS);
}
// With two items picked: the boards that hold both, as the pairs of units that hold them. One
// unit can hold both, or two units one each, and then both are shown. A pair is counted once a
// board, whichever of its units' copies it is. The boards are the explorer's file, so this is
// null where they cannot be had, and the caller lists the units that hold either item.
const PAIR_BOARDS = 10;
const PAIR_SHARE = 0.01;
const PAIRS_SHOWN = 40;
Object.assign(state, { pairSort: "play", pairAscending: false });
function bothItemsHtml([first, second], phrases) {
  loadExplorer();
  const boards = explored.get(snap().explorer);
  if (boards === "loading") return `<p class="empty">Loading the boards…</p>`;
  if (!Array.isArray(boards)) return null;
  const pairs = new Map();
  let holding = 0;
  let placed = 0;
  for (const board of boards) {
    const firsts = [...new Set(board.units.filter((unit) => unit.items.includes(first)).map((unit) => unit.id))];
    const seconds = [...new Set(board.units.filter((unit) => unit.items.includes(second)).map((unit) => unit.id))];
    if (!firsts.length || !seconds.length) continue;
    holding += 1;
    placed += board.placement;
    for (const a of firsts) for (const b of seconds) tally(pairs, `${a}|${b}`, board);
  }
  if (!holding) return `<p class="empty">No board holds both items.</p>`;
  const floor = Math.max(PAIR_BOARDS, PAIR_SHARE * holding);
  const holder = (id, items) => `<span class="pair-unit to-filter" data-filter="${esc(unitOf(id).name)}" ${tipOf("Click to list the comps that field it.")}>${unitTile(id, "s")}<span class="pair-name row-name">${esc(unitOf(id).name)}</span><span class="pair-items">${items.map((item) => itemIcon(item)).join("")}</span></span>`;
  const overall = placed / holding;
  const order = EXPLORE_COLUMNS.find(([key]) => key === state.pairSort)[2];
  const rows = [...pairs]
    .map(([key, row]) => [key.split("|"), row])
    .filter(([units, row]) => row[0] >= floor && phrases.every((phrase) => units.some((id) => unitPasses(id, phrase))))
    .sort((a, b) => (state.pairAscending ? -1 : 1) * order(a, b))
    .slice(0, PAIRS_SHOWN)
    .map(([[a, b], row]) => {
      const units = a === b ? holder(a, [first, second]) : `${holder(a, [first])}<span class="joint">+</span>${holder(b, [second])}`;
      const avg = row[1] / row[0];
      const apart = avg - overall;
      return `<tr ${tipOf(`${row[0].toLocaleString()} of the ${holding.toLocaleString()} boards that hold both items.`)}>
        <td><span class="pair-holders">${units}</span></td>
        <td>${pct(row[0] / holding)}</td><td>${avg.toFixed(2)}</td>
        ${deltaCell(apart)}
        <td>${pct(row[2] / row[0])}</td><td>${pct(row[3] / row[0])}</td><td class="note">${row[0].toLocaleString()}</td></tr>`;
    });
  const head = EXPLORE_COLUMNS.map(([key, label]) => {
    const arrow = key === state.pairSort ? `<span class="arrow">${state.pairAscending ? "▲" : "▼"}</span>` : "";
    const tip = key === "delta" ? tipOf("The average placement less that of all the boards with both items.") : "";
    return `<th class="${key === state.pairSort ? "sorted" : ""}" ${tip}><button data-pair-sort="${key}">${label}${arrow}</button></th>`;
  }).join("");
  const summary = `<p class="note">${holding.toLocaleString()} boards hold both · ${overall.toFixed(2)} avg</p>`;
  const none = `<tr><td colspan="7" class="note">No pair of holders is on ${Math.ceil(floor)} of them${phrases.length ? " and passes the filters" : ""}.</td></tr>`;
  return `${summary}<table class="explore-table pair-table"><thead><tr><th>Holders</th>${head}<th>Boards</th></tr></thead><tbody>${rows.join("") || none}</tbody></table>`;
}

// Each group lists the items its units build and its units, the best placed first. A unit that
// is a comp's main carry is outlined. A click on a unit or an item goes to the comps tab with
// its name as the filter.
//
// With an item picked, a group lists only the units that hold it on a tenth of their itemised
// boards or more, or a hundredth for an emblem or an artifact: the floors the snapshot keeps an
// item at. A tank leaves when a
// carry's item is picked. The units that stay are drawn as cards, with how often each holds
// the item and how it places with it. With two picked, `bothItemsHtml` takes over.
function itemGroupsHtml() {
  const s = snap();
  const carried = new Map();
  for (const comp of [...s.comps].sort(SORTS.play)) {
    if (comp.carries[0] && !carried.has(comp.carries[0])) carried.set(comp.carries[0], comp);
  }
  const named = (id) => (s.items[id] || { name: id }).name;
  const picked = state.items;
  const heldBy = (group, id) => (group.held || {})[id];
  // What a unit holds of the picked items, as [item, share of its boards, placement with it].
  const matches = (group, id) => picked.map((item) => [item, ...((heldBy(group, id) || { items: {} }).items[item] || [])]).filter((match) => match.length > 1);
  const shares = (group, id) => matches(group, id).reduce((sum, match) => sum + match[1], 0);
  const artifacts = new Set((s.item_stats || []).filter((stat) => stat.kind === "artifact").map((stat) => stat.item));
  const isRare = (item) => Boolean((s.items[item] || {}).emblem_of) || artifacts.has(item);
  // What the picked items do to a unit's placement: its placement with the item less its own average.
  const gain = (group, id) => Math.min(...matches(group, id).map((match) => match[2] - heldBy(group, id).avg));
  const order = (group) => (a, b) => {
    // An emblem or an artifact is on few boards of any unit, so its holders run from the unit it
    // helps most. An item a player builds runs from the unit that holds it most.
    if (picked.length && picked.every(isRare)) return gain(group, a) - gain(group, b);
    if (picked.length) return matches(group, b).length - matches(group, a).length || shares(group, b) - shares(group, a);
    const avg = (id) => (heldBy(group, id) || { avg: 9 }).avg;
    return avg(a) - avg(b) || unitOf(a).cost - unitOf(b).cost;
  };
  const tile = (group) => (id) => {
    const held = heldBy(group, id);
    const comp = carried.get(id);
    const note = [
      held && `Average placement ${held.avg.toFixed(2)} over ${held.boards.toLocaleString()} boards where it ${(group.also || []).includes(id) ? "builds this group's way" : "holds items"}.`,
      comp && `Carries ${nameOf(comp)}.`,
      "Click to list the comps that field it.",
    ]
      .filter(Boolean)
      .join("\n");
    return `<span class="to-filter" data-filter="${esc(unitOf(id).name)}">${unitTile(id, "m", { note })}</span>`;
  };
  const card = (group) => (id) => {
    const held = heldBy(group, id);
    const comp = carried.get(id);
    const lines = matches(group, id)
      .map(([item, share, avg]) => {
        const apart = avg - held.avg;
        const tone = apart < -0.005 ? "better" : apart > 0.005 ? "worse" : "note";
        return `<span class="held-line" ${tipOf(`Holds ${named(item)} on ${pct(share)} of its itemised boards, and places ${avg.toFixed(2)} there: ${Math.abs(apart).toFixed(2)} ${apart < 0 ? "better" : "worse"} than its ${held.avg.toFixed(2)} over all of them.`)}>${itemIcon(item)}<b class="${tone}">${apart > 0 ? "+" : ""}${apart.toFixed(2)}</b><span class="note">${avg.toFixed(2)} on ${pct(share)}</span></span>`;
      })
      .join("");
    return `<div class="unit-card to-filter" data-filter="${esc(unitOf(id).name)}" ${tipOf("Click to list the comps that field it.")}>
      ${unitTile(id, "m")}
      <div class="card-lines">${lines}
        <span class="note">${held.avg.toFixed(2)} avg over ${held.boards.toLocaleString()}${comp ? ` · carries ${esc(nameOf(comp))}` : ""}</span></div>
    </div>`;
  };
  const phrases = groupPhrases();
  // A group's own units, then the units of another group that build its way on some of their boards.
  const listed = (group, units = [...group.units, ...(group.also || [])]) =>
    units.filter((id) => phrases.every((phrase) => unitPasses(id, phrase)) && (!picked.length || matches(group, id).length));
    const groups = [...s.item_groups]
    .filter((group) => listed(group).length)
    .map(
      (group) => `<div class="group ${picked.length ? "detailed" : ""}">
      <div class="group-head"><div class="group-items">${group.items
        .map((item) => `<span class="to-filter ${picked.includes(item) ? "picked" : ""}" data-filter="${esc(named(item))}">${itemIcon(item, { note: "Click to list the comps that build it." })}</span>`)
        .join("")}</div></div>
      <div class="group-units">${listed(group, group.units).sort(order(group)).map(picked.length ? card(group) : tile(group)).join("")}${
        listed(group, group.also || []).length
          ? `<span class="note also-label" ${tipOf("Units of another group that build this way on a fifth of their itemised boards or more.", "Each is counted here over those boards only.")}>also</span>${listed(group, group.also).sort(order(group)).map(picked.length ? card(group) : tile(group)).join("")}`
          : ""
      }</div>
    </div>`,
    );
  const info = "Units in one group build alike on real boards, so they can hold each other's items.\nA group lists the items its units hold most, then its units, the best placed first.\nClick one or two items in the grid or the table to list only the units that hold them, each with how often and how it places.\nA unit after \"also\" belongs to another group and builds this group's way on a fifth of its boards or more: Akali builds for attack damage or for ability power.";
  const names = picked.map((item) => `<b>${esc(named(item))}</b>`).join(" + ");
  const ordered = picked.length ? `<p class="stats">${names} <button id="clear-item" ${tipOf("List every unit again.")}>Clear</button></p>` : "";
  const both = picked.length === PICKED_ITEMS ? bothItemsHtml(picked, phrases) : null;
  if (both !== null) {
    return `<div id="sheet"><header><h1>${MAXIMIZE} Item groups <span class="info" tabindex="0" ${tipOf(info)}>i</span></h1>${ordered}</header>${both}</div>`;
  }
  const none = picked.length ? "No unit in an item group holds a picked item that often." : phrases.length ? "No unit in an item group passes the filters." : "No unit has enough itemised boards to group.";
  return `<div id="sheet"><header><h1>${MAXIMIZE} Item groups <span class="info" tabindex="0" ${tipOf(info)}>i</span></h1>${ordered}</header>
    ${groups.join("") || `<p class="empty">${none}</p>`}</div>`;
}

function startItemGroups() {
  el("detail").addEventListener("click", (event) => {
    if (state.view !== "items") return;
    const named = event.target.closest("[data-filter]");
    const pairSort = event.target.closest("[data-pair-sort]");
    if (event.target.closest("#clear-item")) {
      state.items = [];
      renderItems();
    } else if (pairSort) {
      state.pairAscending = pairSort.dataset.pairSort === state.pairSort && !state.pairAscending;
      state.pairSort = pairSort.dataset.pairSort;
      renderItems();
    } else if (named) {
      state.view = "comps";
      state.filters = [named.dataset.filter];
      el("filter").value = state.filter = "";
      localStorage.setItem(VIEW, "comps");
      renderFilters();
    }
  });
}

// How the boards that hold an item place, one row an item. A kind button lists one kind of item.
// "Craftable" holds no emblem: an emblem is under "Emblem" whether two components make it or a
// game hands it out, and a second row of buttons tells those apart.
const KINDS = [
  [null, "All"],
  ["craftable", "Craftable"],
  ["artifact", "Artifact"],
  ["emblem", "Emblem"],
  ["radiant", "Radiant"],
  ["other", "Other"],
];
const EMBLEM_KINDS = [
  [null, "All"],
  [true, "Craftable"],
  [false, "Uncraftable"],
];
// Each column's own order puts the best or the most first, as in the comp list.
const STAT_COLUMNS = [
  ["Item", "name", (a, b) => itemName(a.item).localeCompare(itemName(b.item))],
  ["Avg", "avg", (a, b) => a.avg_placement - b.avg_placement],
  ["Adj", "adj", (a, b) => a.avg_adjusted - b.avg_adjusted],
  ["Top 4", "top4", (a, b) => b.top4 - a.top4],
  ["Win", "win", (a, b) => b.win_rate - a.win_rate],
  ["Play", "play", (a, b) => b.share - a.share],
];
Object.assign(state, { statKind: "craftable", emblemCraft: null, statSort: "avg", statAscending: false, itemSearch: "" });
function itemStatsHtml() {
  const stats = snap().item_stats || [];
  if (!stats.length) return "";
  const button = (attribute, value, label, on) => `<button ${attribute}="${value === null ? "" : value}" class="${on ? "on" : ""}">${label}</button>`;
  const search = `<input id="item-search" type="search" placeholder="search items" autocomplete="off" value="${esc(state.itemSearch)}">`;
  const kinds = KINDS.map(([kind, label]) => button("data-kind", kind, label, kind === state.statKind)).join("") + search;
  const emblems =
    state.statKind === "emblem"
      ? `<div class="stat-kinds sub">${EMBLEM_KINDS.map(([craft, label]) => button("data-craft", craft, label, craft === state.emblemCraft)).join("")}</div>`
      : "";
  const order = STAT_COLUMNS.find(([, key]) => key === state.statSort)[2];
  const rows = stats
    .filter((stat) => state.statKind === null || stat.kind === state.statKind)
    .filter((stat) => state.statKind !== "emblem" || state.emblemCraft === null || stat.has_recipe === state.emblemCraft)
    .sort((a, b) => (state.statAscending ? -1 : 1) * order(a, b))
    .map(
      (stat) => `<tr data-slam="${esc(stat.item)}" data-name="${itemName(stat.item).toLowerCase()}" class="${state.items.includes(stat.item) ? "picked" : ""}" ${tipOf(`On ${stat.boards.toLocaleString()} boards. Click to list the units that hold it.`)}>
        <td><span class="stat-item">${itemIcon(stat.item)} ${itemName(stat.item)}</span></td>
        <td><span class="stat-holders">${stat.kind === "other" ? "" : itemHolders(stat.item).slice(0, STAT_HOLDERS).map((id) => unitTile(id, "s")).join("")}</span></td>
        <td class="num">${stat.avg_placement.toFixed(2)}</td><td class="num adj">${adjusted(stat)}</td><td class="num">${pct(stat.top4)}</td>
        <td class="num">${pct(stat.win_rate)}</td><td class="num">${(stat.share * 100).toFixed(1)}%</td>
      </tr>`,
    );
  const head = STAT_COLUMNS.map(([label, key]) => {
    const arrow = key === state.statSort ? `<span class="arrow">${state.statAscending ? "▲" : "▼"}</span>` : "";
    const holders = key === "name" ? `<th ${tipOf("The units that hold the item on the largest share of their itemised boards.")}>Holders</th>` : "";
    return `<th class="${key === "name" ? "" : "num"} ${key === "adj" ? "adj" : ""} ${key === state.statSort ? "sorted" : ""}" ${key === "adj" ? tipOf(ADJ_TIP) : ""}><button data-stat-sort="${key}">${label}${arrow}</button></th>${holders}`;
  }).join("");
  return `<h3 class="stats-title">Item stats <span class="info" tabindex="0" ${tipOf("How the boards that hold an item place. A board holds an artifact or a radiant item because it was ahead or was offered one, so their figures say less about the item.")}>i</span></h3>
    <div class="stat-kinds">${kinds}</div>${emblems}
    <table class="stats"><thead><tr>${head}</tr></thead><tbody>${rows.join("") || `<tr><td colspan="6" class="note">No item of this kind is on 50 boards.</td></tr>`}<tr id="no-item-match" hidden><td colspan="7" class="note">No item of this kind matches the search.</td></tr></tbody></table>`;
}

// The search narrows the rows the kind buttons leave, by the item's name, without rebuilding
// the table, so the box keeps its focus as the reader types.
function searchItems() {
  const query = state.itemSearch.trim().toLowerCase();
  const rows = [...el("slams").querySelectorAll("tr[data-name]")];
  for (const row of rows) row.hidden = !row.dataset.name.includes(query);
  const empty = el("no-item-match");
  if (empty) empty.hidden = !rows.length || rows.some((row) => !row.hidden);
}

export function renderItems() {
  showTip(null);
  el("slams").innerHTML = slamGridHtml() + itemStatsHtml();
  searchItems();
  el("detail").innerHTML = itemGroupsHtml();
  fitWidth();
}

function startItems() {
  el("slams").addEventListener("change", (event) => {
    if (event.target.id !== "slam-counts") return;
    state.slamCounts = event.target.checked;
    if (state.slamCounts) localStorage.removeItem(SLAM_COUNTS);
    else localStorage.setItem(SLAM_COUNTS, "1");
    renderItems();
  });
  // A click on a slam lists the comps that build it: the comps view, filtered by the item's name.
  // A click on a component lights its row and column, and a click on an item orders the item
  // groups for it. A second click on either undoes it.
  el("slams").addEventListener("input", (event) => {
    if (event.target.id !== "item-search") return;
    state.itemSearch = event.target.value;
    searchItems();
  });
  el("slams").addEventListener("click", (event) => {
    const part = event.target.closest("[data-component]");
    const slam = event.target.closest("[data-slam]");
    const kind = event.target.closest("[data-kind]");
    const craft = event.target.closest("[data-craft]");
    const sort = event.target.closest("[data-stat-sort]");
    if (kind) {
      state.statKind = kind.dataset.kind || null;
      state.emblemCraft = null;
    } else if (craft) state.emblemCraft = craft.dataset.craft === "" ? null : craft.dataset.craft === "true";
    else if (sort) {
      state.statAscending = sort.dataset.statSort === state.statSort && !state.statAscending;
      state.statSort = sort.dataset.statSort;
    } else if (part) state.component = state.component === part.dataset.component ? null : part.dataset.component;
    else if (slam) pickItem(slam.dataset.slam);
    else return;
    renderItems();
  });
}

// The meta read of the live patch: its strongest comps, and the comps whose play rate clearly
// moved, against the previous patch or, without one, over the patch's last days. The build puts
// the read on the live patch's snapshot alone, so the tab shows it whatever the list selects.
export function renderMeta() {
  showTip(null);
  const index = SNAPSHOTS.findIndex((s) => s.meta);
  if (index < 0) {
    el("meta").innerHTML = "";
    el("detail").innerHTML = `<p class="empty">${MAXIMIZE} The live patch has too few boards for a meta read.</p>`;
    return;
  }
  const s = SNAPSHOTS[index];
  const { meta } = s;
  const byId = new Map(s.comps.map((comp) => [comp.id, comp]));
  const signed = (value, digits) => `${value >= 0 ? "+" : "−"}${Math.abs(value).toFixed(digits)}`;
  const name = (comp) => `<span class="plays" data-open="${comp.id}" data-snapshot="${index}" ${tipOf(nameOf(comp), "Click to open the comp.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>`;
  const figures = (comp) =>
    `<td class="num">${comp.avg_placement.toFixed(2)}</td><td class="num">${pct(comp.top4)}</td><td class="num">${(comp.share * 100).toFixed(1)}%</td>`;
  const table = (rows, extra = "") =>
    `<table class="explore-table meta-table"><thead><tr><th>Comp</th><th>Core</th><th>Avg</th><th>Top 4</th><th>Play</th>${extra}</tr></thead><tbody>${rows}</tbody></table>`;
  const row = (comp, cells = "") => `<tr><td>${name(comp)}</td><td class="meta-core">${comp.core.map((id) => unitTile(id, "s")).join("")}</td>${figures(comp)}${cells}</tr>`;
  const moved = (moves) =>
    moves.length
      ? table(
          moves
            .filter((move) => byId.has(move.id))
            .map((move) => {
              const avg = move.avg_change === null ? "" : `<span class="${move.avg_change <= -0.05 ? "good" : move.avg_change >= 0.05 ? "bad" : ""}">${signed(move.avg_change, 2)}</span>`;
              return row(byId.get(move.id), `<td class="num">${signed(move.share_change * 100, 1)}</td><td class="num">${avg}</td>`);
            })
            .join(""),
          `<th>Play Δ</th><th>Avg Δ</th>`,
        )
      : `<p class="note">${meta.baseline.kind === "none" ? "No comp has a trend: these matches span too little time to compare." : "No comp's play rate moved beyond noise."}</p>`;
  const span = windowText(s.recent_days);
  const against = {
    patch: () => `Against ${esc(meta.baseline.label)}.`,
    trend: () => `The last ${span} of the patch against the ${span} before, because the set has no earlier patch with enough boards.`,
    none: () => "The set has no earlier patch with enough boards, and the patch's matches span too little time for a trend.",
  }[meta.baseline.kind]();
  const strongest = meta.strongest.filter((id) => byId.has(id)).map((id) => row(byId.get(id))).join("");
  const fresh = meta.new.filter((id) => byId.has(id)).map((id) => row(byId.get(id))).join("");
  el("meta").innerHTML = strongest
    ? table(strongest).replace("<thead>", `<caption>Strongest comps <span class="info" tabindex="0" ${tipOf("The comps of tier S and A, the best average placement first.")}>i</span></caption><thead>`)
    : `<p class="note">No comp places at tier A or better.</p>`;
  el("detail").innerHTML = `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>Meta read · Patch ${esc(meta.patch)}</h1></div>
      <p class="stats">${s.boards.toLocaleString()} boards${s.newest_match ? ` · newest match ${hoursAgo(s.newest_match)}` : ""} · <a href="${esc(meta.notes)}" target="_blank" rel="noopener">Riot's patch notes</a></p>
      <p class="note">${against}</p></header>
    ${section("Rising comps", moved(meta.risers), { info: "The comps whose play rate rose most, among those whose change is beyond noise.\nPlay Δ is points of play rate, Avg Δ the change in average placement: a negative one places better." })}
    ${section("Falling comps", moved(meta.fallers), { info: "The comps whose play rate fell most, among those whose change is beyond noise." })}
    ${fresh ? section("New comps", table(fresh), { info: `Comps the clustering finds on this patch and did not find on ${meta.baseline.label}.` }) : ""}
  </div>`;
  fitWidth();
}

// The reader builds a board from the roster. The board is "row,column" → unit, kept in the
// browser for each set, so it is there after a reload and needs no server.
const PLANNER = "tft-assistant.planner";
export const plannerKey = () => `${PLANNER}.${snap().selection.set}`;
function plannerBoard() {
  try {
    const kept = JSON.parse(localStorage.getItem(plannerKey()) || "{}");
    const board = {};
    for (const hex of HEXES) if (kept && snap().units[kept[hex]]) board[hex] = kept[hex];
    return board;
  } catch {
    return {};
  }
}
function keepPlanner(board) {
  localStorage.setItem(plannerKey(), JSON.stringify(board));
  renderPlanner();
}
// The emblems the board holds, as trait → 1. An emblem gives its trait to a unit that lacks it,
// so the page keeps the traits and not which unit holds which. The value is a count because a
// saved board stores it as one.
export const emblemKey = () => `${plannerKey()}.emblems`;
// The comp the board was built from: the one whose units a click put on it. The planner offers
// its page while the board still holds `COMP_PART` of its core, and forgets it once it does not.
const compKey = () => `${plannerKey()}.comp`;
function plannedComp(units) {
  const comp = compOf(localStorage.getItem(compKey()));
  const held = comp ? comp.core.filter((id) => units.includes(id)).length / comp.core.length : 0;
  if (held >= COMP_PART) return comp;
  localStorage.removeItem(compKey());
  return null;
}
// Puts a comp's core on the board beside what is there, and makes it the board's comp.
function planComp(comp, extra = []) {
  const board = plannerBoard();
  for (const id of [...comp.core, ...extra]) {
    const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  localStorage.setItem(compKey(), comp.id);
  keepPlanner(board);
}
// Replaces the planner's board with the comp's board as its page draws it, the reader's own
// places included. Given `items`, they replace the planner's selected items; without, the
// selection stays.
export function openInPlanner(comp, items) {
  localStorage.setItem(plannerKey(), JSON.stringify(placesOf(comp)));
  localStorage.removeItem(emblemKey());
  localStorage.setItem(compKey(), comp.id);
  if (items) localStorage.setItem(selectedKey(), JSON.stringify(items));
  Object.assign(state, { saveName: nameOf(comp), saveStage: "", saveComp: comp.id });
  setView("planner");
}
function plannerEmblems() {
  try {
    const kept = JSON.parse(localStorage.getItem(emblemKey()) || "{}");
    return Object.fromEntries(
      Object.entries(kept || {})
        .filter(([trait, count]) => snap().traits[trait] && count > 0)
        .map(([trait]) => [trait, 1]),
    );
  } catch {
    return {};
  }
}
function keepEmblems(emblems) {
  localStorage.setItem(emblemKey(), JSON.stringify(emblems));
  renderPlanner();
}
// A saved board is a planner board with a name and a stage, kept by the server in the `boards`
// field of the comp it is attached to, or of NO_COMP when it is attached to none. A board saved
// under the name and stage of another of its comp replaces it.
const NO_COMP = "0000000000";
const STAGES = ["", "Stage 2", "Stage 3", "Stage 4", "Late"];
Object.assign(state, { saveName: "", saveStage: "", saveComp: null });
export function savedBoards(compId) {
  try {
    const kept = JSON.parse((edits && edits[compId] && edits[compId].boards) || "[]");
    return Array.isArray(kept) ? kept.filter((board) => board && board.units) : [];
  } catch {
    return [];
  }
}
// Every saved board, as [comp id, place in its comp's list, board], attached ones first.
function allSaved() {
  const known = new Set(snap().comps.map((comp) => comp.id));
  return Object.keys(edits || {})
    .filter((id) => id === NO_COMP || known.has(id))
    .sort((a, b) => Number(a === NO_COMP) - Number(b === NO_COMP))
    .flatMap((id) => savedBoards(id).map((board, place) => [id, place, board]));
}
function putBoards(compId, boards) {
  return putEdits(compId, { boards: boards.length ? JSON.stringify(boards) : "" })
    .then(render)
    .catch((error) => {
      const shown = el("save-state");
      if (shown) shown.textContent = `not saved: ${error.message}`;
    });
}
function savePlanned() {
  const compId = state.saveComp || NO_COMP;
  const entry = { name: state.saveName.trim() || "Board", stage: state.saveStage, units: plannerBoard(), emblems: plannerEmblems() };
  const boards = savedBoards(compId).filter((board) => board.name !== entry.name || board.stage !== entry.stage);
  return putBoards(compId, [...boards, entry]);
}
function loadSaved(compId, place) {
  const board = savedBoards(compId)[place];
  if (!board) return;
  localStorage.setItem(emblemKey(), JSON.stringify(board.emblems || {}));
  localStorage.setItem(plannerKey(), JSON.stringify(board.units));
  Object.assign(state, { saveName: board.name, saveStage: board.stage || "", saveComp: compId === NO_COMP ? null : compId });
  setView("planner");
}
function startSavedBoards() {
  el("detail").addEventListener("click", (event) => {
    const unsaved = event.target.closest("[data-unsave]");
    const loaded = event.target.closest("[data-load]");
    if (unsaved) {
      const [compId, place] = unsaved.dataset.unsave.split(":");
      putBoards(compId, savedBoards(compId).filter((_, index) => index !== Number(place)));
    } else if (loaded) {
      const [compId, place] = loaded.dataset.load.split(":");
      loadSaved(compId, Number(place));
    } else if (event.target.closest("#save-board")) savePlanned();
  });
  // The save form's boxes keep what was typed across the planner's redraws.
  el("detail").addEventListener("input", (event) => {
    if (event.target.id === "save-name") state.saveName = event.target.value;
    if (event.target.id === "save-stage") state.saveStage = event.target.value;
    if (event.target.id === "save-comp") state.saveComp = event.target.value || null;
  });
}
// The saved boards of one comp, on its page. A click opens one in the planner.
export function compBoardsHtml(comp) {
  const early = EARLY_STAGES.flatMap(([stage, levels]) => levels.map((level) => ownEarly(comp, stage, level)));
  return savedBoards(comp.id)
    .map((board, place) =>
      early.includes(place)
        ? ""
        : `<div class="saved-card" data-load="${comp.id}:${place}" ${tipOf("Click to open it in the planner.")}>
        ${miniBoardHtml(board.units)}<p class="note"><b>${esc(board.name)}</b>${board.stage ? ` · ${esc(board.stage)}` : ""}</p></div>`,
    )
    .join("");
}

// One emblem for each trait that has one, by the trait's name.
function emblemItems() {
  const found = new Map();
  for (const [id, item] of Object.entries(snap().items)) if (item.emblem_of && snap().traits[item.emblem_of] && !found.has(item.emblem_of)) found.set(item.emblem_of, id);
  return [...found].sort((a, b) => traitName(a[0]).localeCompare(traitName(b[0])));
}

function togglePlanned(id) {
  const board = plannerBoard();
  const at = Object.keys(board).find((hex) => board[hex] === id);
  if (at) delete board[at];
  else {
    const hex = freeHexFor(id, board);
    if (hex) board[hex] = id;
  }
  keepPlanner(board);
}

// The comps whose core the board shares most of, as [comp, shared units, missing units].
const CLOSEST_SHOWN = 6;
// A comp is close to the board when the board holds two of its core units or one of its key
// units, when a unit on the board is an early holder for its main carry, or when it builds an
// item selected on the planner. A row is [comp, shared core units, missing core units, holders
// on the board, selected items it builds, closeness], the closest first. Closeness is the share
// of the core on the board, plus a part for the main carry or another key unit, a part for a
// holder and a part for the selected items it builds.
function closestComps(units, items = []) {
  const on = new Set(units);
  return snap()
    .comps.map((comp) => {
      const shared = comp.core.filter((id) => on.has(id));
      const held = comp.carries[0] && !on.has(comp.carries[0]) ? holdersOf(comp.carries[0]).filter((id) => on.has(id)) : [];
      const builds = builtBy(comp);
      const built = items.filter((item) => builds.has(item));
      const keyed = on.has(comp.carries[0]) ? 0.4 : comp.key_units.some((key) => on.has(key.unit)) ? 0.2 : 0;
      const close = shared.length / comp.core.length + keyed + (held.length ? 0.3 : 0) + (items.length ? (0.4 * built.length) / items.length : 0);
      return [comp, shared, comp.core.filter((id) => !on.has(id)), held, built, close, keyed];
    })
    .filter(([, shared, , held, built, , keyed]) => shared.length >= 2 || keyed || held.length || built.length)
    .sort((a, b) => b[5] - a[5] || a[0].avg_placement - b[0].avg_placement)
    .slice(0, CLOSEST_SHOWN);
}
// The items selected on the planner: ones the reader has or expects, on no unit in particular.
// They bring forward the comps that build them and the units that hold them.
const selectedKey = () => `${plannerKey()}.items`;
function plannerItems() {
  try {
    const kept = JSON.parse(localStorage.getItem(selectedKey()) || "[]");
    return Array.isArray(kept) ? kept.filter((item) => snap().items[item]) : [];
  } catch {
    return [];
  }
}
function keepItems(items) {
  localStorage.setItem(selectedKey(), JSON.stringify(items));
  renderPlanner();
}
// The items the planner offers: the craftable ones the item stats list, most held first.
export const offeredItems = () => (snap().item_stats || []).filter((stat) => stat.kind === "craftable").map((stat) => stat.item);

// The units worth adding next, each with why, the strongest reason first. A unit is suggested
// because a comp the board is close to has it in its core or plays it often, or because it takes
// a trait on the board to its next breakpoint.
const SUGGESTED = 8;

// What the real boards that hold every unit on the planner add to it. `adds` is each other unit
// with its boards and their placements summed, `rests` each set of two or more units a board
// adds, `extra` how many boards add each number of units, and `room` the most units a tenth of
// the boards add. It is null with nothing on the board, before the boards load, and when fewer
// than `LIKE_BOARDS` hold the units: the comps then decide what is suggested.
const LIKE_BOARDS = 20;
const LIKE_SHARE = 0.05;
function plannerContext(units) {
  const boards = explored.get(snap().explorer);
  const on = new Set(units);
  if (!Array.isArray(boards) || !on.size) return null;
  const like = boards.filter((board) => [...on].every((id) => board.units.some((unit) => unit.id === id)));
  if (like.length < LIKE_BOARDS) return null;
  const buyable = new Set(rosterUnits());
  const adds = new Map();
  const rests = new Map();
  const extra = new Map();
  let placed = 0;
  for (const board of like) {
    const rest = [...new Set(board.units.map((unit) => unit.id))].filter((id) => !on.has(id) && buyable.has(id)).sort();
    placed += board.placement;
    extra.set(rest.length, (extra.get(rest.length) || 0) + 1);
    for (const id of rest) {
      const seen = adds.get(id) || [0, 0];
      adds.set(id, [seen[0] + 1, seen[1] + board.placement]);
    }
    if (rest.length < 2) continue;
    const seen = rests.get(rest.join(",")) || { add: rest, boards: 0, placed: 0 };
    rests.set(rest.join(","), { ...seen, boards: seen.boards + 1, placed: seen.placed + board.placement });
  }
  const room = Math.max(0, ...[...extra].filter(([, count]) => count / like.length >= 0.1).map(([size]) => size));
  return { on: on.size, boards: like.length, avg: placed / like.length, adds, rests, extra, room };
}
// The selected items a unit holds on real boards, as [item, share of its itemised boards,
// placement with it], from its item group, the most held first.
function selectedOn(id, items) {
  const held = (snap().item_groups.find((group) => group.units.includes(id)) || { held: {} }).held[id];
  return items
    .filter((item) => held && held.items[item])
    .map((item) => [item, ...held.items[item]])
    .sort((a, b) => b[1] - a[1]);
}
const theseUnits = (context) => (context.on === 1 ? "this unit" : `these ${context.on} units`);

// With real boards that hold the planner's units, the units those boards add come first, each
// with the share of the boards that add it. The comps fill the list only while the boards still
// add more than two units: on a nearly whole board a unit from another comp's core is noise.
function suggestions(units, emblems, items, context) {
  const on = new Set(units);
  const buyable = new Set(rosterUnits());
  const fromBoards = context
    ? [...context.adds]
        .filter(([, [count]]) => count / context.boards >= LIKE_SHARE)
        .sort((a, b) => b[1][0] - a[1][0])
        .slice(0, SUGGESTED)
        .map(([id, [count, placed]]) => ({
          id,
          share: count / context.boards,
          reasons: [`On ${pct(count / context.boards)} of the ${context.boards.toLocaleString()} boards that hold ${theseUnits(context)}.`, `Those boards place ${(placed / count).toFixed(2)}; all the boards that hold ${theseUnits(context)} place ${context.avg.toFixed(2)}.`],
        }))
    : [];
  if (context && context.room <= 2) return fromBoards;
  const found = new Map();
  const add = (id, score, reason) => {
    if (on.has(id) || !buyable.has(id)) return;
    const entry = found.get(id) || { id, score: 0, reasons: [] };
    entry.score += score;
    entry.reasons.push([score, reason]);
    found.set(id, entry);
  };
  for (const [comp, shared, , held, built, close] of closestComps(units, items)) {
    const why = [
      shared.length && `this board holds ${shared.length} of its ${comp.core.length} core units`,
      held.length && `${unitOf(held[0]).name} holds items for its carry`,
      built.length && `it builds ${built.map(itemName).join(" and ")}`,
    ].filter(Boolean);
    for (const id of comp.core) add(id, 2 * close, `In the core of ${nameOf(comp)}: ${why.join(", ")}.`);
    for (const flexed of comp.flex.flat()) for (const id of flexed.units) add(id, close * flexed.share, `On ${pct(flexed.share)} of ${nameOf(comp)} boards.`);
  }
  for (const item of items) {
    for (const group of snap().item_groups) {
      for (const id of group.units) {
        const held = (group.held || {})[id];
        if (held && held.items[item]) add(id, held.items[item][0], `Holds ${itemName(item)} on ${pct(held.items[item][0])} of its itemised boards, placing ${held.items[item][1].toFixed(2)}.`);
      }
    }
  }
  for (const { trait, count, next } of activeTraits(units, emblems)) {
    if (next - count !== 1) continue;
    for (const id of buyable) if (unitOf(id).traits.includes(trait)) add(id, 0.5, `Takes ${traitName(trait)} to ${next}.`);
  }
  const fromComps = [...found.values()]
    .filter((entry) => !fromBoards.some((listed) => listed.id === entry.id))
    .map((entry) => ({ ...entry, reasons: entry.reasons.sort((a, b) => b[0] - a[0]).map(([, reason]) => reason) }))
    .sort((a, b) => b.score - a.score || unitOf(a.id).cost - unitOf(b.id).cost);
  return [...fromBoards, ...fromComps].slice(0, SUGGESTED);
}

// Groups of units worth adding together, from the comps the board is closest to: the rest of a
// comp's core, and its most played subcomp, which fills its board. A group lists only the units the
// board lacks, and needs two of them.
const BOARD_GROUPS = 3;
const WHOLE_BOARDS = 2;
const COMP_PART = 0.75;
const REST_BOARDS = 5;
const REST_SHARE = 0.02;
function suggestedGroups(units, items, context) {
  const on = new Set(units);
  const buyable = new Set(rosterUnits());
  const adding = (ids) => [...new Set(ids)].filter((id) => !on.has(id) && buyable.has(id));
  const coreWith = (comp, add) => comp.core.filter((id) => on.has(id) || add.includes(id)).length;
  // The comp a set of units makes with the board: the one whose core they fill most of, when
  // they add to it and fill `COMP_PART` of it.
  const madeWith = (add) => {
    const part = (comp) => coreWith(comp, add) / comp.core.length;
    const best = snap()
      .comps.filter((comp) => add.some((id) => comp.core.includes(id)))
      .sort((a, b) => part(b) - part(a))[0];
    return best && part(best) >= COMP_PART ? best : null;
  };
  const rows = [];
  const seen = new Set();
  const push = (row) => {
    const key = row.add.length ? [...row.add].sort().join(",") : `comp ${row.comp.id}`;
    if (!seen.has(key)) rows.push(row);
    seen.add(key);
  };
  const fromBoards = context
    ? [...context.rests.values()].filter((rest) => rest.boards >= REST_BOARDS && rest.boards / context.boards >= REST_SHARE).sort((a, b) => b.boards - a.boards)
    : [];
  for (const rest of fromBoards.slice(0, BOARD_GROUPS)) {
    const comp = madeWith(rest.add);
    push({
      add: rest.add,
      comp,
      note: comp ? `makes ${coreWith(comp, rest.add)} of ${comp.core.length} core` : "",
      why: `${rest.boards.toLocaleString()} of the ${context.boards.toLocaleString()} boards that hold ${theseUnits(context)} add exactly these: ${pct(rest.boards / context.boards)} of them, placing ${(rest.placed / rest.boards).toFixed(2)}.`,
    });
  }
  closestComps(units, items).forEach(([comp, shared, missing, held, built], index) => {
    const add = adding(missing);
    const note = [
      `${shared.length} of ${comp.core.length} core`,
      held.length && `${unitOf(held[0]).name} holds for ${unitOf(comp.carries[0]).name}`,
      built.length && `builds ${built.length} of your item${items.length === 1 ? "" : "s"}`,
    ].filter(Boolean);
    push({ add, comp, note: note.join(" · "), why: add.length ? `The rest of the core of ${nameOf(comp)}.` : "" });
    // One whole board a comp, its most played, for the closest comps, where the real boards leave room for it.
    const sub = index < WHOLE_BOARDS && (comp.subcomps || [])[0];
    const whole = sub ? adding([...missing, ...sub.units]) : [];
    if (whole.length > add.length && (!context || whole.length <= context.room)) {
      push({ add: whole, comp, note: "a whole board", why: `The core of ${nameOf(comp)} with the units on ${pct(sub.share)} of its boards, which place ${sub.avg_placement.toFixed(2)}.` });
    }
  });
  return rows;
}

// What a unit on the board usually holds, and the comps it matters in. The items are the ones it
// holds most on real boards, from its item group. A comp lists it when it is one of the comp's
// key units or holds one of the comp's priority items.
const ROLE_ORDER = ["Main carry", "Carry", "Main tank", "Holds items"];
function unitAdvice(id) {
  const group = snap().item_groups.find((candidate) => candidate.held && candidate.units.includes(id));
  const items = group
    ? Object.entries(group.held[id].items)
        .map(([item, [share, avg]]) => [item, share, avg])
        .sort((a, b) => b[1] - a[1])
        .slice(0, 4)
    : [];
  const comps = [...snap().comps]
    .sort(SORTS.play)
    .map((comp) => {
      const key = comp.key_units.find((candidate) => candidate.unit === id);
      const role = key ? (comp.carries[0] === id ? "Main carry" : key.role === "tank" ? "Main tank" : "Carry") : comp.items.some((pick) => pick.holder === id) ? "Holds items" : null;
      return [comp, role];
    })
    .filter(([, role]) => role)
    .sort((a, b) => ROLE_ORDER.indexOf(a[1]) - ROLE_ORDER.indexOf(b[1]))
    .slice(0, 3);
  // The comps whose main carry is a costlier unit of this unit's item group: it holds their items early.
  const holds = [...snap().comps]
    .sort(SORTS.play)
    .filter((comp) => comp.carries[0] && !comps.some(([own]) => own === comp) && holdersOf(comp.carries[0]).includes(id))
    .slice(0, 3)
    .map((comp) => [comp, `Early holder for ${unitOf(comp.carries[0]).name}`]);
  return { items, comps: [...comps, ...holds] };
}

// A unit with a variant for each origin is named "Lux (Fae)". In the roster the variants stand in
// a row after the unit, so each is labelled with its origin alone, which fits under a tile.
const variantOf = (id) => (unitOf(id).name.match(/^.+ \((.+)\)$/) || [])[1];

// The roster groups its units by cost, by origin or by trait, where a trait is a class and a unit
// stands under each of its origins or traits. A unit with none of the kind stands in a last
// group. A set whose file names no origins has no Origin grouping, and its traits are all classes.
const ROSTER_BY = "tft-assistant.roster-by";
const ROSTER_GROUPINGS = [
  ["cost", "Cost"],
  ["origin", "Origin"],
  ["trait", "Trait"],
];
const isOrigin = (trait) => Boolean((snap().traits[trait] || {}).origin);
const rosterGroupings = () => ROSTER_GROUPINGS.filter(([key]) => key !== "origin" || Object.keys(snap().traits).some(isOrigin));
state.rosterBy = localStorage.getItem(ROSTER_BY) || "cost";
function rosterGroups() {
  if (!rosterGroupings().some(([key]) => key === state.rosterBy)) state.rosterBy = "cost";
  const groups = new Map();
  const add = (key, label, id) => groups.set(key, { label, ids: [...((groups.get(key) || {}).ids || []), id] });
  const none = { origin: "No origin", trait: "No trait" }[state.rosterBy];
  for (const id of rosterUnits()) {
    if (state.rosterBy === "cost") {
      add(unitOf(id).cost, `${unitOf(id).cost} cost`, id);
      continue;
    }
    const held = unitOf(id).traits.filter((trait) => isOrigin(trait) === (state.rosterBy === "origin"));
    for (const trait of held) add(trait, traitName(trait), id);
    if (!held.length) add(null, none, id);
  }
  const ordered = [...groups.values()];
  return state.rosterBy === "cost" ? ordered : ordered.sort((a, b) => (a.label === none) - (b.label === none) || a.label.localeCompare(b.label));
}

function rosterHtml(board) {
  const on = new Set(Object.values(board));
  const buttons = rosterGroupings().map(([key, label]) => `<button data-roster-by="${key}" class="${key === state.rosterBy ? "on" : ""}">${label}</button>`).join("");
  return `<div class="stat-kinds roster-by"><span class="note">Group by</span>${buttons}</div>${rosterGroups()
    .map(
      ({ label, ids }) => `<div class="roster-cost"><span class="note">${esc(label)}</span>${ids
        .map((id) => `<span class="pick ${on.has(id) ? "on" : ""}" data-pick="${id}">${unitTile(id, "m", { label: variantOf(id), note: on.has(id) ? "Click to take it off the board." : "Click to put it on the board." })}</span>`)
        .join("")}</div>`,
    )
    .join("")}`;
}

function plannerHtml(board) {
  const units = Object.values(board);
  const lines = [0, 1, 2, 3].map((row) => {
    const hexes = CORNER_IN.map((column) => {
      const id = board[`${row},${column}`];
      const unit = id && unitOf(id);
      const image = unit && unit.icon ? `<img src="${esc(unit.icon)}" alt="" draggable="false">` : "";
      return `<span class="hex" data-hex="${row},${column}" ${id ? `draggable="true" data-unit="${esc(id)}" ${unitTip(id, "Drag to move it. Click to take it off the board.")}` : ""}>${image}</span>`;
    });
    return `<div class="line">${hexes.join("")}</div>`;
  });
  const emblems = plannerEmblems();
  const emblemRow = emblemItems()
    .map(([trait, item]) => {
      const held = emblems[trait] || 0;
      return `<span class="emblem ${held ? "on" : ""}" data-emblem="${esc(trait)}" >${itemIcon(item, { note: held ? "On the board. Click to take it off." : "Click to add it." })}</span>`;
    })
    .join("");
  const selected = plannerItems();
  const context = plannerContext(units);
  const suggested = suggestions(units, emblems, selected, context)
    .map(
      ({ id, reasons, share }) =>
        `<span class="pick offer" data-pick="${id}">${unitTile(id, "m", { note: [...reasons.slice(0, 4), ...selectedOn(id, selected).map(([item, held, avg]) => `Holds ${itemName(item)} on ${pct(held)} of its itemised boards, placing ${avg.toFixed(2)}.`), "Click to add it."].join("\n") })}${share ? `<span class="note offer-share">${pct(share)}</span>` : ""}<span class="offer-items">${selectedOn(id, selected).map(([item]) => itemIcon(item)).join("")}</span></span>`,
    )
    .join("");
  const boardComp = plannedComp(units);
  const groups = suggestedGroups(units, selected, context)
    .map(({ add, comp, note, why }) => {
      const tiles = add.length
        ? `<span class="group-tiles" data-picks="${add.join(",")}" data-picks-comp="${comp ? comp.id : ""}" ${tipOf(why, add.length > 1 ? "Click to add them all." : "Click to add it.")}>${add.map((id) => unitTile(id, "s")).join("")}</span>`
        : `<span class="group-tiles note">core on the board</span>`;
      const chip = comp ? `<span class="plays" data-plan-comp="${comp.id}" ${tipOf(nameOf(comp), "Click to put its core on the board.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>` : "";
      return `<div class="suggest-group">${tiles}${chip}${note ? `<span class="note">${esc(note)}</span>` : ""}</div>`;
    })
    .join("");
  const fielded = [...new Set(units)]
    .sort((a, b) => unitOf(b).cost - unitOf(a).cost || unitOf(a).name.localeCompare(unitOf(b).name))
    .map((id) => {
      const { items, comps } = unitAdvice(id);
      const held = items.map(([item, share, avg]) => itemIcon(item, { note: `${itemName(item)}: on ${pct(share)} of its itemised boards, placing ${avg.toFixed(2)} there.` })).join("");
      const plays = comps
        .map(([comp, role]) => `<span class="plays" data-plan-comp="${comp.id}" ${tipOf(`${role} in ${nameOf(comp)}.`, "Click to put its core on the board.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>`)
        .join("");
      return `<div class="fielded">${unitTile(id, "s")}<span class="suggest-name">${esc(unitOf(id).name)}</span>
        <span class="fielded-items">${held || `<span class="note">no usual items</span>`}</span><span class="fielded-comps">${plays}</span></div>`;
    })
    .join("");
  const traits = activeTraits(units, emblems)
    .map(({ trait, count, breakpoints, reached, next }) => {
      const { icon } = snap().traits[trait] || {};
      const tip = traitCard(trait, {
        count,
        units: units.filter((id) => unitOf(id).traits.includes(trait)),
        note: [reached ? `${count} reaches ${breakpoints[reached - 1]}` : `${count} of the ${breakpoints[0] || "?"} it needs`, next ? `${next - count} more for ${next}` : ""].filter(Boolean).join(" · "),
      });
      return `<span class="trait ${reached ? "top" : ""}" ${tip}>${icon ? `<img src="${esc(icon)}" alt="">` : ""}${count}${next ? `/${next}` : ""} ${esc(traitName(trait))}</span>`;
    })
    .join("");
  // A carry's items come first: they decide the comp, and a tank takes what is left.
  const offered = (items) =>
    items
      .map((item) => `<span class="emblem ${selected.includes(item) ? "on" : ""}" data-select-item="${esc(item)}" ${tipOf(itemName(item), selected.includes(item) ? "Click to unselect it." : "Click to select it: an item you have or expect.")}>${itemIcon(item)}</span>`)
      .join("");
  const itemRow = [
    ["Carry", offeredItems().filter((item) => !snap().items[item].defensive)],
    ["Tank", offeredItems().filter((item) => snap().items[item].defensive)],
  ]
    .filter(([, items]) => items.length)
    .map(([kind, items]) => `<div class="item-kind"><span class="note">${kind}</span><div class="row emblems">${offered(items)}</div></div>`)
    .join("");
  const attachable = [...snap().comps].sort((a, b) => nameOf(a).localeCompare(nameOf(b)));
  const saved = allSaved()
    .map(([compId, place, kept]) => {
      const comp = compOf(compId);
      const about = [kept.stage, comp ? nameOf(comp) : "no comp", `${Object.keys(kept.units).length} units`].filter(Boolean).join(" · ");
      return `<div class="saved-row" data-load="${compId}:${place}" ${tipOf("Click to put it on the board.")}>
        <span class="saved-name">${esc(kept.name)}</span><span class="note">${esc(about)}</span>
        <button class="line-button" data-unsave="${compId}:${place}" ${tipOf("Delete this saved board.")}>×</button></div>`;
    })
    .join("");
  const saving = edits
    ? `<div class="save-form">
        <input id="save-name" maxlength="40" placeholder="name" value="${esc(state.saveName)}">
        <select id="save-stage">${STAGES.map((stage) => `<option value="${stage}" ${stage === state.saveStage ? "selected" : ""}>${stage || "any stage"}</option>`).join("")}</select>
        <select id="save-comp"><option value="">no comp</option>${attachable.map((comp) => `<option value="${comp.id}" ${comp.id === state.saveComp ? "selected" : ""}>${esc(nameOf(comp))}</option>`).join("")}</select>
        <button id="save-board" ${units.length ? "" : "disabled"} ${tipOf("Keep this board under the name and stage. A board of the same name, stage and comp is replaced.")}>Save</button>
        <span class="note" id="save-state"></span></div>
      <div>${saved || `<span class="note">No saved board yet.</span>`}</div>`
    : "";
  const cut = units.length > TEAM_PLACES ? `the first ${TEAM_PLACES} of ${units.length} units` : `${units.length} units`;
  return `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>Planner</h1>
      ${hasTeamCodes() ? `<button id="copy-plan" ${tipOf(teamCodeOf(units), cut)}>Copy team code</button>` : ""}
      <button id="clear-plan" ${tipOf("Take every unit off the board.")}>Clear</button>${
        boardComp ? `<button id="open-comp" data-open="${boardComp.id}" ${tipOf(`The board holds ${boardComp.core.filter((id) => units.includes(id)).length} of the ${boardComp.core.length} core units of ${nameOf(boardComp)}.`, "Click to open its page.")}>Open ${esc(nameOf(boardComp))}</button>` : ""
      }</div>
      <p class="stats">${units.length} unit${units.length === 1 ? "" : "s"} on the board. Click a unit in the roster to add it, and drag it on the board to place it.</p></header>
    <div class="flow">
      ${section("Board", `<div class="board planner-board" ${tipOf("The front row is at the top.")}>${lines.join("")}</div>`)}
      ${section("Traits", `<div class="row">${traits || `<span class="note">no unit on the board</span>`}</div>`, { width: "wraps" })}
      ${itemRow ? section("Items", `<div>${itemRow}</div>`, { width: "wraps wide", info: "Items you have or expect, on no unit in particular, each kind with its most held first.\nTank: the recipe has a defensive component and no offensive one. Carry: every other item.\nA selected item brings forward the comps that build it and the units that hold it." }) : ""}
      ${section("Emblems", `<div class="row emblems">${emblemRow || `<span class="note">This set's data names no emblem.</span>`}</div>`, { width: "wraps" })}
      ${boardComp && augmentsHtml(boardComp) ? section("Augments", `<div><span class="note">${esc(nameOf(boardComp))}</span>${augmentsHtml(boardComp)}</div>`, { info: AUGMENTS_INFO }) : ""}
      ${fielded ? section("On the board", `<div>${fielded}</div>`, { info: "Each unit on the board, with the items it holds most on real boards and the comps it carries, tanks or holds items for.\nClick a comp to put its core on the board." }) : ""}
      ${section("Suggested groups", `<div>${groups || `<span class="note">No comp is close to this board.</span>`}</div>`, {
        info: "Units worth adding together, each row with the comp it makes.\nThe first rows are sets the real boards that hold every unit here add, exactly; the hover card gives the share and the placement. A comp is named beside one when the board and the set hold three quarters of its core.\nThe other rows are the comps this board is close to, each with the core units still missing, and for the two closest a whole board. A comp is close when the board holds two of its core units or one of its key units, when a unit on the board is an early holder for its carry, or when it builds a selected item.\nClick the units to add them all, and the comp to put its core on the board. A button at the top then opens the comp's page, for as long as the board holds three quarters of its core.",
      })}
      ${section("Suggested units", `<div><div class="row suggested">${suggested || `<span class="note">${context ? "The boards that hold these units add no unit often enough to name." : "Put a unit on the board or select an item."}</span>`}</div></div>`, {
        info: "Units worth adding next.\nA unit with a share under it is one the real boards that hold every unit here add, on a twentieth of them or more. When those boards add two units or fewer, only such units are listed.\nA unit with no share is listed because a comp this board is close to has it in its core or plays it often, because it holds a selected item, or because it takes a trait on the board to its next breakpoint.\nA selected item is drawn under each unit that holds it on real boards.\nClick one to add it.",
        width: "wraps",
      })}
      ${saving ? section("Saved boards", `<div>${saving}</div>`, { info: "Boards kept by the server, each with a name and a stage.\nA board attached to a comp also shows on that comp's page." }) : ""}
    </div></div>`;
}

export function renderPlanner() {
  showTip(null);
  loadExplorer();
  const board = plannerBoard();
  el("roster").innerHTML = rosterHtml(board);
  el("detail").innerHTML = plannerHtml(board);
  fitWidth();
}

function movePlanned(from, to) {
  const board = plannerBoard();
  if (from === to || !board[from]) return;
  const [moved, other] = [board[from], board[to]];
  board[to] = moved;
  if (other) board[from] = other;
  else delete board[from];
  keepPlanner(board);
}

function startRoster() {
  el("roster").addEventListener("click", (event) => {
    const pick = event.target.closest("[data-pick]");
    const by = event.target.closest("[data-roster-by]");
    if (pick) togglePlanned(pick.dataset.pick);
    else if (by) {
      state.rosterBy = by.dataset.rosterBy;
      localStorage.setItem(ROSTER_BY, state.rosterBy);
      renderPlanner();
    }
  });
}

function startPlanner() {
  el("detail").addEventListener("click", (event) => {
    if (state.view !== "planner") return;
    const hex = event.target.closest(".planner-board .hex[data-tip]");
    if (hex) {
      const board = plannerBoard();
      delete board[hex.dataset.hex];
      keepPlanner(board);
    } else if (event.target.closest("[data-select-item]")) {
      const item = event.target.closest("[data-select-item]").dataset.selectItem;
      const items = plannerItems();
      keepItems(items.includes(item) ? items.filter((other) => other !== item) : [...items, item]);
    } else if (event.target.closest("[data-emblem]")) {
      const trait = event.target.closest("[data-emblem]").dataset.emblem;
      const emblems = plannerEmblems();
      if (emblems[trait]) delete emblems[trait];
      else emblems[trait] = 1;
      keepEmblems(emblems);
    } else if (event.target.closest("[data-plan-comp]")) {
      planComp(compOf(event.target.closest("[data-plan-comp]").dataset.planComp));
    } else if (event.target.closest("[data-picks]")) {
      const picked = event.target.closest("[data-picks]").dataset;
      const comp = compOf(picked.picksComp);
      const board = plannerBoard();
      for (const id of picked.picks.split(",")) {
        const hex = !Object.values(board).includes(id) && freeHexFor(id, board);
        if (hex) board[hex] = id;
      }
      if (comp) localStorage.setItem(compKey(), comp.id);
      keepPlanner(board);
    } else if (event.target.closest("[data-pick]")) {
      togglePlanned(event.target.closest("[data-pick]").dataset.pick);
    } else if (event.target.closest("#clear-plan")) {
      localStorage.removeItem(emblemKey());
      localStorage.removeItem(selectedKey());
      localStorage.removeItem(compKey());
      keepPlanner({});
    } else if (event.target.closest("#copy-plan")) {
      copyText(teamCodeOf(Object.values(plannerBoard()))).then(() => {
        const button = el("copy-plan");
        if (button) button.textContent = "Copied";
      });
    }
  });
}

// The explorer: a click on a row adds it to the filters, and a click on a column sorts by it.
// Its tables are in the page and in the list pane.
function exploreClick(event) {
  if (state.view !== "explorer") return;
  const row = event.target.closest("[data-explore]");
  const sort = event.target.closest("[data-explore-sort]");
  const kind = event.target.closest("[data-explore-kind]");
  if (kind) {
    state.exploreKind = kind.dataset.exploreKind || null;
    renderExplorer();
  } else if (sort) {
    state.exploreAscending = sort.dataset.exploreSort === state.exploreSort && !state.exploreAscending;
    state.exploreSort = sort.dataset.exploreSort;
    renderExplorer();
  } else if (row && !state.exploreFilters.includes(row.dataset.explore)) {
    state.exploreFilters.push(row.dataset.explore);
    renderFilters();
  }
}
function startExplorer() {
  for (const pane of ["detail", "explore"]) el(pane).addEventListener("click", exploreClick);
  el("explore").addEventListener("change", (event) => {
    if (event.target.id !== "explore-holder") return;
    state.exploreHolder = event.target.checked;
    renderExplorer();
  });
}

// A unit is dragged from its hex to another hex of the same board.
let heldHex = null;
function startDragging() {
  el("detail").addEventListener("dragstart", (event) => {
    const hex = event.target.closest(".hex[draggable]");
    if (!hex) return;
    heldHex = hex.dataset.hex;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", heldHex);
    showTip(null);
  });
  el("detail").addEventListener("dragover", (event) => {
    if (heldHex && event.target.closest(".board .hex")) event.preventDefault();
  });
  el("detail").addEventListener("drop", (event) => {
    const hex = event.target.closest(".board .hex");
    const comp = openedComp();
    if (!hex || !heldHex || !comp) return;
    event.preventDefault();
    if (state.view === "planner") movePlanned(heldHex, hex.dataset.hex);
    else moveUnit(comp, heldHex, hex.dataset.hex);
    heldHex = null;
  });
  el("detail").addEventListener("dragend", () => (heldHex = null));
}

startLayout();
startHover();
startViews();
startSections();
startCompName();
startNotes();
startPositions();
startCategories();
startCompPage();
startRoster();
startPlanner();
startSavedBoards();
startEarlyBoards();
startExplorer();
startDragging();
startFilterBox();
startCompList();
startItems();
startItemGroups();
startAugments();
startAugmentPicker();
startAugmentsTab();
if (SNAPSHOTS.length) {
  render();
  loadEdits();
}
else el("detail").innerHTML = `<p class="empty">No snapshot yet. A snapshot needs 1,000 boards of the live patch, and a new store gets them within its first crawl.</p>`;
