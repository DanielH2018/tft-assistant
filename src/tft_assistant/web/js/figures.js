// Placements, play rates and times as the page writes them.

import { tipOf } from "js/html.js";
import { snap } from "js/state.js";

// A row's level-adjusted average as its cell shows it. Every table draws the cell, and the
// stylesheet shows it under the header's switch.
export const adjusted = (row) => (row.avg_adjusted == null ? "" : row.avg_adjusted.toFixed(2));
export const ADJ_TIP = "The average placement among boards that ended at the same level.";
// A difference with its sign. One that rounds to nothing has none.
export function signed(apart, digits) {
  const text = Math.abs(apart).toFixed(digits);
  return `${Number(text) === 0 ? "" : apart > 0 ? "+" : "−"}${text}`;
}
// How many points of play rate a comp gained in the selection's last days, or null without a trend.
export function trendOf(comp) {
  return comp.trend ? (comp.trend.recent_share - comp.trend.earlier_share) * 100 : null;
}
// A trend's window in words: days, or hours when it is under a day.
export const windowText = (days) => (days >= 1 ? `${+days.toFixed(1)} day${+days.toFixed(1) === 1 ? "" : "s"}` : `${Math.round(days * 24)} hours`);
export function trendCell(comp) {
  const points = trendOf(comp);
  if (points === null) return `<span class="c-trend num"></span>`;
  const { trend } = comp;
  const way = trend.direction > 0 ? "up" : trend.direction < 0 ? "down" : "";
  const avgs = trend.recent_avg && trend.earlier_avg ? `Average placement ${trend.earlier_avg.toFixed(2)} before, ${trend.recent_avg.toFixed(2)} in them.` : "";
  const tip = tipOf(`On ${(trend.earlier_share * 100).toFixed(1)}% of boards before the last ${windowText(snap().recent_days)}, ${(trend.recent_share * 100).toFixed(1)}% in them.`, avgs, way ? "" : "The change is within noise.");
  return `<span class="c-trend num ${way}" ${tip}>${way === "up" ? "▲" : way === "down" ? "▼" : ""}${signed(points, 1)}</span>`;
}
// A comp's play rate by day, as a line.
export function trendLine(trend) {
  if (!trend || trend.days.length < 3) return "";
  const top = Math.max(...trend.days.map(([, share]) => share)) || 1;
  const points = trend.days.map(([, share], at) => `${((at / (trend.days.length - 1)) * 76 + 2).toFixed(1)},${(18 - (share / top) * 15).toFixed(1)}`);
  const days = trend.days.map(([day, share]) => `${day.slice(5)}: ${(share * 100).toFixed(1)}%`);
  return `<svg class="trend-line" viewBox="0 0 80 20" width="80" height="20" ${tipOf("Play rate by day.", ...days)}><polyline points="${points.join(" ")}" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`;
}

// A table cell for a placement less the average it is compared with. A difference that rounds to
// nothing reads 0.00, with no sign.
export function deltaCell(apart) {
  const text = signed(apart, 2);
  return `<td class="${text === "0.00" ? "note" : apart < 0 ? "better" : "worse"}">${text}</td>`;
}

export function hoursAgo(iso) {
  const hours = (Date.now() - new Date(iso).getTime()) / 3.6e6;
  return hours < 48 ? `${Math.max(0, Math.round(hours))}h ago` : `${Math.round(hours / 24)}d ago`;
}

export function delta(value, baseline) {
  const tone = value < baseline - 0.05 ? "good" : value > baseline + 0.05 ? "bad" : "";
  return `<span class="${tone}">${value.toFixed(2)}</span>`;
}

// How much better or worse boards with an item place than boards without it. A lower placement
// is better, so a negative gap is the good one.
export function placementGap(withIt, withoutIt) {
  if (withoutIt === null) return `<span data-tip="Every full board that fields the holder has it; they average ${withIt.toFixed(2)}">always built</span>`;
  const gap = withIt - withoutIt;
  const tone = gap <= -0.05 ? "good" : gap >= 0.05 ? "bad" : "";
  return `<span data-tip="Average placement ${withIt.toFixed(2)} with it, ${withoutIt.toFixed(2)} without">avg <span class="${tone}">${signed(gap, 2)}</span></span>`;
}
