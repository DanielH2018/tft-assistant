// The reader's edits: reading them from the server, and saving them.

import { compOf } from "js/lookups.js";
import { snap } from "js/state.js";

// What the reader has written about each comp of this set, as comp id → field → text. It stays
// null on a page no server keeps edits for, such as one opened from a file, and the page then
// shows nothing to edit. Every snapshot of a page is of one set, so one request covers them all.
// It holds a change from the moment the reader makes it, before the server has it.
export let edits = null;
const write = (compId, field, text) => (edits[compId] = { ...edits[compId], [field]: text });

// The text of one field of a comp's edit, or "" when the reader wrote none.
export const editOf = (compId, field) => edits?.[compId]?.[field] || "";
// The name a comp goes by: the one the reader gave it, or else the one the analysis derived.
export const nameOf = (comp) => editOf(comp.id, "name") || comp.name;

const editsOf = () => `api/edits/${snap().selection.set}`;
// Every map below but `lines` is by "comp id field".
const keyOf = (compId, field) => `${compId} ${field}`;
// The texts the server may hold for a field and that the text on the screen was built on: first the
// one it last told the page of, then the ones the page sent since that have no clear answer. A
// field with no entry was empty.
const seen = new Map();
const seenOf = (key) => seen.get(key) || [""];
// Whether the server may hold a text for the field, whatever the screen shows.
export const mayHold = (compId, field) => seenOf(keyOf(compId, field)).some(Boolean);

// Why the page has no edits yet, for the line under the list; empty when it has them, or when no server
// keeps any: a page opened from a file, or one on a server that has only files.
export let loadProblem = "";
const RETRY = 3_000;
async function askForEdits() {
  const reply = await fetch(editsOf(), { signal: AbortSignal.timeout(TIMEOUT) });
  if (!reply.ok && reply.status !== 404) throw new Error(`the server answered ${reply.status}`);
  return reply.ok ? reply.json() : null;
}
// Reads the edits, and calls `draw` when they come and when the page learns that they do not.
export function loadEdits(draw) {
  if (location.protocol === "file:") return;
  askForEdits().then(
    (found) => {
      const failed = loadProblem;
      loadProblem = "";
      if (!found) return failed && draw();
      for (const [compId, fields] of Object.entries(found)) for (const [field, text] of Object.entries(fields)) seen.set(keyOf(compId, field), [text]);
      edits = found;
      addEventListener("pagehide", sendWaiting);
      draw();
    },
    () => {
      setTimeout(loadEdits, RETRY, draw);
      if (loadProblem) return;
      loadProblem = "Your notes and names did not load. The page keeps trying.";
      draw();
    },
  );
}

// Why the last save of a field failed, as the line the page shows beside it; empty when it did not.
const problems = new Map();
export const problemOf = (compId, field) => (problems.has(keyOf(compId, field)) ? `not saved: ${problems.get(keyOf(compId, field))}` : "");
export const dropProblem = (compId, field) => problems.delete(keyOf(compId, field));
// The id that holds the planner boards attached to no comp.
export const NO_COMP = "0000000000";
const ownerOf = (compId) => (compId === NO_COMP ? "no comp" : compOf(compId) ? nameOf(compOf(compId)) : "a comp of another patch");
// The same for every comp whose last save of the field failed, as a line for each that names it.
export const problemsOf = (field) =>
  Object.keys(edits || {})
    .filter((compId) => problemOf(compId, field))
    .map((compId) => `${ownerOf(compId)} ${problemOf(compId, field)}.`);

// Saves are numbered as they are asked for. `newest` is the number of a field's last save, and
// `refused` has the last number asked for when a change the page had not seen came to light, and
// why: every save up to that one was built on the text the change replaced.
let asked = 0;
const newest = new Map();
const refused = new Map();
const isRefused = (key, number) => number <= (refused.get(key)?.upTo || 0);
// The texts the page sent for a field since the server last told what it holds. The server can hold
// one that left the screen, when it was saved and the answer was lost.
const unanswered = new Map();
// The failed saves of a field whose change a later save of it still holds, as { text, undone }.
const owed = new Map();
// The last save of each comp, by comp id. The saves of one comp run one at a time, so each knows
// what the one before it wrote.
const lines = new Map();
// The saves that the server may not hold and that no request is out for, as { compId, fields, number, draw }.
const waiting = new Set();

const TIMEOUT = 15_000;
// The browser finishes a request with `keepalive` after the page closes. It fails one that takes the
// bodies of all of them that are out above 64 KiB, so `carried` counts those bytes.
const KEEPALIVE_BYTES = 60_000;
let carried = 0;
const bytesOf = (text) => new Blob([text]).size;
// Why a save is refused when the server holds a text its field was not built on.
const CONFLICT = "another page changed this first";
const LATE = "an earlier change reached the server after all";
class Refused extends Error {}

