import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  AlertCircle,
} from "lucide-react";

import {
  api,
  DISEASES,
} from "../../api";

import RiskBadge from "../../components/RiskBadge";
import SpreadMapLazy from "../../components/spread/SpreadMapLazy";
<<<<<<< HEAD
import { REPORTABLE_DISEASES } from "../../components/spread/mapTheme";

// Static list + anything reportable that it lacks (e.g. Tuberculosis, COVID-19)
const DISEASE_OPTIONS = [
  ...DISEASES,
  ...REPORTABLE_DISEASES.filter((d) => !DISEASES.includes(d)),
];

const lower = (v) => String(v || "").trim().toLowerCase();
const talukKeyOf = (p) => p.taluk_id ?? `name:${lower(p.taluk_name)}`;
=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5

export default function RiskMap({
  location,
  predictions: providedPredictions,
}) {
  const [loadedPredictions, setLoadedPredictions] =
    useState([]);

  const hasProvidedPredictions =
    Array.isArray(providedPredictions);

  const predictions =
    hasProvidedPredictions
      ? providedPredictions
      : loadedPredictions;

  const [disease, setDisease] =
    useState("");

  const [error, setError] =
    useState("");

  const [selectedId] =
    useState(location.taluk?.id || null);

<<<<<<< HEAD
  // disease currently shown on the map (the map's own tab)
  const [mapDisease, setMapDisease] =
    useState("");

=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
  // taluk picked on the real map (map -> Selected Area panel)
  const [mapPick, setMapPick] =
    useState(null);

  useEffect(() => {
    if (hasProvidedPredictions) {
      return undefined;
    }

    api
      .getLatestPredictions({
        state_id: location.state?.id,
        district_id:
          location.district?.id,
        taluk_id:
          location.taluk?.id,
      })

      .then(setLoadedPredictions)

      .catch((e) =>
        setError(e.message)
      );

  }, [
    location.state?.id,
    location.district?.id,
    location.taluk?.id,
    hasProvidedPredictions,
  ]);

  const filtered = useMemo(
    () =>
      disease
        ? predictions.filter(
          (p) =>
            p.disease === disease
        )
        : predictions,
    [predictions, disease]
  );

  const effectiveSelectedId =
    location.taluk?.id ||
    selectedId;

  const entries = useMemo(() => {

    const grouped = new Map();

    filtered.forEach((p) => {

<<<<<<< HEAD
      // /admin/predictions sends taluk_name but no taluk_id: group by name then
      const key = talukKeyOf(p);

      if (!grouped.has(key)) {

        grouped.set(
          key,
          {
            taluk_id: key,
=======
      if (!grouped.has(p.taluk_id)) {

        grouped.set(
          p.taluk_id,
          {
            taluk_id: p.taluk_id,
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
            taluk_name:
              p.taluk_name,
            current_cases: 0,
            predicted_cases: 0,
            risk_level: "Low",
            trend: p.trend,
            confidence:
              p.confidence,
            top_disease:
              p.disease,
          }
        );

      }

      const item =
<<<<<<< HEAD
        grouped.get(talukKeyOf(p));
=======
        grouped.get(p.taluk_id);
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5

      item.current_cases +=
        p.current_cases;

      item.predicted_cases +=
        p.predicted_cases;

      const rank = {
        Low: 0,
        Moderate: 1,
        High: 2,
        Critical: 3,
      };

      if (
        (rank[p.risk_level] ?? 0) >
        (rank[item.risk_level] ?? 0)
      ) {

        item.risk_level =
          p.risk_level;

        item.top_disease =
          p.disease;

        item.trend =
          p.trend;

        item.confidence =
          p.confidence;
      }

    });

    return Array.from(
      grouped.values()
    ).map((entry) => ({
      ...entry,

      is_selected:
        entry.taluk_id ===
        (
          effectiveSelectedId ||
          filtered[0]?.taluk_id
        ),
    }));

  }, [
    filtered,
    effectiveSelectedId,
  ]);

  const scope =
    location.taluk?.name ||
    location.district?.name ||
    location.state?.name ||
    "All available locations";

  return (
    <div>

      <div className="flex flex-wrap items-end justify-between gap-4 mb-5">

        <div>

          <p className="text-[11px] uppercase tracking-[0.14em] font-semibold text-[#9A9489]">
            Geographic surveillance
          </p>

          <h2 className="text-[20px] font-semibold text-[#1F3144] mt-1">
            Risk Map
          </h2>

          <p className="text-[13px] text-[#7A8598] mt-1">
            Prediction risk across the selected geographic scope: {scope}.
          </p>

        </div>

        <div className="flex items-center gap-3">
          <select
            value={disease}
            onChange={(e) =>
              setDisease(e.target.value)
            }
            className="rounded-xl border border-[#E8E2D8] bg-white px-3 py-2.5 text-[13px] text-[#1F3144]"
          >

            <option value="">
              All Diseases
            </option>

<<<<<<< HEAD
            {DISEASE_OPTIONS.map((d) => (
=======
            {DISEASES.map((d) => (
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
              <option
                key={d}
                value={d}
              >
                {d}
              </option>
            ))}

          </select>
        </div>

      </div>

      {error && (
        <div className="mb-4 rounded-xl bg-[#FBEAEA] border border-[#F1C7C7] p-3 text-[13px] text-[#C62828]">
          {error}
        </div>
      )}

      <div className="space-y-5">
        <SpreadMapLazy
          district={location.district?.name || ""}
          highlightTaluk={location.taluk?.name || ""}
          disease={disease}
<<<<<<< HEAD
          onDiseaseChange={(d) => {
            setDisease(d);
            setMapDisease(d);
          }}
          onTalukSelect={(name, details) => {
            setMapPick(name ? { name, details: details || null } : null);
            if (details?.disease) setMapDisease(details.disease);
          }}
          belowMap={
            <SelectedArea
              pick={mapPick}
              predictions={predictions}
              disease={disease || mapDisease}
              fallbackEntry={entries.find(
                (e) =>
                  (effectiveSelectedId && e.taluk_id === effectiveSelectedId) ||
                  (location.taluk?.name && lower(e.taluk_name) === lower(location.taluk?.name))
              )}
            />
          }
        />
      </div>

    </div>
  );
}

function SelectedArea({ pick, predictions, disease, fallbackEntry }) {
  let body;
  if (pick?.name) {
    const rows = predictions.filter(
      (p) => lower(p.taluk_name) === lower(pick.name) && (!disease || p.disease === disease)
    );
    const d = pick.details;
    if (rows.length) {
      const top = rows.reduce((a, b) => (b.predicted_cases > a.predicted_cases ? b : a));
      body = (
        <RiskDetails
          entry={{
            taluk_name: pick.name,
            current_cases: rows.reduce((n, r) => n + (r.current_cases || 0), 0),
            predicted_cases: rows.reduce((n, r) => n + (r.predicted_cases || 0), 0),
            risk_level: top.risk_level,
            trend: top.trend,
            confidence: top.confidence,
            top_disease: rows.length > 1 ? top.disease : disease || top.disease,
          }}
          note={d ? `Latest weekly report: ${d.current} case${d.current === 1 ? "" : "s"}${d.date ? ` (week of ${d.date})` : ""}.` : ""}
        />
      );
    } else if (d && d.current !== null && d.current !== undefined) {
      // no stored ML prediction: use the same numbers the map shows
      body = (
        <RiskDetails
          entry={{
            taluk_name: pick.name,
            current_cases: d.current,
            predicted_cases: d.predicted ?? "—",
            risk_level: d.risk,
            trend: d.trend,
            confidence: d.confidence,
            top_disease: d.disease,
          }}
          note="From the latest weekly report and the spread-map forecast (+1 week)."
        />
      );
    } else {
      body = (
        <div>
          <h4 className="text-[18px] font-semibold text-[#1F3144]">{pick.name}</h4>
          <p className="mt-2 text-[13px] leading-5 text-[#7A8598]">
            No reports{disease ? ` for ${disease}` : ""} from this taluk yet.
          </p>
        </div>
      );
    }
  } else if (fallbackEntry) {
    body = <RiskDetails entry={fallbackEntry} />;
  } else {
    body = (
      <p className="text-[13px] leading-5 text-[#7A8598]">
        Click a taluk on the map or in the list to inspect current and predicted cases.
      </p>
    );
  }

  return (
    <div className="bg-white rounded-2xl border border-[#E8E2D8] p-5">
      <div className="flex items-center gap-2 mb-4">
        <AlertCircle size={18} className="text-[#0B7A33]" />
        <h3 className="font-semibold text-[15px] text-[#1F3144]">
          Selected Area
        </h3>
      </div>
      {body}
=======
          onDiseaseChange={setDisease}
          showAnalytics={false}
          onTalukSelect={(name) => {
            const hit = entries.find((e) => e.taluk_name === name);
            if (hit) setMapPick(hit.taluk_id);
          }}
        />

        <div className="bg-white rounded-2xl border border-[#E8E2D8] p-5">
          <div className="flex items-center gap-2 mb-4">
            <AlertCircle size={18} className="text-[#0B7A33]" />
            <h3 className="font-semibold text-[15px] text-[#1F3144]">
              Selected Area
            </h3>
          </div>
          {(() => {
            const pickedId = mapPick || effectiveSelectedId;
            const picked = entries.find((e) => e.taluk_id === pickedId);
            return picked ? (
              <RiskDetails entry={picked} />
            ) : (
              <p className="text-[13px] leading-5 text-[#7A8598]">
                Click a taluk on the map or in the list to inspect current and predicted cases.
              </p>
            );
          })()}
        </div>
      </div>

>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
    </div>
  );
}

function RiskDetails({
  entry,
<<<<<<< HEAD
  note = "",
=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
}) {
  return (
    <div>

      <h4 className="text-[18px] font-semibold text-[#1F3144]">
        {entry.taluk_name}
      </h4>

      <div className="mt-4 space-y-3 text-[13px]">

        <Row
          label="Current Cases"
          value={entry.current_cases}
        />

        <Row
          label="Predicted Cases"
          value={entry.predicted_cases}
        />

        <div className="flex items-center justify-between">

          <span className="text-[#7A8598]">
            Risk Level
          </span>

          <RiskBadge
            level={entry.risk_level}
          />

        </div>

        <Row
          label="Trend"
<<<<<<< HEAD
          value={entry.trend || "—"}
=======
          value={entry.trend}
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
        />

        <Row
          label="Confidence"
<<<<<<< HEAD
          value={
            Number.isFinite(Number(entry.confidence))
              ? `${Math.round(Number(entry.confidence) * 100)}%`
              : "—"
          }
=======
          value={`${Math.round(
            entry.confidence * 100
          )}%`}
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
        />

        {entry.top_disease && (
          <Row
<<<<<<< HEAD
            label="Disease"
=======
            label="Leading Disease"
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
            value={entry.top_disease}
          />
        )}

      </div>

<<<<<<< HEAD
      {note ? (
        <p className="mt-4 text-[12px] leading-5 text-[#7A8598]">{note}</p>
      ) : null}

=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
    </div>
  );
}

function Row({
  label,
  value,
}) {
  return (
    <div className="flex items-center justify-between gap-4">

      <span className="text-[#7A8598]">
        {label}
      </span>

      <span className="font-medium text-[#1F3144] text-right">
        {value}
      </span>

    </div>
  );
}