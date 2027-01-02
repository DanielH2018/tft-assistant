// The game view: one comp at a glance, in a window of its own beside a running game. It shows what
// the reader chose before the game, and nothing in it follows the game.

import { keepAddress } from "js/address.js";
import { hexRows } from "js/boards.js";
import { compsPassing, isListed } from "js/comp-list.js";
import { flexHtml } from "js/comp-page.js";
import { earlyLines, earlyTiles, EARLY_STAGES, ownEarly } from "js/early-boards.js";
import { nameOf } from "js/edits.js";
import { floatHtml, isFloating, openFloating } from "js/floating.js";
import { el, esc, redraw, tipOf } from "js/html.js";
import { hasTeamCodes, itemName, openedComp } from "js/lookups.js";
import { planLines } from "js/notes.js";
import { onPhone, openPage } from "js/phone.js";
import { pinHtml, pinnedComps } from "js/pins.js";
import { placesOf } from "js/positions.js";
import { savedBoards } from "js/saved-boards.js";
import { state } from "js/state.js";
import { copyFrom, teamCode, teamUnits, togglePick } from "js/team.js";
import { itemIcon, tierMark, unitTile, unitTip } from "js/tiles.js";
import { render, setView } from "js/views.js";

// A narrow window shows one level and one stage at a time: the ones clicked last. `gameLine` is which
// of the comp's ways through the early levels the boards follow. `gameFind` is what the reader typed to
// find a comp, and null while the list of comps is closed.
Object.assign(state, { gameLevel: null, gameStage: null, gameLine: 0, gameFind: null });

const WINDOW = "popup,width=1200,height=900";
const gameAddress = () => `?${new URLSearchParams({ view: "game", comp: state.comp })}`;
// Opens the open comp's game view. A browser keeps one window of this name, so another comp's game view
// takes the place of the last one. A phone has no second window and opens it in the page's place.
export function openGameView() {
  if (onPhone()) openPage(() => setView("game"));
  else open(gameAddress(), "tft-game-view", WINDOW);
}
export const floatGameView = () => openFloating(gameAddress());

const HELD = 3;
const heldBy = (comp) => Object.fromEntries(comp.key_units.map(({ unit, build }) => [unit, { items: build.slice(0, HELD).map(({ item }) => item) }]));

function teamHtml(comp) {
  const builds = new Map(comp.key_units.map(({ unit, build }) => [unit, build]));
  const item = ({ item, critical }) => `<span class="${critical ? "critical" : ""}">${itemIcon(item, { note: critical ? "Critical for this unit." : "" })}</span>`;
  return teamUnits(comp)
    .map((id) => `<span class="game-unit">${unitTile(id, "l", { threeStar: comp.three_stars.includes(id) })}<span class="game-items">${(builds.get(id) || []).map(item).join("")}</span></span>`)
    .join("");
}

const choice = (what, value, label, on) => `<button class="${on ? "on" : ""}" aria-pressed="${on}" data-game-${what}="${esc(value)}">${esc(label)}</button>`;
// Cells side by side, as [key, heading, content], and the buttons that pick one of them in a narrow window.
function cellsHtml(what, cells, picked) {
  const shown = cells.some(([key]) => String(key) === picked) ? picked : String(cells[0]?.[0]);
  const buttons = cells.map(([key, heading]) => choice(what, key, heading, String(key) === shown));
  return `<div class="stat-kinds game-picks">${buttons.join("")}</div>
    <div class="game-cells">${cells.map(([key, heading, content]) => `<div class="game-cell ${String(key) === shown ? "on" : ""}"><h3>${esc(heading)}</h3>${content}</div>`).join("")}</div>`;
}

// The boards of the early levels, the reader's own where they saved one, then what comes in and goes
// out above the comp's usual level.
function levelsHtml(comp, lines) {
  const line = lines[state.gameLine] || lines[0];
  const early = EARLY_STAGES.flatMap(([stage, levels]) =>
    levels.map((level) => {
      const own = ownEarly(comp, stage, level);
      const tiles = own < 0 ? earlyTiles(line.levels[level], line.holds, "m") : earlyTiles(Object.values(savedBoards(comp.id)[own].units), {}, "m");
      return [level, `Level ${level}`, `<div class="game-board">${tiles}</div>${own < 0 ? "" : `<span class="note">yours</span>`}`];
    }),
  );
  const row = (label, shifts) => (shifts.length ? `<div class="game-shift"><span class="note">${label}</span>${shifts.map(({ unit }) => unitTile(unit, "m")).join("")}</div>` : "");
  const late = comp.level_ups.filter(({ adds, drops }) => adds.length || drops.length).map(({ level, adds, drops }) => [level, `Level ${level}`, row("in", adds) + row("out", drops)]);
  return cellsHtml("level", [...early, ...late], state.gameLevel);
}

