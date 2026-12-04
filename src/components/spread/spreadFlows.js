// ============================================================
// Spread-flow maths for the map.
//
// Mirrors the backend engine (app/spread/engine.py): a taluk receives
// "inflow" from every neighbour within DISTANCE_THRESHOLD_KM that has MORE
// cases, weighted by distance_influence = 1 - distance / threshold.
// The map draws that pressure as arcs (source -> target) so spread between
// taluks and across district borders is visible.
// ============================================================

export function haversineKm(a, b) {
  const R = 6371;
  const toRad = (d) => (d * Math.PI) / 180;
  const dLat = toRad(b[1] - a[1]);
  const dLon = toRad(b[0] - a[0]);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(a[1])) * Math.cos(toRad(b[1])) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
}

export function distanceInfluence(km, threshold) {
  if (!(threshold > 0) || km >= threshold) return 0;
  return Math.max(0, Math.min(1, 1 - km / threshold));
}

/**
 * nodes: [{ id, position:[lon,lat], value, dKey, ...anything }]
 * Returns directed links from the higher-case node to the lower-case node:
 *   { source, target, pressure, gap, km, cross }
 * pressure = case gap x distance influence (same shape as the engine inflow).
 */
export function computeFlows(nodes, thresholdKm = 50, { limit = 80, minGap = 1 } = {}) {
  const out = [];
  for (let i = 0; i < nodes.length; i += 1) {
    for (let j = i + 1; j < nodes.length; j += 1) {
      const a = nodes[i];
      const b = nodes[j];
      const gap = a.value - b.value;
      if (Math.abs(gap) < minGap) continue;
      const km = haversineKm(a.position, b.position);
      const influence = distanceInfluence(km, thresholdKm);
      if (!influence) continue;
      const [source, target] = gap > 0 ? [a, b] : [b, a];
      out.push({
        source,
        target,
        gap: Math.abs(gap),
        km,
        pressure: Math.abs(gap) * influence,
        cross: source.dKey !== target.dKey,
      });
    }
  }
  out.sort((x, y) => y.pressure - x.pressure);
  return out.slice(0, limit);
}

/** Shortest distance (km, approx.) from a point to a bbox [minX,minY,maxX,maxY]. */
export function kmToBbox(point, bbox) {
  if (!bbox) return Infinity;
  const x = Math.min(Math.max(point[0], bbox[0]), bbox[2]);
  const y = Math.min(Math.max(point[1], bbox[1]), bbox[3]);
  return haversineKm(point, [x, y]);
}

/** "2026-08-24" + n weeks -> "2026-08-31" (UTC-safe). */
export function addWeeksIso(isoDate, weeks) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoDate || ""));
  if (!m) return "";
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3] + 7 * Number(weeks || 0)));
  return d.toISOString().slice(0, 10);
}

export function latestIsoDate(rows) {
  let max = "";
  (Array.isArray(rows) ? rows : []).forEach((r) => {
    const d = String(r?.date || "");
    if (/^\d{4}-\d{2}-\d{2}$/.test(d) && d > max) max = d;
  });
  return max;
}
