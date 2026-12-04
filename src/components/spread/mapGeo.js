// ============================================================
// Spread map geometry + boundary loading.
//
// - Boundary GeoJSON is fetched once per browser session and cached at
//   module level, so switching dashboard tabs does not refetch it.
// - Each request has a timeout and falls back to the next URL.
// - Responses are validated; malformed features are dropped instead of
//   crashing deck.gl.
// - Every feature is "prepared" once (name, key, bbox, centroid) so the
//   map never recomputes geometry on re-render.
// ============================================================

const GOV_DISTRICT =
  "https://mapservice.gov.in/mapserviceserv176/rest/services/BharatMapService_Karnataka/Admin_Boundary_District/MapServer/1/query?where=1%3D1&outFields=*&returnGeometry=true&f=geojson";
const GOV_TALUK =
  "https://mapservice.gov.in/mapserviceserv176/rest/services/BharatMapService_Karnataka/Admin_Boundary_Village/MapServer/2/query?where=1%3D1&outFields=*&returnGeometry=true&f=geojson";
/* Ask the ArcGIS server for generalised geometry: a fraction of the bytes. */
const SIMPLIFY_QUERY = "&maxAllowableOffset=0.003&geometryPrecision=5";

/*
 * Source order per boundary set:
 *  1. local  -- optional copy served by the app itself (public/geo/...).
 *               Instant and works offline; recommended for demos.
 *  2. race   -- the fastest valid answer wins.
 *  3. backup -- tried one by one if every racer failed.
 */
export const BOUNDARY_SOURCES = {
  district: {
    local: "/geo/karnataka-districts.geojson",
    race: [
      GOV_DISTRICT + SIMPLIFY_QUERY,
      "https://cdn.jsdelivr.net/gh/udit-001/india-maps-data@2884453/geojson/states/karnataka.geojson",
    ],
    backup: [GOV_DISTRICT],
    tolerance: 0.002,
  },
  taluk: {
    local: "/geo/karnataka-taluks.geojson",
    race: [GOV_TALUK + SIMPLIFY_QUERY],
    backup: [GOV_TALUK],
    tolerance: 0.0015,
  },
};

/* Karnataka extent, used before boundaries arrive or if they fail. */
export const KARNATAKA_BOUNDS = [
  [74.05, 11.55],
  [78.6, 18.48],
];

/* ---------------- names ---------------- */

