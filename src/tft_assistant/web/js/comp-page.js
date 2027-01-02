// One comp's page, in the detail pane.

import { AUGMENTS_INFO, augmentsHtml } from "js/augments.js";
import { categoriesHtml } from "js/categories.js";
import { compByCarry } from "js/comp-list.js";
import { nameHtml, nameStateHtml } from "js/comp-name.js";
import { EARLY_INFO, earlyBoardsHtml } from "js/early-boards.js";
import { nameOf } from "js/edits.js";
import { delta, placementGap, trendCell, trendLine, windowText } from "js/figures.js";
import { floatHtml } from "js/floating.js";
import { floatGameView, openGameView } from "js/game-view.js";
import { showTip } from "js/hover.js";
import { el, esc, pct, redraw, tipOf } from "js/html.js";
import { fitWidth, MAXIMIZE } from "js/layout.js";
import { fullBoardRule, fullBoards, groupOf, hasTeamCodes, holdersOf, itemName, openedComp, traitName, unitOf } from "js/lookups.js";
import { planHtml } from "js/notes.js";
import { pinHtml } from "js/pins.js";
import { offeredItems } from "js/planner.js";
import { openInPlanner } from "js/planner-board.js";
import { boardHtml } from "js/positions.js";
import { compBoardsHtml } from "js/saved-boards.js";
import { section } from "js/sections.js";
import { snap, state } from "js/state.js";
import { copyFrom, pickedFlex, TEAM_PLACES, teamCode, teamUnits, togglePick } from "js/team.js";
import { itemIcon, tierMark, traitCard, unitTile } from "js/tiles.js";

const SHOWN_IN_A_GROUP = 9;
const ITEM_ROWS = 6;

function keyUnitsHtml(comp) {
  const tiles = (ids) => ids.slice(0, SHOWN_IN_A_GROUP).map((id) => unitTile(id, "s")).join("");
  const buildItem = (note) => {
    const needs = note.needs
      .map(
        (pair) =>
          `<span class="needs" data-tip="${pair.avg_together.toFixed(2)} together, ${pair.avg_apart.toFixed(2)} apart">needs ${itemIcon(pair.item)}</span>`,
      )
      .join("");
    const without = note.avg_without === null ? "every build has it" : `${note.avg_without.toFixed(2)} without`;
    const placed = `In ${pct(note.share)} of its builds. Average placement ${note.avg_with.toFixed(2)} with it, ${without}.`;
    return `<span class="build-item ${note.critical ? "critical" : ""}" ${tipOf(placed)}>
      ${itemIcon(note.item, { note: placed })}<span class="figures">${pct(note.share)}${note.critical ? `<br><b>critical</b>` : ""}</span>${needs}</span>`;
  };
  return comp.key_units
    .map(({ unit, role, build }) => {
      const holders = holdersOf(unit);
      const pivots = role === "tank" ? [] : pivotsFrom(comp, unit);
      return `<div class="key-unit"><div class="role">${esc(role)}</div>${unitTile(unit, "m")}
        <div class="uses">
          <div class="row"><span class="note">builds</span>${build.map(buildItem).join("") || "varies"}</div>
          ${holders.length ? `<div class="row"><span class="note" data-tip="Cheaper units that can hold its items, cheapest first">holders</span>${tiles(holders)}</div>` : ""}
          ${pivots.length ? `<div class="row"><span class="note" data-tip="Carries of other comps that build the same items. Click one to open its comp.">pivots</span>${pivots.join("")}</div>` : ""}
        </div>
      </div>`;
    })
    .join("");
}

// The main carries of other comps that share `unit`'s item group: where its items go if the comp is dropped.
// Each opens the most played comp it carries.
function pivotsFrom(comp, unit) {
  const carried = compByCarry();
  return (groupOf(unit)?.units ?? [])
    .filter((id) => id !== unit && !comp.core.includes(id) && carried.has(id))
    .sort((a, b) => carried.get(a).avg_placement - carried.get(b).avg_placement)
    .slice(0, SHOWN_IN_A_GROUP)
    .map((id) => {
      const target = carried.get(id);
      const note = `Carries ${nameOf(target)}: average placement ${target.avg_placement.toFixed(2)}, played ${pct(target.share)}`;
      return `<span class="pivot" data-open="${target.id}">${unitTile(id, "s", { note })}</span>`;
    });
}

