// The notes on a comp's page.

import { edits, mayHold, problemOf, putEdits } from "js/edits.js";
import { el, esc, pct, redraw, tipOf } from "js/html.js";
import { holdersOf, openedComp, unitOf } from "js/lookups.js";
import { snap, state } from "js/state.js";

// The notes a comp starts with, as [kind, line]: the advice of its guide, then a line for each
// thing the comp's own numbers can say:
// the components to take, who holds the carry's items until the carry arrives, when to roll, and
// where boards end. The kind names a line across builds, while its words change with the data.
function proposedPlan(comp) {
  const names = (ids) => ids.map((id) => unitOf(id).name).join(", ");
  const carry = comp.carries[0];
  const holders = carry ? holdersOf(carry).slice(0, 3) : [];
  const ends = comp.levels.filter(([, share]) => share >= 0.15).sort((a, b) => b[1] - a[1]);
  const guide = comp.guide || { priority: [], stages: [] };
  return [
    ["guide-tips", guide.tip],
    ...(guide.stages || []).map(([stage, advice]) => [`guide-${stage.toLowerCase().replace(/\W+/g, "-")}`, `${stage}: ${advice}`]),
    ["guide-augments", guide.priority.length && `Take ${guide.priority.join(", then ")} augments.`],
    ["take", comp.take.length && `Take ${comp.take.map((id) => (snap().items[id] || { name: id }).name).join(", ")} first.`],
    ["holders", holders.length && `Until ${unitOf(carry).name} arrives, ${names(holders)} can hold its items.`],
    [
      "roll",
      comp.three_stars.length
        ? `Roll at level ${comp.roll_level} for 3-star ${names(comp.three_stars)}.`
        : `Level to ${comp.roll_level} before rolling.`,
    ],
    ["ends", ends.length && `Full boards end at ${ends.map(([level, share]) => `level ${level} (${pct(share)})`).join(" or ")}.`],
  ].filter(([, line]) => line);
}

// What the reader changed in a comp's notes: lines of their own, the derived lines they removed,
// and the derived lines they reworded. The `plan` field of the comp's edit holds it as JSON.
// Two older forms are read as lines of the reader's own: a `plan` of plain text, and the free
// text of the `notes` field, which the next save moves into `plan`. Every save empties that field
// until the server is known to hold none.
const textLines = (text) => (text || "").split("\n").map((line) => line.trim()).filter(Boolean);
function ownPlan(comp) {
  const edit = (edits && edits[comp.id]) || {};
  const before = textLines(edit.notes);
  const none = { own: [], hidden: [], changed: {} };
  try {
    const kept = JSON.parse(edit.plan || "{}");
    if (kept && typeof kept === "object" && !Array.isArray(kept)) {
      const mine = { ...none, ...kept };
      return { ...mine, own: [...mine.own, ...before] };
    }
  } catch {
    // Plain text from before the notes had lines.
  }
  return { ...none, own: [...textLines(edit.plan), ...before] };
}

// The plan's lines in order: the reader's own, then each derived line they left in, in their
// words where they reworded it. A line's key says which it is: `own:2` or a derived line's kind.
function planLines(comp) {
  const mine = ownPlan(comp);
  const own = mine.own.map((text, at) => ({ key: `own:${at}`, text }));
  const derived = proposedPlan(comp)
    .filter(([kind]) => !mine.hidden.includes(kind))
    .map(([kind, text]) => ({ key: kind, text: mine.changed[kind] || text }));
  return [...own, ...derived];
}

// Sets the line with this key to `text`, or removes it when `text` is empty. A derived line that
// goes back to its own words is no longer a change.
function withPlanLine(comp, key, text) {
  const mine = ownPlan(comp);
  const own = [...mine.own];
  const hidden = mine.hidden.filter((kind) => kind !== key);
  const changed = { ...mine.changed };
  if (key.startsWith("own:")) {
    const at = Number(key.slice(4));
    if (text) own[at] = text;
    else own.splice(at, 1);
  } else {
    delete changed[key];
    const derived = new Map(proposedPlan(comp)).get(key);
    if (!text) hidden.push(key);
    else if (text !== derived) changed[key] = text;
  }
  return { own, hidden, changed };
}

const PENCIL = `<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M10.6 2.4 13.6 5.4 5.4 13.6 2 14 2.4 10.6Z"/><path d="M9 4 12 7"/></svg>`;
const PLAN_LINE = 600;
// The line being reworded, as { comp, key, was, text }: its words before, and what is typed so far.
let planEditing = null;
// What stands in each comp's "Add a note" box, by comp id.
const drafts = new Map();
const giveBack = (compId, text) => drafts.set(compId, [drafts.get(compId), text].filter(Boolean).join(" "));
// Closes the box of the line being reworded. Words the reader changed go in that comp's "Add a note".
function closeEditing() {
  if (planEditing && planEditing.text !== planEditing.was) giveBack(planEditing.comp, planEditing.text);
  planEditing = null;
}

