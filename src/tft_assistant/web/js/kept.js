// What the browser keeps across a reload, each thing under a name of its own.

const keyOf = (name) => `tft-assistant.${name}`;
// The value of a JSON text, or `none` when the text is empty, broken or "null".
export function parsed(text, none) {
  try {
    return JSON.parse(text) ?? none;
  } catch {
    return none;
  }
}
// What is kept under a name: as the text it is, or null, and as the value the text stands for, or `none`.
export const keptText = (name) => localStorage.getItem(keyOf(name));
export const kept = (name, none) => parsed(keptText(name), none);
// Keeps a text as it is and any other value as JSON. A null forgets what was kept.
export function keep(name, value) {
  if (value === null) localStorage.removeItem(keyOf(name));
  else localStorage.setItem(keyOf(name), typeof value === "string" ? value : JSON.stringify(value));
}
// Calls `then` when another window of the page keeps something under the name.
export const whenKeptElsewhere = (name, then) => addEventListener("storage", ({ key }) => key === keyOf(name) && then());
