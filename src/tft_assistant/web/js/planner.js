// The Planner tab's page: the board, what it makes, and what to add to it.

import { AUGMENTS_INFO, augmentsHtml } from "js/augments.js";
import { keepAddress } from "js/address.js";
import { activeTraits, ASSUMED_STARS, hexRows, traitsWith } from "js/boards.js";
import { edits, nameOf } from "js/edits.js";
import { loadExplorer } from "js/explorer-boards.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, redraw, tipOf } from "js/html.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { compOf, hasTeamCodes, itemName, traitName, unitName, unitOf } from "js/lookups.js";
import { plannerContext, selectedOn, suggestedGroups, suggestions, unitAdvice } from "js/planner-advice.js";
import {
  addPlanned, clearPlanner, giveItem, keepEmblems, keepItems, kitOf, plannedComp, plannerBoard, plannerEmblems,
  plannerItems, plannerKit, refusal, setStars, STAR_LEVELS, takeItem, togglePlanned, undoable, undoPlanner, UNIT_ITEMS,
} from "js/planner-board.js";
import { rosterHtml } from "js/roster.js";
import { allSaved, boardsProblem, STAGES } from "js/saved-boards.js";
import { section } from "js/sections.js";
import { snap, state } from "js/state.js";
import { copyText, TEAM_PLACES, teamCodeOf } from "js/team.js";
import { itemIcon, traitCard, unitTile, unitTip } from "js/tiles.js";

// One emblem for each trait that has one, by the trait's name.
function emblemItems() {
  const found = new Map();
  for (const [id, item] of Object.entries(snap().items)) if (item.emblem_of && snap().traits[item.emblem_of] && !found.has(item.emblem_of)) found.set(item.emblem_of, id);
  return [...found].sort((a, b) => traitName(a[0]).localeCompare(traitName(b[0])));
}
// The items the planner offers: the craftable ones the item stats list, most held first.
export const offeredItems = () => (snap().item_stats || []).filter((stat) => stat.kind === "craftable").map((stat) => stat.item);

// The unit whose star level and items the reader is setting, or null.
state.plannedUnit = null;

// An item the unit holds on real boards. A click gives it to the unit.
function usualItem(id, [item, share, avg]) {
  const note = `On ${pct(share)} of the boards where ${unitName(id)} holds items, placing ${avg.toFixed(2)} there.\n${refusal(id, item) || `Click to give it to ${unitName(id)}.`}`;
  return `<span class="give" data-give="${esc(item)}" data-give-to="${esc(id)}">${itemIcon(item, { note })}</span>`;
}

// The line under the board: the picked unit's star level and items, or how to pick one.
function pickedHtml(units) {
  const id = state.plannedUnit;
  if (!id) return units.length ? `<p class="note picked-unit">Click a unit to set its star level and items, or drag an item onto it.</p>` : "";
  const { stars, items } = kitOf(id);
  const levels = STAR_LEVELS.map((level) => `<button data-stars="${level}" class="${level === stars ? "on" : ""}" aria-label="${level} star${level === 1 ? "" : "s"}">${"★".repeat(level)}</button>`).join("");
  const slots = Array.from({ length: UNIT_ITEMS }, (_, at) => (items[at] ? `<button class="item-slot" data-take="${at}" aria-label="Take off ${esc(itemName(items[at]))}">${itemIcon(items[at], { note: "Click to take it off." })}</button>` : `<span class="item-slot"></span>`)).join("");
  const usual = unitAdvice(id).items.map((held) => usualItem(id, held)).join("");
  return `<div class="picked-unit">${unitTile(id, "s")}<b>${esc(unitName(id))}</b>
    <span class="stat-kinds">${levels}</span><span class="item-slots">${slots}</span>
    ${usual ? `<span class="item-slots"><span class="note">usually</span>${usual}</span>` : ""}
    <button id="take-off" ${tipOf("The Delete key does the same.")}>Take off the board</button></div>`;
}

