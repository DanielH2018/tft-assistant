// The reader's edits: reading them from the server, and saving them.

import { snap } from "js/state.js";
import { render } from "js/views.js";

// What the reader has written about each comp of this set, as comp id → field → text. It stays
// null on a page no server keeps edits for, such as one opened from a file, and the page then
// shows nothing to edit. Every snapshot of a page is of one set, so one request covers them all.
// It holds a change from the moment the reader makes it, before the server has it.
export let edits = null;
const write = (compId, field, text) => (edits[compId] = { ...edits[compId], [field]: text });

// The name a comp goes by: the one the reader gave it, or else the one the analysis derived.
export const nameOf = (comp) => (edits && edits[comp.id] && edits[comp.id].name) || comp.name;

const editsOf = () => `api/edits/${snap().selection.set}`;
// Every map below but `lines` is by "comp id field".
const keyOf = (compId, field) => `${compId} ${field}`;
// The texts the server may hold for a field: first the one it last told the page of, then the last
// ones the page sent that have no clear answer. A field with no entry was empty.
const seen = new Map();
const seenOf = (key) => seen.get(key) || [""];

export function loadEdits() {
  fetch(editsOf())
    .then((reply) => (reply.ok ? reply.json() : null))
    .then((found) => {
      if (!found) return;
      for (const [compId, fields] of Object.entries(found)) for (const [field, text] of Object.entries(fields)) seen.set(keyOf(compId, field), [text]);
      edits = found;
      addEventListener("pagehide", sendWaiting);
      render();
    })
    .catch(() => {});
}

// Why the last save of a field failed, as the line the page shows beside it; empty when it did not.
const problems = new Map();
export const problemOf = (compId, field) => (problems.has(keyOf(compId, field)) ? `not saved: ${problems.get(keyOf(compId, field))}` : "");

// Saves are numbered as they are asked for. `newest` is the number of a field's last save, and
// `refused` the last number asked for when another page's change of the field came to light: every
// save up to that one was built on the text the change replaced.
let asked = 0;
const newest = new Map();
const refused = new Map();
const isRefused = (key, number) => number <= (refused.get(key) || 0);
// The `undone` calls of failed saves whose change a later save of the field still holds.
const owed = new Map();
// The last save of each comp, by comp id. The saves of one comp run one at a time, so each knows
// what the one before it wrote.
const lines = new Map();
// The saves that wait for the one before them, as { compId, fields, number }.
const waiting = new Set();

const TIMEOUT = 15_000;
// The browser finishes a request with `keepalive` after the page closes, and takes no larger one.
const KEEPALIVE_BYTES = 60_000;
const CONFLICT = "another page changed this first";

// Asks the server to save the fields, and notes that it may hold them from here on.
function request(compId, fields) {
  const body = JSON.stringify(Object.fromEntries(Object.entries(fields).map(([field, text]) => [field, { text, seen: seenOf(keyOf(compId, field)) }])));
  const keepalive = new Blob([body]).size < KEEPALIVE_BYTES;
  for (const [field, text] of Object.entries(fields)) {
    const [known, ...unanswered] = seenOf(keyOf(compId, field));
    seen.set(keyOf(compId, field), [known, ...unanswered.slice(-1), text]);
  }
  return fetch(`${editsOf()}/${compId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body, keepalive, signal: AbortSignal.timeout(TIMEOUT) });
}
const mayStand = ({ compId, fields, number }) => !Object.keys(fields).some((field) => isRefused(keyOf(compId, field), number));

// A page that closes cannot wait for an answer, so each comp's waiting saves go out as one.
function sendWaiting() {
  const last = new Map();
  for (const save of [...waiting].filter(mayStand)) last.set(save.compId, { ...last.get(save.compId), ...save.fields });
  for (const [compId, fields] of last) request(compId, fields).catch(() => {});
}

// Sends one save. Throws the reason when the server did not take it.
async function send(save) {
  const { compId, fields } = save;
  waiting.delete(save);
  if (!mayStand(save)) throw new Error(CONFLICT);
  let held = null;
  let problem = "the server did not answer";
  try {
    const reply = await request(compId, fields);
    if (reply.ok) [held, problem] = [fields, ""];
    else if (reply.status === 409) [held, problem] = [await reply.json(), CONFLICT];
    else problem = `the server answered ${reply.status}`;
  } catch {
    // `problem` says it already.
  }
  for (const field of Object.keys(fields)) {
    if (held) seen.set(keyOf(compId, field), [held[field]]);
    if (problem === CONFLICT) refused.set(keyOf(compId, field), asked);
  }
  if (problem) throw new Error(problem);
}

// Saves fields of one comp's edit in one request. `edits` changes at once, and `draw` draws it.
// The server takes the save only when it holds a text this page has seen. Another page's text is
// not merged with the reader's: a note and a saved board are named by their place in a list,
// which the other page may have moved. A save that fails puts back what the server holds, calls
// `undone` to keep what the reader typed, with whether another page's change is the reason, and
// draws again. `problemOf` then says why. A failed save puts nothing back while a later save of its
// first field stands: that one was built on it.
export async function putEdits(compId, fields, draw, undone = () => {}) {
  const number = ++asked;
  const first = keyOf(compId, Object.keys(fields)[0]);
  for (const [field, text] of Object.entries(fields)) {
    newest.set(keyOf(compId, field), number);
    problems.delete(keyOf(compId, field));
    write(compId, field, text);
  }
  const save = { compId, fields, number };
  waiting.add(save);
  const saved = (lines.get(compId) || Promise.resolve()).then(() => send(save));
  lines.set(compId, saved.catch(() => {}));
  draw();
  try {
    await saved;
  } catch (error) {
    for (const field of Object.keys(fields)) {
      const key = keyOf(compId, field);
      problems.set(key, error.message);
      // A later save that still stands holds the reader's newer text.
      if (newest.get(key) === number || isRefused(key, newest.get(key))) write(compId, field, seenOf(key)[0]);
    }
    owed.set(first, [...(owed.get(first) || []), undone]);
    if (newest.get(first) === number || isRefused(first, newest.get(first))) {
      for (const call of owed.get(first)) call(error.message === CONFLICT);
      owed.delete(first);
    }
    draw();
    return;
  }
  owed.delete(first);
  // An earlier save of the field can fail after this one was asked for, and this one holds its change.
  const mended = Object.keys(fields).filter((field) => problems.delete(keyOf(compId, field)));
  if (mended.length) draw();
}
export const putEdit = (compId, field, text, draw, undone) => putEdits(compId, { [field]: text }, draw, undone);
