// The planner boards the server keeps.

import { miniBoardHtml } from "js/boards.js";
import { EARLY_STAGES, ownEarly } from "js/early-boards.js";
import { edits, nameOf, problemOf, putEdits } from "js/edits.js";
import { el, esc, tipOf } from "js/html.js";
import { compOf } from "js/lookups.js";
import { openPlanner, plannerBoard, plannerEmblems } from "js/planner-board.js";
import { snap, state } from "js/state.js";
import { render } from "js/views.js";

// A saved board is a planner board with a name and a stage, kept by the server in the `boards`
// field of the comp it is attached to, or of NO_COMP when it is attached to none. A board saved
// under the name and stage of another of its comp replaces it.
const NO_COMP = "0000000000";
export const STAGES = ["", "Stage 2", "Stage 3", "Stage 4", "Late"];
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
export function allSaved() {
  const known = new Set(snap().comps.map((comp) => comp.id));
  return Object.keys(edits || {})
    .filter((id) => id === NO_COMP || known.has(id))
    .sort((a, b) => Number(a === NO_COMP) - Number(b === NO_COMP))
    .flatMap((id) => savedBoards(id).map((board, place) => [id, place, board]));
}
const ownerOf = (compId) => (compId === NO_COMP ? "no comp" : compOf(compId) ? nameOf(compOf(compId)) : "a comp of another patch");
// Why the last change of each comp's saved boards was not kept, for the line beside the Save button.
export const boardsProblem = () =>
  Object.keys(edits || {})
    .filter((id) => problemOf(id, "boards"))
    .map((id) => `Boards of ${ownerOf(id)} ${problemOf(id, "boards")}.`)
    .join(" ");
function putBoards(compId, boards) {
  putEdits(compId, { boards: boards.length ? JSON.stringify(boards) : "" }, render);
}
function savePlanned() {
  // The form offers the comps of the open patch, so a comp only another patch has reads "no comp".
  const compId = compOf(state.saveComp) ? state.saveComp : NO_COMP;
  const entry = { name: state.saveName.trim() || "Board", stage: state.saveStage, units: plannerBoard(), emblems: plannerEmblems() };
  const boards = savedBoards(compId).filter((board) => board.name !== entry.name || board.stage !== entry.stage);
  putBoards(compId, [...boards, entry]);
}
function loadSaved(compId, place) {
  const board = savedBoards(compId)[place];
  if (!board) return;
  openPlanner(board.units, board.emblems || {}, { name: board.name, stage: board.stage || "", compId: compId === NO_COMP ? null : compId });
}
export function startSavedBoards() {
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
