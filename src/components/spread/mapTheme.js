// ============================================================
// Spread map theme -- colours and risk helpers.
//
// Risk bands and colours mirror the rest of the dashboard:
//   - thresholds: src/utils/risk.js  (= backend app/ml/predict.py)
//   - colours:    RISK_COLORS in src/api.js (used by <RiskBadge/>)
// Kept as a small local copy so the lazily-loaded map chunk does not
// pull in the whole API client.
// ============================================================

import { classifyRisk } from "../../utils/risk";

export const RISK_ORDER = ["Low", "Moderate", "High", "Critical"];

/* Every disease an agent can report (agent weekly report form), so the map
   never hides a disease just because nobody has reported it yet. */
export const REPORTABLE_DISEASES = [
  "Dengue",
  "Malaria",
  "Typhoid",
  "Influenza",
  "Chikungunya",
  "Tuberculosis",
  "COVID-19",
];

export const RISK_HEX = {
  Low: "#2E9E4F",
  Moderate: "#E0A800",
  High: "#E0642A",
  Critical: "#C62828",
};

/* Lighter fills for polygons so borders and markers stay readable. */
export const RISK_FILL_HEX = {
  Low: "#9CCB8C",
  Moderate: "#F2C94C",
  High: "#F08A4B",
  Critical: "#D94B4B",
};

export const RISK_RANGES = {
  Low: "0–9 cases",
  Moderate: "10–29 cases",
  High: "30–59 cases",
  Critical: "60+ cases",
};

export const UI = {
  pageBg: "#F7F4EC",
  mapBg: "#F4F1E8",
  card: "#FFFFFF",
  border: "#E7E2D8",
  ink: "#13264B",
  inkSoft: "#475467",
  muted: "#667085",
  faint: "#98A2B3",
  accent: "#16803C",
  focus: "#1D4ED8",
  noData: "#E9E5DA",
};

export const NO_DATA_FILL = [233, 229, 218, 235];
export const BORDER_RGB = [255, 255, 255, 255];
export const TALUK_BORDER_RGB = [255, 255, 255, 200];
export const SELECTED_RGB = [19, 38, 75, 255];
export const FOCUS_RGB = [29, 78, 216, 255];

/* Heat ramp (blue -> cyan -> green -> yellow -> orange -> red), the classic
   "spread intensity" look; the low end fades out so the base map shows. */
export const HEAT_COLOR_RANGE = [
  [37, 99, 235, 0],
  [14, 165, 233, 120],
  [34, 197, 94, 165],
  [250, 204, 21, 200],
  [249, 115, 22, 230],
  [220, 38, 38, 250],
];
export const HEAT_GRADIENT_CSS =
  "linear-gradient(90deg,#0ea5e9,#22c55e,#facc15,#f97316,#dc2626)";

export function hexToRgb(hex, alpha = 255) {
  const h = String(hex || "").replace("#", "");
  if (h.length !== 6) return [152, 162, 179, alpha];
  return [
    parseInt(h.slice(0, 2), 16),
    parseInt(h.slice(2, 4), 16),
    parseInt(h.slice(4, 6), 16),
    alpha,
  ];
}

/** Accepts backend labels and legacy map labels ("Medium"). */
export function normalizeRisk(value) {
  const v = String(value || "").trim().toLowerCase();
  if (v === "critical") return "Critical";
  if (v === "high") return "High";
  if (v === "moderate" || v === "medium") return "Moderate";
  if (v === "low") return "Low";
  return "";
}

export function riskForCases(cases) {
  const n = Number(cases);
  return classifyRisk(Number.isFinite(n) ? Math.max(0, n) : 0);
}

/** Prefer the backend's classification; fall back to the shared thresholds. */
export function riskOfRow(row, cases) {
  return normalizeRisk(row?.risk_level) || riskForCases(cases);
}

export function riskRank(risk) {
  const i = RISK_ORDER.indexOf(normalizeRisk(risk));
  return i < 0 ? -1 : i;
}

export function maxRisk(a, b) {
  return riskRank(b) > riskRank(a) ? normalizeRisk(b) : normalizeRisk(a) || normalizeRisk(b);
}

export function riskFillRgb(risk, alpha = 230) {
  const r = normalizeRisk(risk);
  return r ? hexToRgb(RISK_FILL_HEX[r], alpha) : [...NO_DATA_FILL];
}

export function riskStrongRgb(risk, alpha = 255) {
  const r = normalizeRisk(risk);
  return hexToRgb(RISK_HEX[r] || "#98A2B3", alpha);
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatNumber(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "0";
  return Math.round(n).toLocaleString("en-IN");
}

export function formatSigned(value) {
  const n = Math.round(Number(value) || 0);
  return `${n > 0 ? "+" : ""}${n.toLocaleString("en-IN")}`;
}

export function formatDate(dateString) {
  if (!dateString) return "";
  const date = new Date(`${dateString}T00:00:00`);
  if (Number.isNaN(date.getTime())) return String(dateString);
  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
