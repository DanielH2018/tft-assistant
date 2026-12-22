// The snapshots the page was built with, and what the reader has chosen on it. A module that keeps a
// choice of its own adds its fields to `state` with their first values.

export const SNAPSHOTS = JSON.parse(document.getElementById("snapshots").textContent);
export const state = { snapshot: 0, comp: null, filters: [], filter: "", sort: "avg", column: "c-tier", ascending: false, component: null };
export const snap = () => SNAPSHOTS[state.snapshot];
