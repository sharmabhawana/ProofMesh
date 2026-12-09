import { useState, useEffect } from "react";
import {
  Calculator,
  FileCheck2,
  Database,
  LockKeyhole,
  ShieldAlert,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import TrustGauge from "../components/TrustGauge";
import LoadingState from "../components/LoadingState";
import ErrorState from "../components/ErrorState";
import dashboardService from "../services/dashboardService";

export default function TrustAnalytics({
  trustData,
  isLoading,
  error,
  onRefresh,
  onNavigate,
}) {
  const [datasets, setDatasets] = useState([]);
  const [selectedDsId, setSelectedDsId] = useState("");
  const [dsTrustDetail, setDsTrustDetail] = useState(null);

  useEffect(() => {
    let active = true;
    dashboardService
      .getAnalyzedDatasets()
      .then((list) => {
        if (!active || !Array.isArray(list)) return;
        setDatasets(list);
        if (list.length > 0) {
          setSelectedDsId(list[0].dataset_id);
          return dashboardService.getAnalyzedDatasetDetail(list[0].dataset_id).then((d) => {
            if (active) setDsTrustDetail(d);
          });
        }
        return null;
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const handleSelectDataset = async (dsId) => {
    setSelectedDsId(dsId);
    if (!dsId) {
      setDsTrustDetail(null);
      return;
    }
    try {
      const d = await dashboardService.getAnalyzedDatasetDetail(dsId);
      setDsTrustDetail(d);
    } catch {
      setDsTrustDetail(null);
    }
  };

  if (isLoading && !trustData) {
    return <LoadingState message="Computing ProofMesh rule-based trust assessment..." />;
  }

  if (error && !trustData) {
    return (
      <ErrorState
        title="Failed to calculate trust analytics"
        message={error}
        onRetry={onRefresh}
      />
    );
  }

  const isEmptyWorkspace = Boolean(trustData?.is_empty || trustData?.trust_score == null);
  const trustScore = trustData?.trust_score ?? 0;
  const category = trustData?.trust_category || (isEmptyWorkspace ? "No Data" : "Low");
  const metrics = trustData?.metrics || {};
  const weights = trustData?.weights || {
    source_reliability: 0.4,
    provenance_completeness: 0.3,
    integrity_verification: 0.3,
  };

  const chartData = [
    {
      name: "Source Reliability",
      score: metrics.source_reliability?.score ?? 0,
      weight: "40%",
      contribution: (
        (metrics.source_reliability?.score ?? 0) * (weights.source_reliability ?? 0.4)
      ).toFixed(1),
      color: "#3b82f6",
    },
    {
      name: "Provenance Completeness",
      score: metrics.provenance_completeness?.score ?? 0,
      weight: "30%",
      contribution: (
        (metrics.provenance_completeness?.score ?? 0) * (weights.provenance_completeness ?? 0.3)
      ).toFixed(1),
      color: "#8b5cf6",
    },
    {
      name: "Integrity Verification",
      score: metrics.integrity_verification?.score ?? 0,
      weight: "30%",
      contribution: (
        (metrics.integrity_verification?.score ?? 0) * (weights.integrity_verification ?? 0.3)
      ).toFixed(1),
      color: "#10b981",
    },
  ];

  return (
    <div
      className="page-container"
      style={{ display: "flex", flexDirection: "column", gap: "24px" }}
    >
      {/* Header */}
      <div
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
        }}
      >
        <div className="eyebrow">MATHEMATICAL PROVENANCE SCORING</div>
        <h2 style={{ fontSize: "22px", fontWeight: 750, color: "var(--text)", margin: "4px 0" }}>
          Trust Analytics & Scoring Engine
        </h2>
        <p style={{ color: "var(--muted)", fontSize: "13px", margin: 0, maxWidth: 680 }}>
          ProofMesh quantifies autonomous AI trust using a multi-factor provenance model. Scores reflect trace completeness, explicit source attribution, and SHA-256 chain verification.
        </p>
      </div>

      {isEmptyWorkspace && (
        <div
          className="panel"
          style={{
            padding: "22px 24px",
            borderRadius: "14px",
            border: "1px dashed rgba(37, 99, 235, 0.35)",
            background: "rgba(37, 99, 235, 0.06)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "14px",
          }}
        >
          <div>
            <h3 style={{ fontSize: "16px", fontWeight: 700, margin: "0 0 4px", color: "var(--text)" }}>
              No Trust Assessment Data Yet
            </h3>
            <p style={{ fontSize: "13px", color: "var(--muted)", margin: 0 }}>
              {trustData?.message || "Upload a dataset or execute an AI workflow to generate your workspace's verifiable trust score."}
            </p>
          </div>
          {onNavigate && (
            <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
              <button type="button" className="button button-primary" onClick={() => onNavigate("analyzer")}>
                Analyze First Dataset
              </button>
              <button type="button" className="button button-secondary" onClick={() => onNavigate("create-workflow")}>
                Create AI Workflow
              </button>
            </div>
          )}
        </div>
      )}

      {/* Top Row: Gauge + Formula Breakdown */}
      <div className="responsive-grid-auto">
        {/* Gauge card */}
        <article
          className="panel"
          style={{
            background: "var(--panel)",
            border: "1px solid var(--border)",
            borderRadius: "14px",
            padding: "28px 24px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <span className="eyebrow" style={{ marginBottom: "16px" }}>
            COMPOSITE TRUST INDEX
          </span>
          <TrustGauge
            score={trustScore}
            category={category}
            size={220}
            showNote={true}
          />
        </article>

        {/* Formula breakdown card */}
        <article
          className="panel"
          style={{
            background: "var(--panel)",
            border: "1px solid var(--border)",
            borderRadius: "14px",
            padding: "24px",
            display: "flex",
            flexDirection: "column",
            gap: "16px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Calculator size={18} style={{ color: "var(--accent)" }} />
            <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
              Scoring Formulation & Weights
            </h3>
          </div>

          <div
            style={{
              padding: "12px 14px",
              background: "var(--panel-soft)",
              border: "1px solid var(--border)",
              borderRadius: "8px",
              fontFamily: "monospace",
              fontSize: "12px",
              color: "var(--accent)",
              lineHeight: 1.6,
            }}
          >
            Trust Score = (0.40 × Source_Reliability) + (0.30 × Provenance_Completeness) + (0.30 × Integrity_Verification)
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            {chartData.map((item) => (
              <div
                key={item.name}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "10px 14px",
                  background: "var(--panel-soft)",
                  borderRadius: "8px",
                  border: "1px solid var(--border)",
                }}
              >
                <div>
                  <strong style={{ fontSize: "13px", color: "var(--text)" }}>{item.name}</strong>
                  <div style={{ fontSize: "11px", color: "var(--muted)" }}>
                    Weight: {item.weight} · Score: {item.score}/100
                  </div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <span style={{ fontSize: "14px", fontWeight: 750, color: item.color }}>
                    +{item.contribution}
                  </span>
                  <div style={{ fontSize: "10px", color: "var(--subtle)" }}>pts contribution</div>
                </div>
              </div>
            ))}
          </div>
        </article>
      </div>

      {/* Contribution Bar Chart */}
      <section
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <h3 style={{ fontSize: "17px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
          Component Contribution Comparison
        </h3>

        <div style={{ height: "260px", width: "100%" }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 10, right: 30, left: 40, bottom: 10 }}
            >
              <XAxis type="number" domain={[0, 100]} stroke="var(--muted)" fontSize={11} />
              <YAxis
                type="category"
                dataKey="name"
                stroke="var(--muted)"
                fontSize={11}
                width={160}
              />
              <Tooltip
                contentStyle={{
                  background: "var(--panel)",
                  borderColor: "var(--border)",
                  borderRadius: "8px",
                  fontSize: "12px",
                  color: "var(--text)",
                }}
                formatter={(val) => [`${val}/100`, "Raw Score"]}
              />
              <Bar dataKey="score" radius={[0, 6, 6, 0]}>
                {chartData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Component Metric Details Breakdown Cards */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: "20px",
        }}
      >
        {/* Source Reliability */}
        <div
          style={{
            padding: "20px",
            background: "var(--panel)",
            border: "1px solid var(--border)",
            borderRadius: "12px",
            display: "flex",
            flexDirection: "column",
            gap: "10px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Database size={18} style={{ color: "#3b82f6" }} />
            <h4 style={{ margin: 0, fontSize: "14px", fontWeight: 700, color: "var(--text)" }}>
              Source Reliability ({metrics.source_reliability?.score ?? 0}/100)
            </h4>
          </div>
          <p style={{ fontSize: "12px", color: "var(--muted)", margin: 0, lineHeight: 1.5 }}>
            Measures the percentage of evidence-captured events that explicitly record an identifiable external source.
          </p>
          <div style={{ fontSize: "11px", color: "var(--subtle)" }}>
            Identified Sources: {metrics.source_reliability?.details?.identified_sources ?? 0} /{" "}
            {metrics.source_reliability?.details?.evidence_events ?? 0} evidence events
          </div>
        </div>

        {/* Provenance Completeness */}
        <div
          style={{
            padding: "20px",
            background: "var(--panel)",
            border: "1px solid var(--border)",
            borderRadius: "12px",
            display: "flex",
            flexDirection: "column",
            gap: "10px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <FileCheck2 size={18} style={{ color: "#8b5cf6" }} />
            <h4 style={{ margin: 0, fontSize: "14px", fontWeight: 700, color: "var(--text)" }}>
              Provenance Completeness ({metrics.provenance_completeness?.score ?? 0}/100)
            </h4>
          </div>
          <p style={{ fontSize: "12px", color: "var(--muted)", margin: 0, lineHeight: 1.5 }}>
            Ensures that core schema fields (<code>event_id</code>, <code>timestamp</code>, <code>event_type</code>, <code>agent</code>) are populated on all events.
          </p>
          <div style={{ fontSize: "11px", color: "var(--subtle)" }}>
            Complete Events: {metrics.provenance_completeness?.details?.complete_events ?? 0} /{" "}
            {metrics.provenance_completeness?.details?.total_events ?? 0} total events
          </div>
        </div>

        {/* Integrity Verification */}
        <div
          style={{
            padding: "20px",
            background: "var(--panel)",
            border: "1px solid var(--border)",
            borderRadius: "12px",
            display: "flex",
            flexDirection: "column",
            gap: "10px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <LockKeyhole size={18} style={{ color: "#10b981" }} />
            <h4 style={{ margin: 0, fontSize: "14px", fontWeight: 700, color: "var(--text)" }}>
              Integrity Verification ({metrics.integrity_verification?.score ?? 0}/100)
            </h4>
          </div>
          <p style={{ fontSize: "12px", color: "var(--muted)", margin: 0, lineHeight: 1.5 }}>
            Binary score gate: 100 points if the entire SHA-256 genesis hash chain validates without error, 0 points if tampering is detected.
          </p>
          <div style={{ fontSize: "11px", color: "var(--subtle)" }}>
            Chain Status: {metrics.integrity_verification?.message || "Verified"}
          </div>
        </div>
      </div>

      {/* Deductions & Warnings (when applicable) */}
      {(trustData?.warning || trustData?.deduction_reasons?.length > 0) && (
        <div
          style={{
            padding: "16px 20px",
            background: trustData?.warning ? "rgba(239, 68, 68, 0.08)" : "rgba(245, 158, 11, 0.08)",
            border: `1px solid ${trustData?.warning ? "rgba(239, 68, 68, 0.3)" : "rgba(245, 158, 11, 0.3)"}`,
            borderRadius: "10px",
            fontSize: "12px",
            color: "var(--text)",
          }}
        >
          {trustData?.warning && (
            <div style={{ color: "#ef4444", fontWeight: 700, marginBottom: "6px" }}>
              Warning: {trustData.warning}
            </div>
          )}
          {trustData?.deduction_reasons?.length > 0 && (
            <div>
              <strong style={{ display: "block", marginBottom: "4px" }}>Reasons for Score Deduction:</strong>
              <ul style={{ margin: 0, paddingLeft: "18px", color: "var(--muted)", lineHeight: 1.6 }}>
                {trustData.deduction_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Limitations note */}
      {trustData?.limitations?.length > 0 && (
        <div
          style={{
            padding: "16px 20px",
            background: "var(--panel-soft)",
            border: "1px solid var(--border)",
            borderRadius: "10px",
            fontSize: "12px",
            color: "var(--muted)",
          }}
        >
          <strong style={{ color: "var(--text)", display: "block", marginBottom: "6px" }}>
            Rule-Based Provenance Assessment Transparency Notes:
          </strong>
          <ul style={{ margin: 0, paddingLeft: "18px", lineHeight: 1.6 }}>
            {trustData.limitations.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Dataset-Level Evidence-Based Trust Inspector (Section 9) */}
      <div className="panel" style={{ padding: "22px", borderRadius: "14px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px", marginBottom: "14px" }}>
          <div>
            <div className="eyebrow">DATASET EVIDENCE-BASED TRUST</div>
            <h3 style={{ margin: "4px 0 0", fontSize: "16px" }}>
              Per-Dataset Verification &amp; Evidence Distinctions
            </h3>
          </div>
          {datasets.length > 0 && (
            <select value={selectedDsId} onChange={(e) => handleSelectDataset(e.target.value)} style={{ minWidth: "240px", padding: "8px 10px" }}>
              {datasets.map((d) => (
                <option key={d.dataset_id} value={d.dataset_id}>
                  {d.dataset_name} ({d.verification_status})
                </option>
              ))}
            </select>
          )}
        </div>

        {!dsTrustDetail?.trust_assessment ? (
          <p style={{ fontSize: "12.5px", color: "var(--muted)", margin: 0 }}>
            Import or upload a dataset in the Provenance Analyzer to inspect its 6-factor evidence trust breakdown.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "10px", fontSize: "12px" }}>
              <div style={{ padding: "12px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                <div style={{ color: "var(--muted)", fontSize: "11px" }}>Dataset Confidence Index</div>
                <strong style={{ fontSize: "16px" }}>
                  {dsTrustDetail.trust_assessment.confidence_index} / 100
                </strong>
                <div style={{ fontSize: "11px", color: "var(--muted)" }}>{dsTrustDetail.trust_assessment.trust_category}</div>
              </div>
              {Object.entries(dsTrustDetail.trust_assessment.evidence_distinctions || {}).map(([key, val]) => (
                <div key={key} style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "10.5px", textTransform: "capitalize" }}>
                    {key.replaceAll("_", " ")}
                  </div>
                  <strong style={{ color: val ? (key.includes("mismatch") || key.includes("unknown") ? "#ef4444" : "#10b981") : "var(--muted)" }}>
                    {val ? "YES" : "NO"}
                  </strong>
                </div>
              ))}
            </div>

            {dsTrustDetail.trust_assessment.flagged_dependent_workflows?.length > 0 && (
              <div style={{ padding: "12px", borderRadius: "8px", background: "rgba(239, 68, 68, 0.1)", border: "1px solid rgba(239, 68, 68, 0.3)", fontSize: "12px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "6px", color: "#ef4444", fontWeight: 700, marginBottom: "6px" }}>
                  <ShieldAlert size={15} />
                  <span>Dependent Workflows Flagged for Integrity Review</span>
                </div>
                {dsTrustDetail.trust_assessment.flagged_dependent_workflows.map((fw) => (
                  <div key={fw.workflow_id}>
                    <strong>{fw.workflow_name}</strong> ({fw.workflow_id}): {fw.reason}
                  </div>
                ))}
              </div>
            )}

            <div style={{ fontSize: "11.5px", color: "var(--muted)" }}>
              <strong>Formula:</strong> <code>{dsTrustDetail.trust_assessment.formula}</code>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

