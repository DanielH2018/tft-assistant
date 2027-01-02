// The units of a comp's board with the flex units the reader picked, and the code that gives a team to the game.

import { unitOf } from "js/lookups.js";
import { snap, state } from "js/state.js";

// The flex packages picked for each comp, as "slot.option" keys. A comp nobody has touched starts
// with the packages it is usually fielded with.
const pickedByComp = new Map();
export function pickedFlex(comp) {
  const key = `${state.snapshot}:${comp.id}`;
  if (!pickedByComp.has(key)) {
    const placed = new Set(comp.fielded);
    const picked = new Set();
    comp.flex.forEach((options, slot) =>
      options.forEach((p, option) => p.units.every((id) => placed.has(id)) && picked.add(`${slot}.${option}`)),
    );
    pickedByComp.set(key, picked);
  }
  return pickedByComp.get(key);
}

// One slot holds one option, so picking an option drops the others of its slot.
export function togglePick(comp, key) {
  const picked = pickedFlex(comp);
  if (picked.delete(key)) return;
  const slot = key.split(".")[0];
  for (const other of [...picked]) if (other.split(".")[0] === slot) picked.delete(other);
  picked.add(key);
}

export function teamUnits(comp) {
  const picked = pickedFlex(comp);
  const flex = comp.flex.flatMap((options, slot) => options.filter((_, option) => picked.has(`${slot}.${option}`)).flatMap((p) => p.units));
  return [...new Set([...comp.core, ...flex])];
}

// Riot's team code: "02", ten units as three hex digits each with 000 for an empty place, then the set's name.
export const TEAM_PLACES = 10;
export const teamCode = (comp) => teamCodeOf(teamUnits(comp));

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

// Copies a text for a button, which says so for a moment.
export async function copyFrom(button, text) {
  await copyText(text);
  button.dataset.label ??= button.textContent;
  button.textContent = "Copied";
  setTimeout(() => (button.textContent = button.dataset.label), 1500);
}

export function teamCodeOf(units) {
  const numbers = units.map((id) => unitOf(id).planner_code).filter(Boolean);
  const places = Array.from({ length: TEAM_PLACES }, (_, place) => (numbers[place] || 0).toString(16).padStart(3, "0"));
  return `02${places.join("")}${snap().team_code_set}`;
}
