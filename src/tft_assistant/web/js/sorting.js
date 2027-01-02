// The column that each sortable table is in the order of.

import { state } from "js/state.js";

// A column's own order puts the best or the most first. A second click on the column turns it round.
state.sorts = {
  comps: { by: "tier", reversed: false },
  stats: { by: "avg", reversed: false },
  explore: { by: "play", reversed: false },
  pairs: { by: "play", reversed: false },
};
export const isSortedBy = (table, column) => state.sorts[table].by === column;
export function sortBy(table, column) {
  state.sorts[table] = { by: column, reversed: isSortedBy(table, column) && !state.sorts[table].reversed };
}
// Moves every table in the order of one column to another column.
export function leaveColumn(column, next) {
  for (const sort of Object.values(state.sorts)) if (sort.by === column) sort.by = next;
}
// Compares two rows the way round the table is, given the order of the column it is sorted by.
export const turned = (table, order) => (a, b) => (state.sorts[table].reversed ? -1 : 1) * order(a, b);
export const arrowHtml = (table, column) => (isSortedBy(table, column) ? `<span class="arrow">${state.sorts[table].reversed ? "▲" : "▼"}</span>` : "");