export function normalizeName(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

/* Old/alternate spellings used by the boundary services vs agent data. */
const DISTRICT_ALIASES = {
  bangalore: "bengaluru urban",
  "bangalore urban": "bengaluru urban",
  "bangalore city": "bengaluru urban",
  bengaluru: "bengaluru urban",
  "bbmp": "bengaluru urban",
  "bangalore rural": "bengaluru rural",
  "bengaluru rural": "bengaluru rural",
  mysore: "mysuru",
  belgaum: "belagavi",
  belgavi: "belagavi",
  bellary: "ballari",
  bijapur: "vijayapura",
  gulbarga: "kalaburagi",
  kalburgi: "kalaburagi",
  shimoga: "shivamogga",
  shivamoga: "shivamogga",
  tumkur: "tumakuru",
  chikmagalur: "chikkamagaluru",
  chikmangalur: "chikkamagaluru",
  "chikka magaluru": "chikkamagaluru",
  chamrajnagar: "chamarajanagara",
  chamarajanagar: "chamarajanagara",
  "chamaraja nagar": "chamarajanagara",
  davangere: "davanagere",
  chikballapur: "chikkaballapura",
  chikkaballapur: "chikkaballapura",
  ramanagaram: "ramanagara",
  bagalkot: "bagalkote",
  yadgir: "yadagiri",
  hasan: "hassan",
  coorg: "kodagu",
  "dakshin kannad": "dakshina kannada",
  "dakshin kannada": "dakshina kannada",
  "south kanara": "dakshina kannada",
  "uttar kannand": "uttara kannada",
  "uttar kannad": "uttara kannada",
  "uttar kannada": "uttara kannada",
  "north kanara": "uttara kannada",
  vijayanagar: "vijayanagara",
};

export function districtKey(value) {
  const n = normalizeName(value);
  return DISTRICT_ALIASES[n] || n;
}

export function talukKey(value) {
  return normalizeName(value);
}

/**
 * Spelling-tolerant form for taluk names: "Sullia"/"SULYA", "Somwarpet"/
 * "Somvarpet", "Bantwal"/"Bantval" all collapse to the same skeleton.
 * Only used inside one district, and only when the match is unique.
 */
export function nameSkeleton(value) {
  return normalizeName(value)
    .replace(/[^a-z]/g, "")
    .replace(/v/g, "w")
    .replace(/[aeiouy]/g, "")
    .replace(/(.)\1+/g, "$1");
}

const DISTRICT_NAME_KEYS = [
  "dtname", "DTNAME", "district", "DISTRICT", "District",
  "district_name", "DISTRICT_NAME", "dist_name", "DIST_NAME", "NAME_2",
];

const TALUK_NAME_KEYS = [
  "sdtname", "SDTNAME", "subdistrict", "SUBDISTRICT", "sub_dist",
  "taluk", "TALUK", "TALUK_NAME", "Taluk", "tehsil", "TEHSIL", "NAME_3",
];

function pickString(p, keys) {
  for (const k of keys) {
    if (typeof p[k] === "string" && p[k].trim()) return p[k].trim();
  }
  return "";
}

function titleCase(s) {
  return /[a-z]/.test(s) ? s : s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

export function readDistrictName(properties) {
  const p = properties || {};
  const name =
    pickString(p, DISTRICT_NAME_KEYS) ||
    (typeof p.name === "string" ? p.name.trim() : "") ||
    p[Object.keys(p).find((k) => /dist/i.test(k) && typeof p[k] === "string")] ||
    "";
  return titleCase(String(name || ""));
}

export function readTalukName(properties) {
  const p = properties || {};
  const name =
    pickString(p, TALUK_NAME_KEYS) ||
    (typeof p.name === "string" ? p.name.trim() : "");
  return titleCase(String(name || ""));
}

/* ---------------- geometry ---------------- */

function polygonsOf(geometry) {
  if (!geometry) return [];
  if (geometry.type === "Polygon") return [geometry.coordinates];
  if (geometry.type === "MultiPolygon") return geometry.coordinates;
  return [];
}

function isValidRing(ring) {
  return (
    Array.isArray(ring) &&
    ring.length >= 4 &&
    ring.every(
      (pt) =>
        Array.isArray(pt) &&
        Number.isFinite(Number(pt[0])) &&
        Number.isFinite(Number(pt[1]))
    )
  );
}

/** Returns a cleaned geometry (invalid rings removed) or null. */
export function cleanGeometry(geometry) {
  const polys = polygonsOf(geometry)
    .filter((poly) => Array.isArray(poly) && isValidRing(poly[0]))
    .map((poly) => poly.filter(isValidRing));
  if (!polys.length) return null;
  return polys.length === 1
    ? { type: "Polygon", coordinates: polys[0] }
    : { type: "MultiPolygon", coordinates: polys };
}

export function bboxOf(geometry) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  polygonsOf(geometry).forEach((poly) =>
    (poly?.[0] || []).forEach(([x, y]) => {
      if (x < minX) minX = x;
      if (y < minY) minY = y;
      if (x > maxX) maxX = x;
      if (y > maxY) maxY = y;
    })
  );
  return Number.isFinite(minX) ? [minX, minY, maxX, maxY] : null;
}

function ringCentroid(ring) {
  let area = 0, cx = 0, cy = 0;
  for (let i = 0; i < ring.length - 1; i += 1) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[i + 1];
    const cross = x1 * y2 - x2 * y1;
    area += cross;
    cx += (x1 + x2) * cross;
    cy += (y1 + y2) * cross;
  }
  area *= 0.5;
  if (Math.abs(area) < 1e-10) return null;
  return { x: cx / (6 * area), y: cy / (6 * area), area: Math.abs(area) };
}

export function centroidOf(geometry) {
  let total = 0, wx = 0, wy = 0;
  polygonsOf(geometry).forEach((poly) => {
    const c = poly?.[0] ? ringCentroid(poly[0]) : null;
    if (!c) return;
    total += c.area;
    wx += c.x * c.area;
    wy += c.y * c.area;
  });
  if (total) return [wx / total, wy / total];
  const b = bboxOf(geometry);
  return b ? [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] : null;
}

function pointInRing(x, y, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) {
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi || 1e-12) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