let shownComp = null;
export function renderDetail() {
  showTip(null);
  const comp = openedComp();
  if (!comp) {
    el("detail").innerHTML = `<p class="empty">${MAXIMIZE} No comp matches.</p>`;
    return;
  }
  const shown = `${state.snapshot}:${comp.id}`;
  const draw = () => (el("detail").innerHTML = detailHtml(comp));
  if (shown === shownComp) redraw(el("detail"), draw);
  else draw();
  // Only an item the planner offers can be selected there, and unselected again.
  const offered = new Set(offeredItems());
  for (const icon of el("detail").querySelectorAll(".item-icon[data-item]")) {
    if (offered.has(icon.dataset.item)) icon.classList.add("plans");
  }
  fitWidth();
  if (shown !== shownComp) el("detail").scrollTop = 0;
  shownComp = shown;
}

// A comp's flex units, in the slots they take. Each package carries the key that picks it.
export function flexHtml(comp) {
  const threeStar = (id) => comp.three_stars.includes(id);
  const picked = pickedFlex(comp);
  const full = fullBoards(comp);
  const packageHtml = (p, key) => `<div class="package ${picked.has(key) ? "picked" : ""}" data-flex="${key}">${p.units.map((id) => unitTile(id, "m", { threeStar: threeStar(id) })).join("")}
        <div class="figures" ${tipOf(`On ${pct(p.share)} of the comp's full boards. Those boards place ${p.avg_placement.toFixed(2)} on average, and all its full boards ${full.avg.toFixed(2)}.`)}><b>${pct(p.share)}</b><br>${delta(p.avg_placement, full.avg)}</div></div>`;
  const cost = (p) => Math.max(...p.units.map((id) => unitOf(id).cost));
  const slotHtml = (options, slot) =>
    options
      .map((p, option) => {
        if (!option) return packageHtml(p, `${slot}.${option}`);
        const upgrade = cost(p) > cost(options[option - 1]);
        const joint = upgrade
          ? `<span class="joint" data-tip="Played until the costlier one is found">→</span>`
          : `<span class="joint" data-tip="One is played in the other's place">or</span>`;
        return joint + packageHtml(p, `${slot}.${option}`);
      })
      .join("");
  return comp.flex.map((options, slot) => `<div class="slot ${options.length > 1 ? "shared" : ""}">${slotHtml(options, slot)}</div>`).join("");
}