// Every line is in one list. On a page a server keeps edits for, a box above the list adds a
// line on Enter, and each line has a button to reword it and one to remove it.
export function planHtml(comp) {
  const mine = ownPlan(comp);
  const line = ({ key, text }) => {
    if (!edits) return `<li>${esc(text)}</li>`;
    if (planEditing && planEditing.comp === comp.id && planEditing.key === key) {
      return `<li><input class="plan-edit" data-plan-key="${key}" value="${esc(planEditing.text)}" maxlength="${PLAN_LINE}" ${tipOf("Enter keeps the change. Escape leaves the line as it was.")}></li>`;
    }
    return `<li><span>${esc(text)}</span><button data-plan-edit="${key}" data-tip="Reword this line" aria-label="Reword this line">${PENCIL}</button><button data-plan-remove="${key}" data-tip="Remove this line">×</button></li>`;
  };
  const entry = edits
    ? `<input id="plan-entry" maxlength="${PLAN_LINE}" placeholder="Add a note" value="${esc(drafts.get(comp.id) || "")}" ${tipOf("Enter adds the note to the top of the list.")}>`
    : "";
  const restore =
    edits && (mine.hidden.length || Object.keys(mine.changed).length)
      ? `<button id="plan-restore" ${tipOf("Bring back the derived lines you removed or reworded. Your own lines stay.")}>Restore the derived lines</button>`
      : "";
  return `<div class="notes plan-box">${entry}<ul class="plan">${planLines(comp).map(line).join("")}</ul>
    <p class="note">${restore}<span class="edit-state">${esc(problemOf(comp.id, "plan"))}</span></p></div>`;
}

// The box after a failed save put other lines in place, on the line that has the words it was opened
// on. When no line has them, or `conflict` says another page's change moved the lines, the box closes
// and the reader's words go in "Add a note".
function reopened(comp, box, conflict) {
  const lines = conflict ? [] : planLines(comp).filter((line) => line.text === box.was);
  const line = lines.find(({ key }) => key === box.key) || lines[0];
  if (line) return { ...box, key: line.key };
  if (box.text !== box.was) giveBack(comp.id, box.text);
  return null;
}

// Saves the reader's changes to the plan and draws the plan again. A plan with no change left
// is saved as nothing, so the comp's edit holds no `plan` at all. When the save fails, `typed` goes
// back in the box it came from: the box of the line `reworded` names, or else "Add a note".
function savePlan(comp, mine, { typed = "", reworded = null, focus = "" } = {}) {
  const unchanged = !mine.own.length && !mine.hidden.length && !Object.keys(mine.changed).length;
  const moved = mayHold(comp.id, "notes") ? { notes: "" } : {};
  const undone = (conflict) => {
    if (planEditing && planEditing.comp === comp.id) planEditing = reopened(comp, planEditing, conflict);
    if (typed && reworded && !planEditing) planEditing = reopened(comp, { ...reworded, text: typed }, conflict);
    else if (typed) giveBack(comp.id, typed);
  };
  if (reworded) planEditing = null;
  else closeEditing();
  putEdits(comp.id, { plan: unchanged ? "" : JSON.stringify(mine), ...moved }, () => drawPlan(comp), undone);
  if (focus) el("detail").querySelector(focus)?.focus();
}

function drawPlan(comp) {
  const box = el("detail").querySelector(".plan-box");
  if (!box || state.view !== "comps" || state.comp !== comp.id) return;
  redraw(box, () => (box.outerHTML = planHtml(comp)));
}

export function startNotes() {
  el("detail").addEventListener("click", (event) => {
    const comp = openedComp();
    const planEdit = event.target.closest("[data-plan-edit]");
    const planRemove = event.target.closest("[data-plan-remove]");
    if (!comp) return;
    if (planEdit) {
      const key = planEdit.dataset.planEdit;
      const { text } = planLines(comp).find((line) => line.key === key);
      closeEditing();
      planEditing = { comp: comp.id, key, was: text, text };
      drawPlan(comp);
      el("detail").querySelector(".plan-edit").select();
    } else if (planRemove) savePlan(comp, withPlanLine(comp, planRemove.dataset.planRemove, ""));
    else if (event.target.closest("#plan-restore")) savePlan(comp, { ...ownPlan(comp), hidden: [], changed: {} });
  });
  el("detail").addEventListener("input", (event) => {
    if (event.target.id === "plan-entry") drafts.set(state.comp, event.target.value);
    if (event.target.classList.contains("plan-edit")) planEditing.text = event.target.value;
  });
  el("detail").addEventListener("keydown", (event) => {
    const comp = openedComp();
    const box = event.target;
    if (!comp) return;
    if (box.id === "plan-entry" && event.key === "Enter" && box.value.trim()) {
      const mine = ownPlan(comp);
      const typed = box.value.trim();
      drafts.delete(comp.id);
      savePlan(comp, { ...mine, own: [typed, ...mine.own] }, { typed, focus: "#plan-entry" });
    } else if (box.classList.contains("plan-edit") && event.key === "Enter") {
      const typed = box.value.trim();
      savePlan(comp, withPlanLine(comp, box.dataset.planKey, typed), { typed, reworded: planEditing });
    } else if (box.classList.contains("plan-edit") && event.key === "Escape") {
      planEditing = null;
      drawPlan(comp);
    }
  });
}
