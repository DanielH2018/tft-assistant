// The reader's edits: reading them from the server, and saving them.

import { snap } from "js/state.js";
import { render } from "js/views.js";

// What the reader has written about each comp of this set, as comp id → field → text. It stays
// null on a page no server keeps edits for, such as one opened from a file, and the page then
// shows nothing to edit. Every snapshot of a page is of one set, so one request covers them all.
export let edits = null;
// What the page last read from the server or wrote there, in the shape of `edits`. A caller may put
// a change in `edits` before it is saved, and never in here.
let kept = {};
const textIn = (all, compId, field) => (all[compId] || {})[field] || "";
const changedIn = (found, compId, field) => textIn(found, compId, field) !== textIn(kept, compId, field);

const editsOf = () => `api/edits/${snap().selection.set}`;
const answered = (reply) => {
  if (!reply.ok) throw new Error(`the server answered ${reply.status}`);
  return reply;
};
const readEdits = () => fetch(editsOf()).then(answered).then((reply) => reply.json());
function show(found) {
  kept = { ...found };
  edits = { ...found };
  render();
}

// Reads and saves run one at a time, in the order they were asked for.
let queue = Promise.resolve();
function inTurn(work) {
  const done = queue.then(work);
  queue = done.catch(() => {});
  return done;
}
// The newest save of each field that has not ended, by "comp id field".
const newest = new Map();
// How often the page met a change another page made. A save asked for before such a change was built
// on the text the change replaced, so it must not run after it.
let conflicts = 0;
const CONFLICT = "another page changed this first";

export function loadEdits() {
  inTurn(() => readEdits().then(show)).catch(() => {});
}

// The name a comp goes by: the one the reader gave it, or else the one the analysis derived.
export const nameOf = (comp) => (edits && edits[comp.id] && edits[comp.id].name) || comp.name;

// Saves fields of a comp's edit in one request, and keeps the page's copy in step. The save fails,
// and the page shows the server's copy, when another page changed one of the fields first. It is
// not merged and tried again: a note and a saved board are named by their place in a list, which
// the other page may have moved.
export function putEdits(compId, fields) {
  const names = Object.keys(fields);
  const asked = conflicts;
  const save = {};
  for (const field of names) newest.set(`${compId} ${field}`, save);
  return inTurn(async () => {
    try {
      if (conflicts !== asked) throw new Error(CONFLICT);
      const found = await readEdits();
      if (names.some((field) => changedIn(found, compId, field))) {
        conflicts += 1;
        show(found);
        throw new Error(CONFLICT);
      }
      const sent = { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields) };
      await fetch(`${editsOf()}/${compId}`, sent).then(answered);
      // Only these fields: a change of another field that `found` holds is not on the page yet, and
      // the next save of that field has to meet it.
      kept[compId] = { ...kept[compId], ...fields };
    } finally {
      for (const field of names) {
        // A field with a later save waiting keeps the text that save sends.
        if (newest.get(`${compId} ${field}`) !== save) continue;
        newest.delete(`${compId} ${field}`);
        edits[compId] = { ...edits[compId], [field]: textIn(kept, compId, field) };
      }
    }
  });
}
export const putEdit = (compId, field, text) => putEdits(compId, { [field]: text });