function detailHtml(comp) {
  const threeStar = (id) => comp.three_stars.includes(id);
  const full = fullBoards(comp);
  const team = teamUnits(comp);
  const teamNote = team.length > TEAM_PLACES ? `the first ${TEAM_PLACES} of ${team.length} units` : `${team.length} units`;
  const sharedSlots = comp.flex.some((options) => options.length > 1);
  const shift = (s) => unitTile(s.unit, "m", { note: `On ${pct(s.share)} of full boards at this level, ${pct(s.share_below)} a level below.` });
  const levelUps = comp.level_ups
    .map(
      (up) => `<div class="level-up">
        <b data-tip="${pct(up.share)} of full boards, avg ${up.avg_placement.toFixed(2)}">Level ${up.level}</b>
        ${up.adds.length ? `<div class="row">${up.adds.map(shift).join("")}</div>` : ""}
        ${up.drops.length ? `<div class="out"><span class="note">goes out</span><div class="row">${up.drops.map(shift).join("")}</div></div>` : ""}
        ${up.adds.length || up.drops.length ? "" : `<span class="note">same units</span>`}
      </div>`,
    )
    .join("");
  const tiered = comp.traits.filter((t) => t.tiers > 1);
  const top = Math.max(...tiered.map((t) => t.tier / t.tiers), 0);
  const traits = comp.traits
    .map((t) => {
      const { icon } = snap().traits[t.trait] || {};
      const full = t.tiers > 1 && t.tier / t.tiers === top;
      const tip = traitCard(t.trait, {
        count: t.units,
        units: comp.core.filter((id) => unitOf(id).traits.includes(t.trait)),
        note: `${t.units} on a usual board${t.tiers > 1 ? `, tier ${t.tier} of ${t.tiers}` : ""}`,
      });
      return `<span class="trait ${full ? "top" : ""}" ${tip}>${icon ? `<img src="${esc(icon)}" alt="">` : ""}${t.units} ${esc(traitName(t.trait))}</span>`;
    })
    .join("");
  const items = comp.items
    .slice(0, ITEM_ROWS)
    .map(
      (pick, index) => `<tr><td class="rank">${index + 1}</td><td>${itemIcon(pick.item)}</td>
        <td class="holder"><span class="joint">→</span>${unitTile(pick.holder, "s")}</td><td>${pct(pick.share)}</td>
        <td class="note">${placementGap(pick.avg_with, pick.avg_without)}</td></tr>`,
    )
    .join("");
  const spare = comp.spare
    .map(
      (found) => `<div class="row">${itemIcon(found.component)}<span class="joint">→</span>${found.uses.map((item) => `<span class="use">${itemIcon(item)} ${esc(itemName(item))}</span>`).join("")}</div>`,
    )
    .join("");
  const smallTiles = (swaps) => swaps.map((swap) => unitTile(swap.unit, "s", { note: `On ${pct(swap.share_with)} of full boards with it, ${pct(swap.share_without)} without.` })).join("");
  const onBoards = (special) => `On ${pct(special.share)} of the comp's full boards.`;
  // The snapshot gives the placement of the full boards that hold an emblem or artifact. The average of
  // all the full boards is the mean of those and the rest, weighted by the share, so the rest follows.
  const placementWithout = (special) => (special.share < 1 ? (full.avg - special.share * special.avg_placement) / (1 - special.share) : null);
  // A line for each item, in columns that line up down the section under labels written once:
  // the item and how its boards place, the unit that holds it, the items that unit also holds,
  // and the units its boards play more and less often.
  const specialRows = comp.specials
    .map(
      (special) => `<span class="part special-item" ${tipOf(onBoards(special))}>${itemIcon(special.item, { note: onBoards(special) })}<span class="row-name">${esc(itemName(special.item))}</span>
          <span class="figures">${placementGap(special.avg_placement, placementWithout(special))}</span></span>
        <span class="part">${unitTile(special.holder, "s")}<span class="row-name">${esc(unitOf(special.holder).name)}</span><span class="note">${pct(special.holder_share)}</span></span>
        <span class="part">${special.beside.map((item) => itemIcon(item)).join("")}</span>
        <span class="part">${smallTiles(special.adds)}</span>
        <span class="part">${smallTiles(special.drops)}</span>`,
    )
    .join("");
  const specials = specialRows ? `<div class="specials">${["Item", "On", "With", "In", "Out"].map((label) => `<span class="special-label">${label}</span>`).join("")}${specialRows}</div>` : "";
  const boardsNote = `<span class="info" id="full-boards" tabindex="0" ${tipOf(`The tier and these figures count every board. The style, and everything else read from the comp's boards, comes from its ${full.boards.toLocaleString()} full boards: ${fullBoardRule()}. Those place ${full.avg.toFixed(2)} on average.`, "Most of the other boards lose. They say how the comp does, not what it is.")}>i</span>`;
  return `<div id="sheet">
    <header><div class="title">${MAXIMIZE}<h1>${tierMark(comp)}${nameHtml(comp)}</h1>${pinHtml(comp)}${nameStateHtml(comp)}
      ${hasTeamCodes() ? `<button id="copy-team" ${tipOf(teamCode(comp), `${teamNote}: the core and the picked flex units`)}>Copy team code</button>` : ""}
      <button id="open-game" ${tipOf("Open this comp at a glance in a window of its own, for a second screen beside the game.", "It reads the live patch, and nothing from your game.")}>Game view</button>${floatHtml()}
      <button id="open-planner" ${tipOf("Put this board on the planner: the core and the picked flex units, where they stand here.", "It replaces the planner's working board.")}>Open in planner</button></div>
      <p class="facts"><b>${esc(comp.style)}</b> · avg <b>${comp.avg_placement.toFixed(2)}</b>${comp.avg_adjusted == null ? "" : ` <span ${tipOf("Its average placement among boards that ended at the same levels.")}>(level-adjusted <b>${comp.avg_adjusted.toFixed(2)}</b>)</span>`} · top 4 <b>${pct(comp.top4)}</b> · win <b>${pct(comp.win_rate)}</b> · play <b>${(comp.share * 100).toFixed(1)}%</b> · ${comp.boards.toLocaleString()} boards${comp.trend ? ` · <span>last ${windowText(snap().recent_days)} ${trendCell(comp)} ${trendLine(comp.trend)}</span>` : ""}${boardsNote}</p>${categoriesHtml(comp)}</header>
    <div class="flow">
      ${section("Core", `<div class="row">${comp.core.map((id) => unitTile(id, "l", { threeStar: threeStar(id) })).join("")}</div>`)}
      ${section("Traits", `<div class="row">${traits}</div>`, { width: "wraps" })}
      ${section("Flex", `<div class="row">${flexHtml(comp) || `<span class="note">no regular flex units</span>`}</div>`, {
        info: `Units the comp's boards add to its core, with the share of full boards that hold each and how those boards place, in green where they place better than all the comp's full boards. Click one to put it in the team code, or to take it out.${
          sharedSlots ? "\nUnits in one outline take one slot: a board rarely holds both. An arrow points to the costlier unit, which the cheaper one is played until." : ""
        }`,
      })}
      ${section("Level up", `<div class="levels">${levelUps || `<span class="note">no level above the usual one has enough boards</span>`}</div>`, {
        info: "The units that come in at each level above the comp's usual one. A unit comes in when its share of full boards rises 15 points from the level below, and goes out when it falls 15.\nHover a level or a unit for its figures. A higher level places better partly because only a winning player reaches it.",
      })}
    </div>
    <div class="flow">
      ${section("Key units", `<div>${keyUnitsHtml(comp) || `<span class="note">no unit holds items regularly</span>`}</div>`, {
        width: "half",
        info: "The carry, the 2nd carry and the tank, each with its commonest items and the share of its builds that hold each.\nCritical: in 70% of the unit's builds, or in 40% and builds without it place 0.4 worse.\nNeeds: the item places 0.5 better beside that one than apart.\nHolders: cheaper units that can hold its items, cheapest first.\nCorrelations, from builds of one size.",
      })}
      ${section(
        "Items",
        `<div><div class="row take"><span class="note">Priority</span>${comp.take.map((item) => itemIcon(item)).join("")}</div>
        <table class="items">${items}</table>
        ${spare ? `<div class="spare"><div class="note">the components it uses least go into</div>${spare}</div>` : ""}</div>`,
        {
          width: "narrow",
          info: "Priority: the components to take first.\nThe table lists the items the comp's units hold most, the unit that holds each, and the share of full boards where that unit has it.\navg: how full boards place where that unit has the item, against full boards where it plays without the item. Negative is better. A correlation, not an effect.\nThe last rows list the two components the comp uses least and the items built with them.",
        },
      )}
      ${
        specials
          ? section("Emblems, artifacts", `<div>${specials}</div>`, {
              width: "rest",
              info: "An emblem or artifact on 3% of the comp's full boards or more.\navg: how boards with it place against the comp's other full boards. Negative is better. A correlation, not an effect.\nItem: the emblem or artifact, and how its boards place.\nOn: the unit that holds it most, and the share of those boards where it does.\nWith: items that unit also holds.\nIn, Out: units those boards play more or less often, by 15 points.\nHover a figure or a unit for its shares.",
            })
          : ""
      }
    </div>
    ${augmentsHtml(comp) ? section("Augments", augmentsHtml(comp), { info: AUGMENTS_INFO }) : ""}
    ${section("Positioning", `<div>${boardHtml(comp)}</div>`)}
    ${section("Early boards", `<div class="early-boards">${earlyBoardsHtml(comp)}</div>`, { info: EARLY_INFO })}
    ${compBoardsHtml(comp) ? section("Saved boards", `<div class="saved-cards">${compBoardsHtml(comp)}</div>`, { info: "Boards saved from the planner for this comp.\nClick one to open it in the planner." }) : ""}
    ${section("Notes", planHtml(comp), { info: "The first lines are the advice of a published guide for the comp, where there is one: its tips, a line for each stage, and the kinds of augment to take first.\nThe lines after them come from the data. The comp's full boards say which components to take, when to roll and the levels they end at. The cheaper units that can hold its carry's items come from every board, not only this comp's.\nWhen the page can save, type a line and press Enter to add it, and use a line's buttons to reword or remove it. A derived line you leave alone keeps following the data." })}
    </div>`;
}

export function startCompPage() {
  el("detail").addEventListener("click", (event) => {
    const comp = openedComp();
    const flex = event.target.closest("[data-flex]");
    const plans = state.view === "comps" && event.target.closest(".item-icon.plans");
    if (!comp) return;
    if (flex) {
      togglePick(comp, flex.dataset.flex);
      renderDetail();
    } else if (plans) {
      openInPlanner(comp, [plans.dataset.item]);
    } else if (event.target.closest("#open-planner")) {
      openInPlanner(comp);
    } else if (event.target.closest("#open-game")) {
      openGameView();
    } else if (event.target.closest("[data-float]")) {
      floatGameView();
    } else if (event.target.closest("#copy-team")) {
      copyFrom(el("copy-team"), teamCode(comp));
    }
  });
}