// The comp's notes: a line that opens on a stage, such as "Stage 3: roll", stands under that stage.
const STAGED = /^(stage \d+)[^:]*:\s*(.+)$/i;
function planHtml(comp) {
  const stages = new Map();
  const others = [];
  for (const { text } of planLines(comp)) {
    const [, named, advice] = text.match(STAGED) || [];
    if (!named) others.push(text);
    else {
      const stage = `Stage ${named.split(" ")[1]}`;
      stages.set(stage, [...(stages.get(stage) || []), advice]);
    }
  }
  const list = (texts) => `<ul class="plan">${texts.map((text) => `<li>${esc(text)}</li>`).join("")}</ul>`;
  const cells = [...stages].sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true })).map(([stage, texts]) => [stage, stage, list(texts)]);
  return list(others) + (cells.length ? `<div>${cellsHtml("stage", cells, state.gameStage)}</div>` : "");
}

const compButton = (comp) => `<button class="plays ${comp.id === state.comp ? "on" : ""}" data-game-comp="${comp.id}">${tierMark(comp)}${esc(nameOf(comp))}</button>`;
// The pinned comps, and the list that finds any other. A reader who pinned none learns how.
function switcherHtml() {
  const pins = pinnedComps();
  const open = state.gameFind !== null;
  const found = open ? compsPassing([state.gameFind]).filter((comp) => state.gameFind || isListed(comp)) : [];
  return `<nav><span id="game-pins" ${tipOf("The comps you pinned. The keys 1 to 9 open them.")}>${pins.map(compButton).join("")}</span>
      ${pins.length ? "" : `<span class="note">Pin the comps you may play, and they stand here.</span>`}
      <button class="${open ? "on" : ""}" aria-expanded="${open}" data-game-all>All comps</button></nav>
    ${open ? `<div class="game-all"><input id="game-find" type="search" placeholder="name, unit, trait or item" autocomplete="off" value="${esc(state.gameFind)}">${found.map(compButton).join("") || `<span class="note">No comp matches.</span>`}</div>` : ""}`;
}

const part = (name, title, content, more = "") => `<div class="game-part" data-part="${name}"><h2>${title}${more}</h2>${content}</div>`;
function gameHtml(comp) {
  const lines = earlyLines(comp);
  const ways = lines.length > 1 ? `<span class="stat-kinds" ${tipOf("Ways through the early levels. The comp's page says how they are derived.")}>${lines.map((_, at) => choice("line", at, `Way ${at + 1}`, at === (lines[state.gameLine] ? state.gameLine : 0))).join("")}</span>` : "";
  const take = comp.take.map((id) => `<span class="game-take">${itemIcon(id)}${esc(itemName(id))}</span>`).join("");
  const places = hexRows(placesOf(comp), { named: true, kit: heldBy(comp), more: (_, id) => (id ? unitTip(id) : "") });
  return `${switcherHtml()}
    <header>${tierMark(comp)}<h1>${esc(nameOf(comp))}</h1>${pinHtml(comp)}<span class="note">${esc(comp.style)}</span>
      ${hasTeamCodes() ? `<button data-game-copy ${tipOf("Paste it into the game's Team Planner, which can then mark these units in your shop.")}>Copy team code</button>` : ""}
      ${floatHtml()}${isFloating() ? "" : "<button data-game-leave>Full page</button>"}</header>
    ${part("team", "Team", `<div class="row">${teamHtml(comp)}</div>`)}
    ${part("take", "Take first", `<div class="row">${take}</div>`)}
    ${comp.flex.length ? part("flex", "Flex", `<div class="row">${flexHtml(comp)}</div>`) : ""}
    ${part("places", "Positions", `<div class="board">${places}</div>`)}
    ${part("levels", "Boards by level", levelsHtml(comp, lines), ways)}
    ${part("plan", "Plan", planHtml(comp))}`;
}

export function renderGame() {
  const comp = openedComp();
  redraw(el("game"), () => (el("game").innerHTML = comp ? gameHtml(comp) : `<p class="empty">This page holds no comp yet.</p>`));
}

export function startGameView() {
  document.body.classList.toggle("floating", isFloating());
  el("game").addEventListener("click", (event) => {
    const button = event.target.closest("button, [data-flex]");
    if (!button) return;
    const { flex, gameLevel, gameStage, gameLine, gameComp } = button.dataset;
    if (button.matches("[data-game-leave]")) return openPage(() => setView("comps"));
    if (button.matches("[data-float]")) return floatGameView();
    if (button.matches("[data-game-copy]")) return copyFrom(button, teamCode(openedComp()));
    if (button.matches("[data-game-all]")) state.gameFind = state.gameFind === null ? "" : null;
    if (gameComp) {
      Object.assign(state, { comp: gameComp, gameLine: 0, gameFind: null });
      keepAddress();
    }
    if (flex) togglePick(openedComp(), flex);
    if (gameLevel) state.gameLevel = gameLevel;
    if (gameStage) state.gameStage = gameStage;
    if (gameLine) state.gameLine = Number(gameLine);
    render();
    if (button.matches("[data-game-all]")) el("game-find")?.focus();
  });
  el("game").addEventListener("input", (event) => {
    state.gameFind = event.target.value;
    render();
  });
}
