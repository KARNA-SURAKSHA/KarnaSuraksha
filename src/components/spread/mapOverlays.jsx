// ============================================================
// In-map overlay UI for the Karnataka spread map.
// Pure presentational components -- all state lives in Karnataka3DMap.
// Styled inline (like the original map) so nothing depends on global CSS.
// ============================================================

import { useMemo, useState } from "react";
import {
  AlertTriangle,
  Box,
  ChevronDown,
  Layers,
  Minus,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  X,
} from "lucide-react";

import {
  RISK_HEX,
  RISK_ORDER,
  RISK_RANGES,
  HEAT_GRADIENT_CSS,
  UI,
  formatDate,
  formatNumber,
  formatSigned,
} from "./mapTheme";

const FONT =
  'Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

const cardStyle = {
  background: "rgba(255,255,255,0.97)",
  border: `1px solid ${UI.border}`,
  borderRadius: 14,
  boxShadow: "0 10px 28px rgba(19,38,75,0.10)",
  color: UI.ink,
  fontFamily: FONT,
};

const eyebrow = {
  fontSize: 10,
  fontWeight: 600,
  letterSpacing: "0.08em",
  textTransform: "uppercase",
  color: UI.faint,
};

const iconButton = {
  width: 34,
  height: 34,
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  border: "none",
  background: "transparent",
  color: UI.ink,
  cursor: "pointer",
};

const listButton = (active, highlighted) => ({
  width: "100%",
  display: "flex",
  alignItems: "center",
  gap: 8,
  padding: "6px 8px",
  borderRadius: 8,
  cursor: "pointer",
  textAlign: "left",
  fontSize: 12,
  fontFamily: FONT,
  color: UI.ink,
  border: `1px solid ${active ? UI.focus : highlighted ? "#9DB4E8" : "transparent"}`,
  background: active ? "#EEF3FF" : highlighted ? "#F5F8FF" : "transparent",
});

export function Card({ children, style }) {
  return <div style={{ ...cardStyle, ...style }}>{children}</div>;
}

export function RiskPill({ risk, small = false }) {
  const color = RISK_HEX[risk];
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 5,
        padding: small ? "1px 7px" : "2px 9px",
        borderRadius: 999,
        fontSize: small ? 10 : 11,
        fontWeight: 600,
        whiteSpace: "nowrap",
        color: color || UI.muted,
        background: color ? `${color}1A` : "#F2F4F7",
        border: `1px solid ${color ? `${color}55` : "#E4E7EC"}`,
      }}
    >
      <span
        style={{ width: 6, height: 6, borderRadius: "50%", background: color || "#C9C3B6" }}
      />
      {risk || "No reports"}
    </span>
  );
}

function RiskDot({ risk, size = 8 }) {
  return (
    <span
      style={{
        width: size,
        height: size,
        flex: "0 0 auto",
        borderRadius: "50%",
        background: RISK_HEX[risk] || "#D0CABD",
      }}
    />
  );
}

function Stat({ label, value, hint, color }) {
  return (
    <div
      style={{
        padding: "8px 10px",
        borderRadius: 10,
        background: "#FAF8F3",
        border: `1px solid ${UI.border}`,
        minWidth: 0,
      }}
    >
      <div style={{ fontSize: 10, color: UI.muted }}>{label}</div>
      <div
        style={{
          fontSize: 17,
          fontWeight: 700,
          marginTop: 1,
          color: color || UI.ink,
          whiteSpace: "nowrap",
          overflow: "hidden",
          textOverflow: "ellipsis",
        }}
      >
        {value}
      </div>
      {hint ? <div style={{ fontSize: 10, color: UI.faint, marginTop: 1 }}>{hint}</div> : null}
    </div>
  );
}

function changeColor(n) {
  if (n > 0.5) return RISK_HEX.Critical;
  if (n < -0.5) return RISK_HEX.Low;
  return UI.muted;
}

/* ================= title ================= */