/** Point-in-polygon with a bbox pre-check (works on prepared features). */
export function containsPoint(feature, point) {
  if (!feature || !point) return false;
  const [x, y] = point;
  const b = feature.bbox;
  if (b && (x < b[0] || x > b[2] || y < b[1] || y > b[3])) return false;
  return polygonsOf(feature.geometry).some(
    (poly) =>
      pointInRing(x, y, poly[0]) &&
      !poly.slice(1).some((hole) => pointInRing(x, y, hole))
  );
}

export function mergeBounds(boxes) {
  const valid = boxes.filter(Boolean);
  if (!valid.length) return null;
  return [
    [Math.min(...valid.map((b) => b[0])), Math.min(...valid.map((b) => b[1]))],
    [Math.max(...valid.map((b) => b[2])), Math.max(...valid.map((b) => b[3]))],
  ];
}

/* ---------------- simplification ---------------- */

function sqSegDist(p, a, b) {
  let x = a[0], y = a[1];
  let dx = b[0] - x, dy = b[1] - y;
  if (dx !== 0 || dy !== 0) {
    const t = ((p[0] - x) * dx + (p[1] - y) * dy) / (dx * dx + dy * dy);
    if (t > 1) { x = b[0]; y = b[1]; }
    else if (t > 0) { x += dx * t; y += dy * t; }
  }
  dx = p[0] - x;
  dy = p[1] - y;
  return dx * dx + dy * dy;
}

/** Douglas-Peucker on one closed ring; never returns fewer than 4 points. */
export function simplifyRing(ring, tolerance) {
  if (!tolerance || ring.length <= 8) return ring;
  const sq = tolerance * tolerance;
  const keep = new Uint8Array(ring.length);
  keep[0] = keep[ring.length - 1] = 1;
  const stack = [[0, ring.length - 1]];
  while (stack.length) {
    const [first, last] = stack.pop();
    let max = 0, index = -1;
    for (let i = first + 1; i < last; i += 1) {
      const d = sqSegDist(ring[i], ring[first], ring[last]);
      if (d > max) { max = d; index = i; }
    }
    if (index > -1 && max > sq) {
      keep[index] = 1;
      stack.push([first, index], [index, last]);
    }
  }
  const out = ring.filter((_, i) => keep[i]).map((p) => [
    Math.round(p[0] * 1e5) / 1e5,
    Math.round(p[1] * 1e5) / 1e5,
  ]);
  return out.length >= 4 ? out : ring;
}

function simplifyGeometry(geometry, tolerance) {
  if (!tolerance) return geometry;
  const polys = polygonsOf(geometry).map((poly) => poly.map((r) => simplifyRing(r, tolerance)));
  return polys.length === 1
    ? { type: "Polygon", coordinates: polys[0] }
    : { type: "MultiPolygon", coordinates: polys };
}

/* ---------------- preparing ---------------- */

function extractFeatures(json) {
  if (!json || typeof json !== "object") return [];
  if (json.error) return []; // ArcGIS returns errors with HTTP 200
  if (Array.isArray(json)) return json;
  if (Array.isArray(json.features)) return json.features;
  if (json.type === "Feature") return [json];
  return [];
}

function makeFeature(geometry, name, parentName, kind, id, properties) {
  return {
    type: "Feature",
    id,
    geometry,
    properties: properties || {},
    name,
    parentName: parentName || "",
    key: kind === "district" ? districtKey(name) : talukKey(name),
    parentDistrictKey: kind === "taluk" ? districtKey(parentName) : "",
    bbox: bboxOf(geometry),
    centroid: centroidOf(geometry),
  };
}

export function prepareFeatures(json, kind, { tolerance = 0 } = {}) {
  const out = [];
  extractFeatures(json).forEach((f, i) => {
    const cleaned = cleanGeometry(f?.geometry);
    if (!cleaned) return;
    const properties = f.properties || {};
    const name =
      kind === "district" ? readDistrictName(properties) : readTalukName(properties);
    if (!name) return;
    const parentName = kind === "taluk" ? pickString(properties, DISTRICT_NAME_KEYS) : "";
    out.push(
      makeFeature(simplifyGeometry(cleaned, tolerance), name, parentName, kind, f.id ?? i, properties)
    );
  });
  return out;
}

/* ---------------- persistent cache (survives reloads / server outages) ---------------- */

const CACHE_NAME = "karnasuraksha-spread-geo";
const CACHE_VERSION = 2;
const CACHE_TTL_MS = 30 * 24 * 60 * 60 * 1000;
const cacheKey = (kind) => `/__spread-geo__/${kind}-v${CACHE_VERSION}`;