// Asks the server to save the fields, and notes that it may hold them from here on. The request leaves
// room for the others of its `sharers`, and names fewer seen texts to do so: without the oldest a save
// can be refused, and it overwrites nothing. Returns the texts it named, by field, and the reply to come.
function request(compId, fields, sharers) {
  const room = KEEPALIVE_BYTES - carried;
  const told = Object.fromEntries(Object.keys(fields).map((field) => [field, [...seenOf(keyOf(compId, field))]]));
  const drawUp = () => JSON.stringify(Object.fromEntries(Object.entries(fields).map(([field, text]) => [field, { text, seen: told[field] }])));
  let body = drawUp();
  while (bytesOf(body) > room / sharers) {
    const longest = Object.values(told).sort((a, b) => b.length - a.length)[0];
    // The server most likely holds the text it last told, which is the first, or the last one sent.
    if (longest.length <= 2) break;
    longest.splice(1, 1);
    body = drawUp();
  }
  const size = bytesOf(body);
  const keepalive = size <= room;
  if (keepalive) carried += size;
  for (const [field, text] of Object.entries(fields)) seen.set(keyOf(compId, field), [...told[field], text]);
  const reply = fetch(`${editsOf()}/${compId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body, keepalive, signal: AbortSignal.timeout(TIMEOUT) }).finally(() => {
    if (keepalive) carried -= size;
  });
  return { told, reply };
}
// What the server holds of these fields of a comp, or null when it does not say.
async function heldOf(compId, names) {
  try {
    const reply = await fetch(editsOf(), { signal: AbortSignal.timeout(TIMEOUT) });
    if (!reply.ok) return null;
    const held = (await reply.json())[compId] || {};
    return Object.fromEntries(names.map((field) => [field, held[field] || ""]));
  } catch {
    return null;
  }
}
const refusalOf = ({ compId, fields, number }) => Object.keys(fields).map((field) => keyOf(compId, field)).find((key) => isRefused(key, number));
const mayStand = (save) => !refusalOf(save);

// A page that closes cannot wait for an answer, so each comp's waiting saves go out as one.
function sendWaiting() {
  const last = new Map();
  for (const save of [...waiting].filter(mayStand).sort((a, b) => a.number - b.number)) last.set(save.compId, { ...last.get(save.compId), ...save.fields });
  let left = last.size;
  for (const [compId, fields] of last) request(compId, fields, left--).reply.catch(() => {});
}

// Sends one save. Throws the reason when the server did not take it. When the answer does not say
// what the server holds, the page says so and reads that before the comp's next save goes out.
async function send(save) {
  const { compId, fields, draw } = save;
  waiting.delete(save);
  if (!mayStand(save)) throw new Refused(refused.get(refusalOf(save)).why);
  const names = Object.keys(fields);
  // The other sharer is the save that a page closing now would send.
  const { told, reply: coming } = request(compId, fields, 2);
  let held = null;
  let problem = "the server did not answer";
  try {
    const reply = await coming;
    if (reply.ok) held = fields;
    else if (reply.status === 409) held = await reply.json();
    else {
      problem = `the server answered ${reply.status}`;
      // The server says what is wrong with a text it does not take.
      if (reply.status === 400) problem = (await reply.json()).error || problem;
    }
  } catch {
    // `problem` says it already.
  }
  if (!held) {
    for (const field of names) problems.set(keyOf(compId, field), problem);
    waiting.add(save);
    draw();
    held = await heldOf(compId, names);
    waiting.delete(save);
  }
  const of = (map, field) => map.get(keyOf(compId, field));
  if (!held) {
    for (const field of names) unanswered.set(keyOf(compId, field), [...(of(unanswered, field) || []), fields[field]]);
    throw new Error(problem);
  }
  // The server writes every field of a save or none, so one field that holds the sent text says nothing.
  const landed = names.every((field) => held[field] === fields[field]);
  const unseen = landed ? [] : names.filter((field) => !told[field].includes(held[field]));
  const late = unseen.every((field) => of(unanswered, field)?.includes(held[field]));
  for (const field of names) {
    seen.set(keyOf(compId, field), [held[field]]);
    unanswered.delete(keyOf(compId, field));
  }
  if (unseen.length) {
    const why = late ? LATE : CONFLICT;
    for (const field of names) refused.set(keyOf(compId, field), { upTo: asked, why });
    throw new Refused(why);
  }
  if (!landed) throw new Error(problem);
}

// Saves fields of one comp's edit in one request. `edits` changes at once, and `draw` draws it.
// The server takes the save only when it holds a text this page has seen. Another page's text is
// not merged with the reader's: a note and a saved board are named by their place in a list,
// which the other page may have moved. A save that fails puts back what the server holds, calls
// `undone` to keep what the reader typed, with whether a change the page had not seen is the reason,
// and draws again. A save that the server holds after all, though its answer was lost, is not undone
// when a later one fails. `problemOf` then says why. A failed save puts nothing back while a later save of its
// first field stands: that one was built on it.
export async function putEdits(compId, fields, draw, undone = () => {}) {
  const number = ++asked;
  const first = keyOf(compId, Object.keys(fields)[0]);
  for (const [field, text] of Object.entries(fields)) {
    newest.set(keyOf(compId, field), number);
    problems.delete(keyOf(compId, field));
    write(compId, field, text);
  }
  const save = { compId, fields, number, draw };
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
      if (newest.get(key) !== number && !isRefused(key, newest.get(key))) continue;
      const [known] = seenOf(key);
      seen.set(key, [known]);
      write(compId, field, known);
    }
    owed.set(first, [...(owed.get(first) || []), { text: Object.values(fields)[0], undone }]);
    if (newest.get(first) === number || isRefused(first, newest.get(first))) {
      const landed = owed.get(first).findLastIndex(({ text }) => text === seenOf(first)[0]);
      for (const save of owed.get(first).slice(landed + 1)) save.undone(error instanceof Refused);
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