export function TitleCard({ title, subtitle, badge }) {
  return (
    <Card style={{ padding: "10px 14px", pointerEvents: "none", maxWidth: 360 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <div style={{ fontSize: 15, fontWeight: 700 }}>{title}</div>
        {badge ? (
          <span
            style={{
              fontSize: 10,
              fontWeight: 700,
              padding: "2px 8px",
              borderRadius: 999,
              color: "#fff",
              background: badge.color,
            }}
          >
            {badge.label}
          </span>
        ) : null}
      </div>
      {subtitle ? (
        <div style={{ fontSize: 12, marginTop: 2, color: UI.muted }}>{subtitle}</div>
      ) : null}
    </Card>
  );
}

/* ================= forecast summary ================= */

export function ForecastChips({ stats }) {
  const items = [
    ["Predicted", formatNumber(stats.totalPredicted), UI.ink],
    ["Change vs now", formatSigned(stats.netChange), changeColor(stats.netChange)],
    ["Rising", stats.increasing, RISK_HEX.High],
    ["Falling", stats.decreasing, RISK_HEX.Low],
  ];
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0,1fr))", gap: 6 }}>
      {items.map(([label, value, color]) => (
        <Card key={label} style={{ padding: "6px 9px", minWidth: 0 }}>
          <div style={{ fontSize: 10, color: UI.muted, whiteSpace: "nowrap" }}>{label}</div>
          <div style={{ fontSize: 14, fontWeight: 700, color }}>{value}</div>
        </Card>
      ))}
    </div>
  );
}

/* ================= spread links ================= */

function FlowLine({ f, showDistricts }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, padding: "3px 0" }}>
      <RiskDot risk={f.source.risk} size={7} />
      <span style={{ flex: 1, minWidth: 0, lineHeight: 1.35 }}>
        <strong>{f.source.name}</strong> → {f.target.name}
        {showDistricts ? (
          <span style={{ display: "block", color: UI.faint, fontSize: 10 }}>
            {f.source.dName} → {f.target.dName}
          </span>
        ) : null}
      </span>
      <span style={{ color: UI.muted, whiteSpace: "nowrap" }}>{Math.round(f.km)} km</span>
    </div>
  );
}

