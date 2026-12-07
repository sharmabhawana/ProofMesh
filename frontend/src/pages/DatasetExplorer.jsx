import { useState, useEffect } from "react";
import {
  Table2,
  ShieldAlert,
  ShieldCheck,
  RefreshCw,
  Network,
  Play,
  FileText,
  Bot,
  Trash2,
} from "lucide-react";
import dashboardService from "../services/dashboardService";

export default function DatasetExplorer({ onNavigate, onImpactWithDataset, onRunWorkflowWithDataset }) {
  const [datasets, setDatasets] = useState([]);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadDetail = async (datasetId) => {
    setDetailLoading(true);
    try {
      const detail = await dashboardService.getAnalyzedDatasetDetail(datasetId);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load dataset detail.");
    } finally {
      setDetailLoading(false);
    }
  };

  const refreshAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await dashboardService.getAnalyzedDatasets();
      setDatasets(list);
      if (list.length > 0) {
        await loadDetail(list[0].dataset_id);
      } else {
        setSelectedDetail(null);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load datasets.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    dashboardService
      .getAnalyzedDatasets()
      .then((list) => {
        if (!active) return;
        setDatasets(list);
        if (list.length > 0) {
          return dashboardService.getAnalyzedDatasetDetail(list[0].dataset_id).then((detail) => {
            if (active) setSelectedDetail(detail);
          });
        }
        return null;
      })
      .catch((err) => {
        if (active) setError(err?.response?.data?.detail || "Failed to load datasets.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleToggleIntegrity = async (compromised) => {
    if (!selectedDetail) return;
    setError(null);
    try {
      await dashboardService.flagDatasetIntegrity(
        selectedDetail.dataset_id,
        compromised,
        compromised
          ? "Controlled Experiment: Dataset marked HASH_MISMATCH to demonstrate dependent workflow review."
          : "Controlled Experiment: Dataset verification restored to HASH_MATCH."
      );
      await refreshAll();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to update dataset integrity status.");
    }
  };

  const handleDeleteDataset = async (datasetId) => {
    setError(null);
    try {
      await dashboardService.deleteAnalyzedDataset(datasetId);
      setSelectedDetail(null);
      await refreshAll();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to delete dataset record.");
    }
  };

  return (
    <div className="page" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div className="page-header">
        <div>
          <span className="badge">Dataset Provenance Registry</span>
          <h2>Dataset Explorer</h2>
          <p>
            Inspect ingested datasets, extracted column schemas, source attribution, verification event logs, evidence-based trust factors, and dependent AI workflows.
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <button type="button" className="button button-secondary" onClick={() => onNavigate && onNavigate("agent-explorer")}>
            <Bot size={15} />
            <span>Open Agent Log Explorer</span>
          </button>
          <button type="button" className="button button-secondary" onClick={refreshAll} disabled={loading}>
            <RefreshCw size={15} className={loading ? "spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="responsive-split-2">
        {/* Left List */}
        <div className="panel" style={{ padding: "16px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
            <Table2 size={16} style={{ color: "var(--accent)" }} />
            <h3 style={{ margin: 0, fontSize: "14px" }}>Registered Datasets ({datasets.length})</h3>
          </div>
          {loading ? (
            <p style={{ fontSize: "12.5px", color: "var(--muted)" }}>Loading datasets...</p>
          ) : datasets.length === 0 ? (
            <div>
              <p style={{ fontSize: "12.5px", color: "var(--muted)" }}>No datasets ingested yet.</p>
              <button type="button" className="button button-primary" onClick={() => onNavigate && onNavigate("analyzer")}>
                Open Provenance Analyzer
              </button>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              {datasets.map((ds) => {
                const isSelected = selectedDetail?.dataset_id === ds.dataset_id;
                return (
                  <button
                    key={ds.dataset_id}
                    type="button"
                    onClick={() => loadDetail(ds.dataset_id)}
                    style={{
                      textAlign: "left",
                      padding: "10px 12px",
                      borderRadius: "8px",
                      border: isSelected ? "1px solid var(--accent)" : "1px solid var(--border)",
                      background: isSelected ? "var(--accent-soft)" : "var(--panel-soft)",
                      cursor: "pointer",
                      color: "var(--text)",
                    }}
                  >
                    <div style={{ fontWeight: 650, fontSize: "12.5px" }}>{ds.dataset_name}</div>
                    <div style={{ fontSize: "11px", color: "var(--muted)", marginTop: "2px", fontFamily: "monospace" }}>
                      {ds.filename} · {ds.verification_status}
                      {ds.file_available === false ? " · Missing File" : ""}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Detail */}
        <div className="panel" style={{ padding: "20px" }}>
          {detailLoading ? (
            <p style={{ color: "var(--muted)", fontSize: "13px" }}>Loading dataset details...</p>
          ) : !selectedDetail ? (
            <p style={{ color: "var(--muted)", fontSize: "13px" }}>Select a dataset to view its provenance record.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "10px" }}>
                <div>
                  <h3 style={{ margin: "0 0 4px" }}>{selectedDetail.dataset_name}</h3>
                  <div style={{ fontSize: "12px", color: "var(--muted)", fontFamily: "monospace" }}>
                    {selectedDetail.dataset_id} · SHA-256: {selectedDetail.sha256_hash}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                  {!selectedDetail.is_integrity_compromised ? (
                    <button
                      type="button"
                      className="button button-secondary"
                      style={{ fontSize: "11.5px", color: "#ef4444", borderColor: "rgba(239, 68, 68, 0.35)" }}
                      onClick={() => handleToggleIntegrity(true)}
                    >
                      <ShieldAlert size={14} />
                      <span>Simulate Integrity Failure</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="button button-secondary"
                      style={{ fontSize: "11.5px", color: "#10b981", borderColor: "rgba(16, 185, 129, 0.35)" }}
                      onClick={() => handleToggleIntegrity(false)}
                    >
                      <ShieldCheck size={14} />
                      <span>Restore HASH_MATCH</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="button button-secondary"
                    style={{ fontSize: "11.5px", color: "#ef4444" }}
                    onClick={() => handleDeleteDataset(selectedDetail.dataset_id)}
                  >
                    <Trash2 size={14} />
                    <span>Delete</span>
                  </button>
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "10px", fontSize: "12px" }}>
                <div style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "11px" }}>Verification Status</div>
                  <strong style={{ color: selectedDetail.is_integrity_compromised ? "#ef4444" : "#10b981" }}>
                    {selectedDetail.verification_status}
                  </strong>
                </div>
                <div style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "11px" }}>Dimensions</div>
                  <strong>
                    {selectedDetail.row_count ?? "?"} rows × {selectedDetail.column_count ?? "?"} cols
                  </strong>
                </div>
                <div style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "11px" }}>Trust Index</div>
                  <strong>
                    {selectedDetail.trust_assessment?.confidence_index ?? "N/A"}/100 ({selectedDetail.trust_assessment?.trust_category})
                  </strong>
                </div>
              </div>

              {/* Dependent Workflows */}
              <div>
                <h4 style={{ margin: "0 0 8px", fontSize: "13px" }}>
                  Dependent AI Workflows ({selectedDetail.dependent_workflows?.length || 0})
                </h4>
                {selectedDetail.dependent_workflows?.length ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                    {selectedDetail.dependent_workflows.map((wf) => (
                      <div key={wf.workflow_id} style={{ padding: "10px", border: "1px solid var(--border)", borderRadius: "8px", fontSize: "12px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 650 }}>
                          <span>{wf.workflow_name}</span>
                          <span style={{ fontFamily: "monospace", color: "var(--muted)" }}>{wf.workflow_id}</span>
                        </div>
                        {selectedDetail.is_integrity_compromised && (
                          <div style={{ marginTop: "4px", color: "#ef4444", fontSize: "11.5px" }}>
                            Review Required: Supporting dataset failed integrity verification.
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p style={{ fontSize: "12px", color: "var(--muted)", margin: 0 }}>
                    No AI workflows linked yet. Click &quot;Query with AI Agent&quot; to analyze this dataset.
                  </p>
                )}
              </div>

              {/* Verification History */}
              <div>
                <h4 style={{ margin: "0 0 8px", fontSize: "13px" }}>
                  Verification Events ({selectedDetail.verification_events?.length || 0})
                </h4>
                <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                  {(selectedDetail.verification_events || []).map((ev) => (
                    <div key={ev.event_id} style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", fontSize: "11.5px" }}>
                      <strong>{ev.event_type}</strong> · <span>{ev.status}</span>
                      <div style={{ color: "var(--muted)", marginTop: "2px" }}>{ev.explanation}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="button button-primary"
                  onClick={() => {
                    if (onRunWorkflowWithDataset) onRunWorkflowWithDataset(selectedDetail.dataset_id);
                    else if (onNavigate) onNavigate("create-workflow");
                  }}
                >
                  <Play size={14} />
                  <span>Query with AI Agent</span>
                </button>
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => {
                    if (onImpactWithDataset) onImpactWithDataset({ node_type: "Dataset", node_id: selectedDetail.dataset_id });
                    else if (onNavigate) onNavigate("impact");
                  }}
                >
                  <Network size={14} />
                  <span>Trace Impact</span>
                </button>
                <button type="button" className="button button-secondary" onClick={() => onNavigate && onNavigate("reports")}>
                  <FileText size={14} />
                  <span>Download Manifests</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
