// What the reader has written about the comps, as the server keeps it.

import { snap } from "js/state.js";
import { render } from "js/views.js";

// What the reader has written about each comp of this set, as comp id → field → text. It stays
// null on a page no server keeps edits for, such as one opened from a file, and the page then
// shows nothing to edit. Every snapshot of a page is of one set, so one request covers them all.
export let edits = null;
const editsOf = () => `api/edits/${snap().selection.set}`;
export function loadEdits() {
  fetch(editsOf())
    .then((reply) => (reply.ok ? reply.json() : null))
    .then((found) => {
      if (!found) return;
      edits = found;
      render();
    })
    .catch(() => {});
}

// The name a comp goes by: the one the reader gave it, or else the one the analysis derived.
export const nameOf = (comp) => (edits && edits[comp.id] && edits[comp.id].name) || comp.name;

// Saves fields of a comp's edit in one request, and keeps the page's copy in step.
export function putEdits(compId, fields) {
  const sent = { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields) };
  return fetch(`${editsOf()}/${compId}`, sent).then((reply) => {
    if (!reply.ok) throw new Error(`the server answered ${reply.status}`);
    edits[compId] = { ...edits[compId], ...fields };
  });
}
export const putEdit = (compId, field, text) => putEdits(compId, { [field]: text });