function plannerHtml(board) {
  const units = Object.values(board);
  const kit = plannerKit();
  const picked = state.plannedUnit;
  const hexes = hexRows(board, {
    named: true,
    kit,
    more: (place, id) =>
      `data-hex="${place}" ${id ? `draggable="true" ${id === picked ? `data-picked="true"` : ""} ${unitTip(id, [kitOf(id).items.map(itemName).join(", "), "Click to set its star level and items. Drag to move it."].filter(Boolean).join("\n"))}` : ""}`,
  });
  // What a click on an offered item does, and whether the picked unit can take it.
  const offer = (item, otherwise) => (picked ? refusal(picked, item) || `Click to give it to ${unitName(picked)}.` : `${otherwise} Drag it onto a unit to give it to that unit.`);
  const dragged = (item) => `data-drag-item="${esc(item)}" draggable="true"`;
  const barred = (item) => (picked && refusal(picked, item) ? "barred" : "");
  const emblems = plannerEmblems();
  const emblemRow = emblemItems()
    .map(([trait, item]) => {
      const held = emblems[trait] || 0;
      return `<span class="emblem ${held ? "on" : ""} ${barred(item)}" data-emblem="${esc(trait)}" ${dragged(item)}>${itemIcon(item, { note: offer(item, held ? "On the board, on no unit in particular. Click to take it off." : "Click to add it, on no unit in particular.") })}</span>`;
    })
    .join("");
  const selected = plannerItems();
  const context = plannerContext(units);
  const suggested = suggestions(units, emblems, selected, context, kit)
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
    .sort((a, b) => unitOf(b).cost - unitOf(a).cost || unitName(a).localeCompare(unitName(b)))
    .map((id) => {
      const { items, comps } = unitAdvice(id);
      const held = items.map((usual) => usualItem(id, usual)).join("");
      const plays = comps
        .map(([comp, role]) => `<span class="plays" data-plan-comp="${comp.id}" ${tipOf(`${role} in ${nameOf(comp)}.`, "Click to put its core on the board.")}><span class="tier t${comp.tier}">${comp.tier}</span>${esc(nameOf(comp))}</span>`)
        .join("");
      return `<div class="fielded">${unitTile(id, "s")}<span class="suggest-name">${esc(unitName(id))}</span>
        <span class="fielded-items">${held || `<span class="note">no usual items</span>`}</span><span class="fielded-comps">${plays}</span></div>`;
    })
    .join("");
  const counted = activeTraits(units, emblems, kit);
  const starred = counted.filter(({ each }) => each > 1).map(({ trait }) => traitName(trait));
  const starNote = starred.length
    ? `<p class="note">Counted by star level, with a unit taken as ${ASSUMED_STARS} stars until you set its level: ${esc(starred.join(", "))}.</p>`
    : "";
  const traits = counted
    .map(({ trait, count, breakpoints, reached, next }) => {
      const { icon } = snap().traits[trait] || {};
      const tip = traitCard(trait, {
        count,
        units: units.filter((id) => traitsWith(id, kit[id]?.items).includes(trait)),
        note: [reached ? `${count} reaches ${breakpoints[reached - 1]}` : `${count} of the ${breakpoints[0] || "?"} it needs`, next ? `${next - count} more for ${next}` : ""].filter(Boolean).join(" · "),
      });
      return `<span class="trait ${reached ? "top" : ""}" ${tip}>${icon ? `<img src="${esc(icon)}" alt="">` : ""}${count}${next ? `/${next}` : ""} ${esc(traitName(trait))}</span>`;
    })
    .join("");
  // A carry's items come first: they decide the comp, and a tank takes what is left.
  const offered = (items) =>
    items
      .map((item) => `<span class="emblem ${selected.includes(item) ? "on" : ""} ${barred(item)}" data-select-item="${esc(item)}" ${dragged(item)} ${tipOf(itemName(item), offer(item, selected.includes(item) ? "Click to unselect it." : "Click to select it: an item you have or expect."))}>${itemIcon(item)}</span>`)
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
        <span class="note" id="save-state">${esc(boardsProblem())}</span></div>
      <div>${saved || `<span class="note">No saved board yet.</span>`}</div>`
    : "";
  const cut = units.length > TEAM_PLACES ? `the first ${TEAM_PLACES} of ${units.length} units` : `${units.length} units`;
  const full = picked && kitOf(picked).items.length >= UNIT_ITEMS;
  const giving = picked ? `<p class="note giving">${esc(full ? `${unitName(picked)} holds ${UNIT_ITEMS} items. Take one off to give another.` : `Click an item to give it to ${unitName(picked)}.`)}</p>` : "";
  return `<div id="sheet" class="${picked ? "picking" : ""}">
    <header><div class="title">${MAXIMIZE}<h1>Planner</h1>
      ${hasTeamCodes() ? `<button id="copy-plan" ${tipOf(teamCodeOf(units), cut)}>Copy team code</button>` : ""}
      ${location.protocol === "file:" ? "" : `<button id="copy-link" ${units.length ? "" : "disabled"} ${tipOf("The page's address names this board, with its items, star levels and emblems. Whoever opens it gets the board.")}>Copy link</button>`}
      <button id="undo-plan" ${undoable() ? "" : "disabled"} ${tipOf("Take back the last change to the board, its items or its emblems. Ctrl+Z does the same.")}>Undo</button>
      <button id="clear-plan" ${tipOf("Take every unit off the board.")}>Clear</button>${
        boardComp ? `<button id="open-comp" data-open="${boardComp.id}" ${tipOf(`The board holds ${boardComp.core.filter((id) => units.includes(id)).length} of the ${boardComp.core.length} core units of ${nameOf(boardComp)}.`, "Click to open its page.")}>Open ${esc(nameOf(boardComp))}</button>` : ""
      }</div>
      <p class="stats">${units.length} unit${units.length === 1 ? "" : "s"} on the board. ${units.length ? "Drag a unit to place it, and click it to set its items." : "Click a unit in the roster to add it, or type its name and press Enter."}</p></header>
    <div class="flow">
      ${section("Board", `<div class="planner-box"><div class="board planner-board" ${tipOf("The front row is at the top.")}>${hexes}</div>${pickedHtml(units)}</div>`)}
      ${section("Traits", `<div><div class="row">${traits || `<span class="note">no unit on the board</span>`}</div>${starNote}</div>`, { width: "wraps" })}
      ${itemRow ? section("Items", `<div>${giving}${itemRow}</div>`, { width: "wraps wide", info: "Items you have or expect, on no unit in particular, each kind with its most held first.\nWith a unit of the board picked, a click gives the item to that unit.\nTank: the recipe has a defensive component and no offensive one. Carry: every other item.\nA selected item brings forward the comps that build it and the units that hold it." }) : ""}
      ${section("Emblems", `<div class="row emblems">${emblemRow || `<span class="note">This set's data names no emblem.</span>`}</div>`, { width: "wraps" })}
      ${boardComp && augmentsHtml(boardComp) ? section("Augments", `<div><span class="note">${esc(nameOf(boardComp))}</span>${augmentsHtml(boardComp)}</div>`, { info: AUGMENTS_INFO }) : ""}
      ${fielded ? section("On the board", `<div>${fielded}</div>`, { info: "Each unit on the board, with the items it holds most on real boards and the comps it carries, tanks or holds items for.\nClick an item to give it to the unit. Click a comp to put its core on the board." }) : ""}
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
  if (!Object.values(board).includes(state.plannedUnit)) state.plannedUnit = null;
  keepAddress();
  redraw(el("roster"), () => (el("roster").innerHTML = rosterHtml(board)));
  redraw(el("detail"), () => (el("detail").innerHTML = plannerHtml(board)));
  fitWidth();
}

export function startPlanner() {
  document.addEventListener("keydown", (event) => {
    if (state.view === "planner" && state.plannedUnit && ["Delete", "Backspace"].includes(event.key) && !event.target.matches("input, select, textarea")) {
      event.preventDefault();
      togglePlanned(state.plannedUnit);
    }
    if (state.view !== "planner" || !(event.ctrlKey || event.metaKey) || event.shiftKey || event.key !== "z" || event.target.matches("input, textarea")) return;
    event.preventDefault();
    undoPlanner();
  });
  el("detail").addEventListener("click", (event) => {
    if (state.view !== "planner") return;
    const hex = event.target.closest(".planner-board .hex[data-unit]");
    const picked = state.plannedUnit;
    const offered = event.target.closest("[data-drag-item]");
    const given = event.target.closest("[data-give]");
    if (hex) {
      state.plannedUnit = hex.dataset.unit === picked ? null : hex.dataset.unit;
      renderPlanner();
    } else if (given) {
      giveItem(given.dataset.giveTo, given.dataset.give);
    } else if (event.target.closest("[data-take]")) {
      takeItem(picked, Number(event.target.closest("[data-take]").dataset.take));
    } else if (event.target.closest("[data-stars]")) {
      setStars(picked, Number(event.target.closest("[data-stars]").dataset.stars));
    } else if (event.target.closest("#take-off")) {
      togglePlanned(picked);
    } else if (picked && offered) {
      giveItem(picked, offered.dataset.dragItem);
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
      const comp = compOf(event.target.closest("[data-plan-comp]").dataset.planComp);
      addPlanned(comp.core, comp);
    } else if (event.target.closest("[data-picks]")) {
      const picked = event.target.closest("[data-picks]").dataset;
      addPlanned(picked.picks.split(","), compOf(picked.picksComp));
    } else if (event.target.closest("[data-pick]")) {
      togglePlanned(event.target.closest("[data-pick]").dataset.pick);
    } else if (event.target.closest("#undo-plan")) {
      undoPlanner();
    } else if (event.target.closest("#clear-plan")) {
      clearPlanner();
    } else if (event.target.closest("#copy-link")) {
      copyText(location.href).then(() => {
        const button = el("copy-link");
        if (button) button.textContent = "Copied";
      });
    } else if (event.target.closest("#copy-plan")) {
      copyText(teamCodeOf(Object.values(plannerBoard()))).then(() => {
        const button = el("copy-plan");
        if (button) button.textContent = "Copied";
      });
    }
  });
}