function serialize(features) {
  return JSON.stringify({
    version: CACHE_VERSION,
    savedAt: Date.now(),
    features: features.map((f) => ({ n: f.name, p: f.parentName, g: f.geometry })),
  });
}

function deserialize(text, kind) {
  try {
    const data = JSON.parse(text);
    if (data?.version !== CACHE_VERSION || Date.now() - data.savedAt > CACHE_TTL_MS) return null;
    const features = (data.features || [])
      .map((f, i) => {
        const g = cleanGeometry(f.g);
        return g && f.n ? makeFeature(g, f.n, f.p, kind, i) : null;
      })
      .filter(Boolean);
    return features.length ? features : null;
  } catch {
    return null;
  }
}

async function readPersistent(kind) {
  try {
    if (typeof caches !== "undefined") {
      const cache = await caches.open(CACHE_NAME);
      const res = await cache.match(cacheKey(kind));
      if (res) return deserialize(await res.text(), kind);
    }
  } catch {
    /* Cache Storage unavailable (e.g. plain http) -- try localStorage */
  }
  try {
    const text = globalThis.localStorage?.getItem(CACHE_NAME + cacheKey(kind));
    return text ? deserialize(text, kind) : null;
  } catch {
    return null;
  }
}

async function writePersistent(kind, features) {
  const text = serialize(features);
  try {
    if (typeof caches !== "undefined") {
      const cache = await caches.open(CACHE_NAME);
      await cache.put(cacheKey(kind), new Response(text, { headers: { "Content-Type": "application/json" } }));
      return;
    }
  } catch {
    /* fall through */
  }
  try {
    if (text.length < 3_500_000) globalThis.localStorage?.setItem(CACHE_NAME + cacheKey(kind), text);
  } catch {
    /* quota exceeded -- caching is best-effort */
  }
}

/* ---------------- network ---------------- */

async function fetchJson(url, timeoutMs) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const type = res.headers?.get?.("content-type") || "";
    if (type.includes("text/html")) throw new Error("not GeoJSON"); // SPA fallback page
    return await res.json();
  } catch (err) {
    if (err?.name === "AbortError") throw new Error("timed out");
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

async function fetchFeatures(url, kind, timeoutMs, tolerance) {
  const features = prepareFeatures(await fetchJson(url, timeoutMs), kind, { tolerance });
  if (!features.length) throw new Error("no usable polygons");
  return features;
}

function firstSuccessful(promises) {
  return new Promise((resolve, reject) => {
    let pending = promises.length;
    const errors = [];
    if (!pending) reject(new Error("no sources"));
    promises.forEach((p) =>
      p.then(resolve, (err) => {
        errors.push(err?.message || "failed");
        pending -= 1;
        if (!pending) reject(new Error(errors.join("; ")));
      })
    );
  });
}

const memory = new Map();

/**
 * Load + validate a boundary set. Resolves to prepared features.
 * Order: memory -> browser cache -> local file -> fastest remote -> backups.
 * A failed load is not cached, so calling again retries.
 */
export function loadBoundaries(kind, { timeoutMs = 20000 } = {}) {
  if (memory.has(kind)) return memory.get(kind);
  const src = BOUNDARY_SOURCES[kind];

  const promise = (async () => {
    const cached = await readPersistent(kind);
    if (cached) return cached;

    const errors = [];
    let features = null;
    try {
      features = await fetchFeatures(src.local, kind, 4000, src.tolerance);
    } catch (err) {
      errors.push(`local: ${err.message}`);
    }
    if (!features) {
      try {
        features = await firstSuccessful(
          src.race.map((url) => fetchFeatures(url, kind, timeoutMs, src.tolerance))
        );
      } catch (err) {
        errors.push(err.message);
      }
    }
    for (const url of src.backup) {
      if (features) break;
      try {
        features = await fetchFeatures(url, kind, timeoutMs, src.tolerance);
      } catch (err) {
        errors.push(err.message);
      }
    }
    if (!features) throw new Error(`${kind} boundaries unavailable (${errors.join("; ")})`);
    writePersistent(kind, features);
    return features;
  })();

  memory.set(kind, promise);
  promise.catch(() => memory.delete(kind));
  return promise;
}

/** Start downloading boundaries early (e.g. while the map code is loading). */
export function preloadBoundaries() {
  loadBoundaries("district").catch(() => {});
}