function SpreadSection({ spread, hasCases, mode }) {
  if (!spread) return null;
  const { incoming, outgoing, internal, nearby, radius } = spread;
  const any = incoming.length || outgoing.length || internal;
  if (!any && !(nearby.length && !hasCases)) return null;
  return (
    <div style={{ marginTop: 10, paddingTop: 10, borderTop: `1px solid ${UI.border}` }}>
      <div style={{ ...eyebrow, marginBottom: 4 }}>Spread {mode === "forecast" ? "driving this forecast" : "pressure"}</div>
      {incoming.length ? (
        <>
          <div style={{ fontSize: 11, color: RISK_HEX.High, fontWeight: 600 }}>Coming in from other districts</div>
          {incoming.slice(0, 3).map((f) => <FlowLine key={`${f.source.id}>${f.target.id}`} f={f} showDistricts />)}
        </>
      ) : null}
      {outgoing.length ? (
        <>
          <div style={{ fontSize: 11, color: UI.inkSoft, fontWeight: 600, marginTop: 4 }}>Spreading out to other districts</div>
          {outgoing.slice(0, 3).map((f) => <FlowLine key={`${f.source.id}>${f.target.id}`} f={f} showDistricts />)}
        </>
      ) : null}
      {internal ? (
        <div style={{ fontSize: 11, color: UI.muted, marginTop: 4 }}>
          {internal} spread link{internal > 1 ? "s" : ""} between taluks inside this district.
        </div>
      ) : null}
      {!hasCases && nearby.length ? (
        <div style={{ fontSize: 11, color: UI.inkSoft, marginTop: 4, lineHeight: 1.5 }}>
          No reports here yet, but {nearby.length === 1 ? "a reporting taluk is" : "reporting taluks are"} within {radius} km:
          {nearby.map((n) => (
            <div key={n.id} style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <RiskDot risk={n.risk} size={7} />
              <span style={{ flex: 1 }}>
                {n.name} <span style={{ color: UI.faint }}>({n.dName})</span>
              </span>
              <strong>{formatNumber(n.cases)}</strong>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

/* ================= statewide overview (no district selected) ================= */

export function OverviewPanel({ districts, totalCases, reportingTaluks, onPick, mode, crossFlows = [] }) {
  const top = districts.slice(0, 8);
  const max = Math.max(1, ...top.map((d) => d.cases));
  return (
    <Card style={{ padding: 14 }}>
      <div style={eyebrow}>Karnataka overview</div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6, marginTop: 8 }}>
        <Stat label={mode === "forecast" ? "Predicted" : "Cases"} value={formatNumber(totalCases)} />
        <Stat label="Districts" value={districts.length} />
        <Stat label="Taluks" value={reportingTaluks} />
      </div>

      <div style={{ ...eyebrow, marginTop: 12, marginBottom: 6 }}>Districts by cases</div>
      {top.length ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          {top.map((d) => (
            <button key={d.key} type="button" onClick={() => onPick(d)} style={listButton(false)}>
              <RiskDot risk={d.risk} />
              <span style={{ flex: 1, minWidth: 0 }}>
                <span
                  style={{
                    display: "block",
                    fontWeight: 600,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {d.name}
                </span>
                <span
                  style={{
                    display: "block",
                    height: 4,
                    marginTop: 3,
                    borderRadius: 4,
                    width: `${Math.max(6, (d.cases / max) * 100)}%`,
                    background: RISK_HEX[d.risk] || "#D0CABD",
                    opacity: 0.75,
                  }}
                />
              </span>
              <strong style={{ fontSize: 12 }}>{formatNumber(d.cases)}</strong>
            </button>
          ))}
        </div>
      ) : (
        <p style={{ fontSize: 12, color: UI.muted, margin: 0 }}>
          No mapped cases for this selection.
        </p>
      )}
      {crossFlows.length ? (
        <div style={{ marginTop: 10, paddingTop: 10, borderTop: `1px solid ${UI.border}` }}>
          <div style={{ ...eyebrow, marginBottom: 4 }}>Cross-district spread</div>
          {crossFlows.slice(0, 3).map((f) => (
            <FlowLine key={`${f.source.id}>${f.target.id}`} f={f} showDistricts />
          ))}
        </div>
      ) : null}
      <p style={{ fontSize: 11, color: UI.faint, margin: "10px 0 0" }}>
        Click a district on the map to see its taluks.
      </p>
    </Card>
  );
}

/* ================= district detail ================= */

export function DistrictPanel({
  district,
  taluks,
  mode,
  forecastDay,
  selectedTalukKey,
  highlightKey,
  talukStatus,
  spread,
  onTalukPick,
  onClose,
}) {
  const [query, setQuery] = useState("");
  const reporting = taluks.filter((t) => t.rows.length > 0).length;
  const diseases = Object.entries(district.diseases).sort((a, b) => b[1] - a[1]);
  const maxDisease = Math.max(1, ...diseases.map(([, n]) => n));
  const change = district.cases - district.prev;

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? taluks.filter((t) => t.name.toLowerCase().includes(q)) : taluks;
  }, [taluks, query]);

  const selected = taluks.find((t) => t.key === selectedTalukKey) || null;

  return (
    <Card style={{ padding: 14, display: "flex", flexDirection: "column", minHeight: 0 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
        <div style={{ minWidth: 0 }}>
          <div style={eyebrow}>Selected district</div>
          <div style={{ fontSize: 18, fontWeight: 700, marginTop: 1 }}>{district.name}</div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close district and return to Karnataka view"
          title="Back to Karnataka"
          style={{ ...iconButton, width: 28, height: 28, borderRadius: 8, background: "#F2F4F7" }}
        >
          <X size={15} />
        </button>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginTop: 10 }}>
        <Stat
          label={mode === "forecast" ? `Predicted (+${forecastDay}w)` : "Reported cases"}
          value={formatNumber(district.cases)}
          hint={
            mode === "forecast" && district.rows.length
              ? `${formatSigned(change)} vs now (${formatNumber(district.prev)})`
              : undefined
          }
        />
        <div
          style={{
            padding: "8px 10px",
            borderRadius: 10,
            background: "#FAF8F3",
            border: `1px solid ${UI.border}`,
          }}
        >
          <div style={{ fontSize: 10, color: UI.muted, marginBottom: 4 }}>Highest risk</div>
          <RiskPill risk={district.risk} />
        </div>
        <Stat
          label="Taluks reporting"
          value={`${reporting}${taluks.length ? ` / ${taluks.length}` : ""}`}
        />
        <Stat
          label="Hotspots"
          value={district.hotspots}
          color={district.hotspots ? RISK_HEX.Critical : undefined}
          hint="High or critical taluks"
        />
      </div>

      {district.stale > 0 && mode === "current" ? (
        <div
          style={{
            marginTop: 8,
            fontSize: 11,
            padding: "6px 8px",
            borderRadius: 8,
            background: "#FFF7E6",
            border: "1px solid #F2D98A",
            color: "#8A5A00",
          }}
        >
          {district.stale} taluk report{district.stale > 1 ? "s are" : " is"} from an earlier week.
        </div>
      ) : null}

      {!district.rows.length ? (
        <div
          style={{
            marginTop: 8,
            fontSize: 11,
            lineHeight: 1.5,
            padding: "8px 10px",
            borderRadius: 8,
            background: "#F7F7F5",
            color: UI.muted,
          }}
        >
          {mode === "forecast"
            ? "No forecast for this district — no taluk here has reports for this disease yet."
            : "No cases reported in this district for this disease."}{" "}
          Its taluks remain available for monitoring.
        </div>
      ) : null}

      <SpreadSection spread={spread} hasCases={district.rows.length > 0} mode={mode} />

      {diseases.length > 1 ? (
        <div style={{ marginTop: 10 }}>
          <div style={{ ...eyebrow, marginBottom: 4 }}>Cases by disease</div>
          {diseases.map(([name, n]) => (
            <div key={name} style={{ fontSize: 11, marginBottom: 4 }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>{name}</span>
                <strong>{formatNumber(n)}</strong>
              </div>
              <div style={{ height: 4, borderRadius: 4, background: "#F2EFE8" }}>
                <div
                  style={{
                    height: 4,
                    borderRadius: 4,
                    width: `${(n / maxDisease) * 100}%`,
                    background: UI.ink,
                    opacity: 0.7,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div
        style={{
          marginTop: 10,
          paddingTop: 10,
          borderTop: `1px solid ${UI.border}`,
          display: "flex",
          flexDirection: "column",
          minHeight: 0,
          flex: "1 1 auto",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div style={eyebrow}>Taluks</div>
          {talukStatus === "loading" ? (
            <span style={{ fontSize: 10, color: UI.faint }}>Loading outlines…</span>
          ) : null}
        </div>

        {taluks.length > 8 ? (
          <label
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              marginTop: 6,
              padding: "5px 8px",
              borderRadius: 8,
              border: `1px solid ${UI.border}`,
              background: "#fff",
            }}
          >
            <Search size={13} color={UI.faint} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Find a taluk"
              aria-label="Find a taluk"
              style={{
                border: "none",
                outline: "none",
                fontSize: 12,
                width: "100%",
                background: "transparent",
                color: UI.ink,
                fontFamily: FONT,
              }}
            />
          </label>
        ) : null}

        <div
          style={{
            marginTop: 6,
            overflowY: "auto",
            minHeight: 60,
            maxHeight: 220,
            display: "flex",
            flexDirection: "column",
            gap: 1,
          }}
        >
          {shown.map((t) => {
            const active = t.key === selectedTalukKey;
            const mine = t.key === highlightKey;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => onTalukPick(t)}
                style={listButton(active, mine)}
                aria-pressed={active}
              >
                <RiskDot risk={t.risk} />
                <span
                  style={{
                    flex: 1,
                    minWidth: 0,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    color: t.rows.length ? UI.ink : UI.muted,
                  }}
                >
                  {t.name}
                  {mine ? (
                    <span style={{ fontSize: 10, color: UI.focus, marginLeft: 6 }}>your taluk</span>
                  ) : null}
                </span>
                <strong style={{ color: t.rows.length ? UI.ink : UI.faint }}>
                  {t.rows.length ? formatNumber(t.cases) : "–"}
                </strong>
              </button>
            );
          })}
          {!shown.length ? (
            <p style={{ fontSize: 11, color: UI.faint, margin: "6px 0" }}>
              {taluks.length ? "No taluk matches that search." : "No taluks to show yet."}
            </p>
          ) : null}
        </div>

        {talukStatus === "error" ? (
          <p style={{ fontSize: 10, color: UI.faint, margin: "6px 0 0" }}>
            Taluk boundaries are unavailable; this list is built from submitted reports.
          </p>
        ) : null}
      </div>

      {selected ? <TalukDetail taluk={selected} mode={mode} /> : null}
    </Card>
  );
}

function TalukDetail({ taluk, mode }) {
  const diseases = Object.entries(taluk.diseases).sort((a, b) => b[1] - a[1]);
  const row = taluk.rows[0];
  const change = taluk.cases - taluk.prev;
  const date = row?.date;
  const confidence = Number(row?.confidence);
  return (
    <div
      style={{
        marginTop: 10,
        padding: 10,
        borderRadius: 10,
        background: "#F5F8FF",
        border: "1px solid #D5E0F7",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
        <strong style={{ fontSize: 13 }}>{taluk.name}</strong>
        <RiskPill risk={taluk.risk} small />
      </div>
      {taluk.rows.length ? (
        <div style={{ fontSize: 11, color: UI.inkSoft, marginTop: 6, lineHeight: 1.6 }}>
          {mode === "forecast" ? (
            <>
              Now (latest report) {formatNumber(taluk.prev)} → predicted <strong>{formatNumber(taluk.cases)}</strong>{" "}
              <span style={{ color: changeColor(change), fontWeight: 600 }}>({formatSigned(change)})</span>
              {Number.isFinite(confidence) ? (
                <>
                  <br />
                  Model confidence: <strong>{Math.round(confidence * 100)}%</strong>
                </>
              ) : null}
            </>
          ) : (
            <>
              Reported cases: <strong>{formatNumber(taluk.cases)}</strong>
            </>
          )}
          {diseases.length > 1
            ? diseases.map(([name, n]) => (
                <div key={name}>
                  {name}: <strong>{formatNumber(n)}</strong>
                </div>
              ))
            : null}
          {date ? (
            <div style={{ color: UI.faint }}>
              {mode === "forecast" ? "Week of " : "Report week of "}
              {formatDate(date)}
              {row?.stale ? " · older than latest week" : ""}
            </div>
          ) : null}
        </div>
      ) : (
        <div style={{ fontSize: 11, color: UI.muted, marginTop: 6 }}>
          No cases reported for this taluk.
        </div>
      )}
    </div>
  );
}

/* ================= legend ================= */

export function Legend({ open, onToggle, mode, showHeat, showFlows, showChanges, showAreas, heatMax = 0, hasHighlight, radiusKm = 50 }) {
  return (
    <Card style={{ padding: open ? "10px 12px" : "6px 10px", fontSize: 11, width: open ? 240 : "auto" }}>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
          width: "100%",
          border: "none",
          background: "transparent",
          padding: 0,
          cursor: "pointer",
          fontWeight: 700,
          fontSize: 12,
          color: UI.ink,
          fontFamily: FONT,
        }}
      >
        How to read the map
        <ChevronDown
          size={14}
          style={{ transform: open ? "rotate(180deg)" : "none", transition: "transform .2s" }}
        />
      </button>

      {open ? (
        <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 4, maxWidth: 230 }}>
          {showHeat ? (
            <div>
              <div style={{ fontWeight: 600, marginBottom: 2 }}>Spread intensity (heat)</div>
              <div style={{ height: 8, borderRadius: 4, background: HEAT_GRADIENT_CSS }} />
              <div style={{ display: "flex", justifyContent: "space-between", color: UI.faint, fontSize: 10 }}>
                <span>few cases</span>
                <span>{heatMax ? `${formatNumber(heatMax)}+ cases` : "many cases"}</span>
              </div>
              <div style={{ color: UI.faint, fontSize: 10, lineHeight: 1.35 }}>
                Same colour scale for every week, so heat grows or fades with the forecast.
              </div>
            </div>
          ) : null}

          {showFlows ? (
            <div style={{ display: "flex", alignItems: "flex-start", gap: 7, marginTop: 2 }}>
              <span style={{ color: RISK_HEX.High, fontSize: 13, lineHeight: 1, width: 18, textAlign: "center" }}>
                ━▶
              </span>
              <span style={{ lineHeight: 1.35 }}>
                Likely spread direction: from a taluk with more cases to a neighbour within {radiusKm} km.
                Thicker = stronger.
              </span>
            </div>
          ) : null}

          {showChanges ? (
            <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
              <span style={{ fontWeight: 700, color: RISK_HEX.Critical, width: 18 }}>+3</span>
              <span style={{ lineHeight: 1.3 }}>Changed in latest update (red up, green down)</span>
            </div>
          ) : null}

          <div style={{ borderTop: `1px solid ${UI.border}`, margin: "4px 0" }} />
          <div style={{ fontWeight: 600 }}>Taluk risk level (dot colour{showAreas ? " / area colour" : ""})</div>
          {RISK_ORDER.map((r) => (
            <div key={r} style={{ display: "flex", alignItems: "center", gap: 7 }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: RISK_HEX[r] }} />
              <span style={{ flex: 1 }}>{r}</span>
              <span style={{ color: UI.faint, fontSize: 10 }}>{RISK_RANGES[r]}</span>
            </div>
          ))}
          <div style={{ color: UI.faint, fontSize: 10 }}>Dot size = number of cases</div>
          {hasHighlight ? (
            <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", border: `2px solid ${UI.ink}` }} />
              Your taluk
            </div>
          ) : null}
          {mode === "forecast" ? (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                <span style={{ width: 10, height: 10, borderRadius: "50%", border: `2px solid ${RISK_HEX.Critical}` }} />
                Ring: rising vs now
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                <span style={{ width: 10, height: 10, borderRadius: "50%", border: `2px solid ${RISK_HEX.Low}` }} />
                Ring: falling vs now
              </div>
              <p style={{ margin: "4px 0 0", fontSize: 10, color: UI.faint, lineHeight: 1.4 }}>
                Forecasts are model estimates of possible spread, not certain outcomes.
              </p>
            </>
          ) : null}
        </div>
      ) : null}
    </Card>
  );
}

/* ================= controls ================= */

export function MapControls({
  onZoomIn,
  onZoomOut,
  onReset,
  is3D,
  onToggle3D,
  layersOn,
  onToggleLayer,
}) {
  const [menu, setMenu] = useState(false);
  const divider = { height: 1, background: UI.border };
  return (
    <div style={{ display: "flex", alignItems: "flex-end", gap: 8 }}>
      {menu ? (
        <Card style={{ padding: "8px 10px", fontSize: 12 }}>
          <div style={{ ...eyebrow, marginBottom: 4 }}>Map layers</div>
          {[
            ["heat", "Spread intensity (heat)"],
            ["flows", "Spread direction arrows"],
            ["markers", "Taluk dots"],
            ["areas", "Risk colours on areas"],
            ["labels", "Place names"],
          ].map(([key, label]) => (
            <label
              key={key}
              style={{ display: "flex", alignItems: "center", gap: 7, padding: "3px 0", cursor: "pointer" }}
            >
              <input type="checkbox" checked={!!layersOn[key]} onChange={() => onToggleLayer(key)} />
              {label}
            </label>
          ))}
        </Card>
      ) : null}
      <Card style={{ overflow: "hidden", display: "flex", flexDirection: "column" }}>
        <button type="button" style={iconButton} onClick={onZoomIn} aria-label="Zoom in" title="Zoom in">
          <Plus size={16} />
        </button>
        <div style={divider} />
        <button type="button" style={iconButton} onClick={onZoomOut} aria-label="Zoom out" title="Zoom out">
          <Minus size={16} />
        </button>
        <div style={divider} />
        <button
          type="button"
          style={iconButton}
          onClick={onReset}
          aria-label="Reset view to Karnataka"
          title="Reset view"
        >
          <RotateCcw size={15} />
        </button>
        <div style={divider} />
        <button
          type="button"
          style={{ ...iconButton, color: is3D ? UI.focus : UI.ink, background: is3D ? "#EEF3FF" : "transparent" }}
          onClick={onToggle3D}
          aria-pressed={is3D}
          aria-label="Toggle 3D view"
          title={is3D ? "Switch to flat map" : "Switch to 3D (height = cases)"}
        >
          <Box size={15} />
        </button>
        <div style={divider} />
        <button
          type="button"
          style={{ ...iconButton, color: menu ? UI.focus : UI.ink }}
          onClick={() => setMenu((m) => !m)}
          aria-expanded={menu}
          aria-label="Map layers"
          title="Map layers"
        >
          <Layers size={15} />
        </button>
      </Card>
    </div>
  );
}

/* ================= notices ================= */

export function Notice({ children, onRetry, tone = "warn" }) {
  const warn = tone === "warn";
  return (
    <Card
      style={{
        padding: "7px 10px",
        fontSize: 12,
        display: "flex",
        alignItems: "center",
        gap: 8,
        background: warn ? "#FFF7E6" : "rgba(255,255,255,0.97)",
        borderColor: warn ? "#F2D98A" : UI.border,
        color: warn ? "#8A5A00" : UI.inkSoft,
      }}
    >
      {warn ? <AlertTriangle size={14} /> : null}
      {tone === "loading" ? <RefreshCw size={13} className="animate-spin" /> : null}
      <span>{children}</span>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          style={{
            border: "none",
            background: "transparent",
            fontWeight: 700,
            textDecoration: "underline",
            cursor: "pointer",
            color: "inherit",
            fontSize: 12,
            fontFamily: FONT,
          }}
        >
          Retry
        </button>
      ) : null}
    </Card>
  );
}
