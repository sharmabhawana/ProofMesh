import { useState, useEffect } from "react";
import {
  FileSearch,
  UploadCloud,
  Globe,
  GitCompare,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Play,
  Network,
  FileText,
  RefreshCw,
  Info,
  Trash2,
} from "lucide-react";
import dashboardService from "../services/dashboardService";

const STATUS_STYLE = {
  HASH_MATCH: { bg: "rgba(16, 185, 129, 0.14)", color: "#10b981", border: "rgba(16, 185, 129, 0.3)" },
  HASH_MISMATCH: { bg: "rgba(239, 68, 68, 0.14)", color: "#ef4444", border: "rgba(239, 68, 68, 0.3)" },
  SOURCE_UNAVAILABLE: { bg: "rgba(245, 158, 11, 0.14)", color: "#f59e0b", border: "rgba(245, 158, 11, 0.3)" },
  SOURCE_NOT_PROVIDED: { bg: "rgba(148, 163, 184, 0.14)", color: "#94a3b8", border: "rgba(148, 163, 184, 0.3)" },
  SOURCE_UNVERIFIED: { bg: "rgba(245, 158, 11, 0.14)", color: "#f59e0b", border: "rgba(245, 158, 11, 0.3)" },
  ANALYSIS_FAILED: { bg: "rgba(239, 68, 68, 0.14)", color: "#ef4444", border: "rgba(239, 68, 68, 0.3)" },
};

export default function ProvenanceAnalyzer({ onNavigate, onImpactWithDataset, onRunWorkflowWithDataset }) {
  const [datasets, setDatasets] = useState([]);
  const [resultsByMode, setResultsByMode] = useState({
    upload: null,
    url: null,
    compare_url: null,
  });
  const [inputTab, setInputTab] = useState("upload"); // "upload" | "url" | "compare_url"
  const activeResult = resultsByMode[inputTab];
  const setActiveResult = (valOrUpdater) => {
    setResultsByMode((prev) => ({
      ...prev,
      [inputTab]: typeof valOrUpdater === "function" ? valOrUpdater(prev[inputTab]) : valOrUpdater,
    }));
  };

  // Independent form state per mode ("upload" | "url" | "compare_url")
  const EMPTY_MODE_FORM = {
    file: null,
    sourceUrl: "",
    datasetName: "",
    declaredOrigin: "",
    publisher: "",
    licenseStr: "",
    versionStr: "",
    targetFile: "",
  };
  const [forms, setForms] = useState({
    upload: { ...EMPTY_MODE_FORM },
    url: { ...EMPTY_MODE_FORM },
    compare_url: { ...EMPTY_MODE_FORM },
  });
  const activeForm = forms[inputTab];
  const { file, sourceUrl, datasetName, declaredOrigin, publisher, licenseStr, versionStr, targetFile } = activeForm;
  const updateActiveForm = (field, value) => {
    setForms((prev) => ({
      ...prev,
      [inputTab]: { ...prev[inputTab], [field]: value },
    }));
  };
  const resetModeForm = (mode) => {
    setForms((prev) => ({
      ...prev,
      [mode]: { ...EMPTY_MODE_FORM },
    }));
  };

  // Compare two stored datasets
  const [cmpA, setCmpA] = useState("");
  const [cmpB, setCmpB] = useState("");
  const [cmpResult, setCmpResult] = useState(null);

  const [busyAction, setBusyAction] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const refreshDatasets = async () => {
    try {
      const list = await dashboardService.getAnalyzedDatasets();
      setDatasets(list);
      if (list.length >= 2) {
        setCmpA((prev) => prev || list[0].dataset_id);
        setCmpB((prev) => prev || list[1].dataset_id);
      }
    } catch (err) {
      console.error("Failed to fetch analyzed datasets:", err);
    }
  };

  useEffect(() => {
    let active = true;
    dashboardService
      .getAnalyzedDatasets()
      .then((list) => {
        if (!active) return;
        const rows = list || [];
        setDatasets(rows);
        if (rows.length > 0) setResultsByMode((prev) => ({ ...prev, upload: rows[0] }));
        if (rows.length >= 2) {
          setCmpA(rows[0].dataset_id);
          setCmpB(rows[1].dataset_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const handleSubmitAnalysis = async (e) => {
    e.preventDefault();
    setError(null);
    setNotice(null);

    if (inputTab === "upload" && !file) {
      setError("Select a CSV, JSON, JSONL, TXT, or ZIP dataset file (max 25 MB).");
      return;
    }
    if (inputTab === "url" && !sourceUrl.trim()) {
      setError("Enter a public HTTP/HTTPS dataset URL.");
      return;
    }
    if (inputTab === "compare_url" && (!file || !sourceUrl.trim())) {
      setError("Select a local dataset file AND enter its original source URL for SHA-256 comparison.");
      return;
    }

    setBusyAction("analyze");
    try {
      let res;
      if (inputTab === "upload") {
        res = await dashboardService.analyzerUploadFile(file, {
          dataset_name: datasetName,
          declared_origin: declaredOrigin,
          publisher,
          license: licenseStr,
          version: versionStr,
          target_file: targetFile,
        });
      } else if (inputTab === "url") {
        res = await dashboardService.analyzerFetchUrl({
          source_url: sourceUrl.trim(),
          dataset_name: datasetName || undefined,
          declared_origin: declaredOrigin || undefined,
          publisher: publisher || undefined,
          license: licenseStr || undefined,
          version: versionStr || undefined,
          target_file: targetFile || undefined,
        });
      } else {
        res = await dashboardService.analyzerVerifyFileWithUrl(file, {
          source_url: sourceUrl.trim(),
          dataset_name: datasetName,
          declared_origin: declaredOrigin,
          publisher,
          license: licenseStr,
          version: versionStr,
          target_file: targetFile,
        });
      }
      setActiveResult(res);
      setNotice(`Analysis complete: ${res.verification_status} (${res.filename})`);
      resetModeForm(inputTab);
      await refreshDatasets();
    } catch (err) {
      setError(err?.response?.data?.detail || "Dataset analysis failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleTamperDemo = async () => {
    setBusyAction("tamper");
    setError(null);
    setNotice(null);
    try {
      const targetId = activeResult && !activeResult.is_integrity_compromised ? activeResult.dataset_id : undefined;
      const res = await dashboardService.runTamperExperiment({ dataset_id: targetId, row_index: 0, delta: 500 });
      setActiveResult(res);
      setNotice(
        `Tamper demo executed: ${res.verification_status}. ${res.change_description || "Modified copy hash differs from trusted original."}`
      );
      await refreshDatasets();
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to run tampering demonstration. Upload a dataset first.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleReuploadMissing = async (datasetId, selectedFile) => {
    if (!selectedFile) return;
    setBusyAction(`reupload_${datasetId}`);
    setError(null);
    setNotice(null);
    try {
      const updated = await dashboardService.reuploadDatasetFile(datasetId, selectedFile);
      setActiveResult(updated);
      setNotice(updated.explanation || "Dataset file restored successfully.");
      await refreshDatasets();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to restore missing dataset file.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteDataset = async (datasetId) => {
    setBusyAction(`delete_${datasetId}`);
    setError(null);
    setNotice(null);
    try {
      await dashboardService.deleteAnalyzedDataset(datasetId);
      setNotice(`Dataset record '${datasetId}' removed.`);
      const updated = datasets.filter((d) => d.dataset_id !== datasetId);
      setDatasets(updated);
      if (activeResult?.dataset_id === datasetId) {
        setActiveResult(updated[0] || null);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to delete dataset record.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleCompareDatasets = async () => {
    if (!cmpA || !cmpB) return;
    setBusyAction("compare");
    setError(null);
    try {
      const res = await dashboardService.compareAnalyzedDatasets(cmpA, cmpB);
      setCmpResult(res);
    } catch (err) {
      setError(err?.response?.data?.detail || "Comparison failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleGenerateManifest = async (datasetId) => {
    setBusyAction("manifest");
    setError(null);
    try {
      const res = await dashboardService.generateProvenanceManifest({ dataset_id: datasetId, format: "both" });
      const count = res?.generated_reports?.length || 0;
      setNotice(`Generated ${count} Provenance Manifest reports (PDF & JSON). Open the Reports tab to download.`);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to generate Provenance Manifest.");
    } finally {
      setBusyAction(null);
    }
  };

  const statusMeta = STATUS_STYLE[activeResult?.verification_status] || STATUS_STYLE.SOURCE_UNVERIFIED;

  return (
    <div className="page" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div className="page-header">
        <div>
          <span className="badge">Universal Data Provenance Analyzer</span>
          <h2>Dataset Ingestion, Traceability &amp; SHA-256 Verification</h2>
          <p>
            Analyze your own datasets via local file upload, SSRF-protected online URL, or cryptographic file-vs-source comparison. Strictly separates user-declared metadata from independently observed cryptographic evidence.
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
          <button
            type="button"
            className="button button-secondary"
            disabled={busyAction !== null || datasets.length === 0}
            onClick={handleTamperDemo}
            style={{ height: "38px", borderColor: "rgba(239, 68, 68, 0.35)", color: "#ef4444" }}
          >
            <AlertTriangle size={15} />
            <span>{busyAction === "tamper" ? "Simulating..." : "Run Tampering Demo"}</span>
          </button>
          <button
            type="button"
            className="button button-secondary"
            onClick={refreshDatasets}
            style={{ height: "38px" }}
          >
            <RefreshCw size={15} />
            <span>Refresh Registry</span>
          </button>
        </div>
      </div>

      {error && (
        <div
          style={{
            padding: "12px 16px",
            borderRadius: "10px",
            background: "rgba(239, 68, 68, 0.1)",
            border: "1px solid rgba(239, 68, 68, 0.3)",
            color: "#ef4444",
            fontSize: "13px",
          }}
        >
          {error}
        </div>
      )}

      {notice && (
        <div
          style={{
            padding: "12px 16px",
            borderRadius: "10px",
            background: "rgba(16, 185, 129, 0.1)",
            border: "1px solid rgba(16, 185, 129, 0.3)",
            color: "#10b981",
            fontSize: "13px",
          }}
        >
          {notice}
        </div>
      )}

      <div className="responsive-split-2">
        {/* Left: Three Ingestion Methods */}
        <div className="panel" style={{ padding: "20px" }}>
          <div style={{ display: "flex", gap: "8px", marginBottom: "12px", flexWrap: "wrap" }}>
            {[
              {
                id: "upload",
                label: "Upload Dataset",
                hint: "Upload a CSV, JSON, JSONL, TXT, or ZIP dataset from your computer to compute its SHA-256 fingerprint and create a verifiable provenance record.",
                icon: UploadCloud,
              },
              {
                id: "url",
                label: "Analyze Online Source",
                hint: "Provide an HTTPS dataset URL to fetch it via SSRF-protected inspection, hash its bytes, and record observed origin metadata.",
                icon: Globe,
              },
              {
                id: "compare_url",
                label: "Compare with Source",
                hint: "Compare a local dataset file byte-for-byte against an authoritative online reference URL to verify authenticity and detect tampering.",
                icon: GitCompare,
              },
            ].map(({ id, label, hint, icon: Icon }) => (
              <button
                key={id}
                type="button"
                title={hint}
                onClick={() => {
                  setInputTab(id);
                  setError(null);
                }}
                className={inputTab === id ? "button button-primary" : "button button-secondary"}
                style={{ fontSize: "12.5px", padding: "8px 13px" }}
              >
                <Icon size={14} />
                <span>{label}</span>
              </button>
            ))}
          </div>

          <div
            style={{
              padding: "10px 12px",
              borderRadius: "8px",
              background: "var(--panel-soft)",
              border: "1px solid var(--border)",
              fontSize: "12px",
              color: "var(--muted)",
              lineHeight: 1.5,
              marginBottom: "14px",
            }}
          >
            {inputTab === "upload" &&
              "Upload a local dataset file to compute its SHA-256 fingerprint, extract schema statistics, and register an isolated provenance chain in your workspace."}
            {inputTab === "url" &&
              "Fetch an online dataset directly through ProofMesh's SSRF-protected verifier to record its resolved URL, retrieval timestamp, and SHA-256 fingerprint."}
            {inputTab === "compare_url" &&
              "Provide both a local file and an online source URL to test whether your file matches the online reference byte-for-byte (HASH_MATCH vs HASH_MISMATCH)."}
          </div>

          <form onSubmit={handleSubmitAnalysis} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
            {(inputTab === "upload" || inputTab === "compare_url") && (
              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px" }}>
                  Local Dataset File (CSV, JSON, JSONL, TXT, ZIP · Max 25 MB) *
                </label>
                <input
                  key={inputTab}
                  type="file"
                  accept=".csv,.json,.jsonl,.txt,.zip"
                  onChange={(e) => updateActiveForm("file", e.target.files?.[0] || null)}
                  style={{ width: "100%", fontSize: "12px" }}
                />
              </div>
            )}

            {(inputTab === "url" || inputTab === "compare_url") && (
              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px" }}>
                  Authoritative Dataset URL (HTTP/HTTPS) *
                </label>
                <input
                  type="url"
                  placeholder="https://example.org/datasets/sample.csv"
                  value={sourceUrl}
                  onChange={(e) => updateActiveForm("sourceUrl", e.target.value)}
                  style={{ width: "100%", padding: "9px 12px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12.5px" }}
                />
              </div>
            )}

            <div style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.04em", color: "var(--muted)", textTransform: "uppercase", marginTop: "4px" }}>
              Optional Provenance Metadata
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Dataset Name (Declared)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Sales Metrics Q4"
                  value={datasetName}
                  onChange={(e) => updateActiveForm("datasetName", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Target File (for ZIP)
                </label>
                <input
                  type="text"
                  placeholder="Optional inner filename"
                  value={targetFile}
                  onChange={(e) => updateActiveForm("targetFile", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Declared Origin / Publisher
                </label>
                <input
                  type="text"
                  placeholder="Optional publisher or source"
                  value={publisher}
                  onChange={(e) => updateActiveForm("publisher", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Declared License / Version
                </label>
                <input
                  type="text"
                  placeholder="CC BY 4.0"
                  value={licenseStr}
                  onChange={(e) => updateActiveForm("licenseStr", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Declared Reference URL
                </label>
                <input
                  type="text"
                  placeholder="Optional reference note"
                  value={declaredOrigin}
                  onChange={(e) => updateActiveForm("declaredOrigin", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11.5px", color: "var(--muted)", marginBottom: "4px" }}>
                  Version Tag
                </label>
                <input
                  type="text"
                  placeholder="v1.0"
                  value={versionStr}
                  onChange={(e) => updateActiveForm("versionStr", e.target.value)}
                  style={{ width: "100%", padding: "8px 10px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)", fontSize: "12px" }}
                />
              </div>
            </div>

            <button type="submit" className="button button-primary" disabled={busyAction !== null} style={{ marginTop: "4px" }}>
              <FileSearch size={15} />
              <span>{busyAction === "analyze" ? "Analyzing & Hashing..." : "Analyze Dataset & Record Provenance"}</span>
            </button>
          </form>

          {/* Cryptographic Meaning Note */}
          <div
            style={{
              marginTop: "16px",
              padding: "12px",
              borderRadius: "8px",
              background: "rgba(59, 130, 246, 0.08)",
              border: "1px solid rgba(59, 130, 246, 0.25)",
              fontSize: "12px",
              color: "var(--muted)",
              display: "flex",
              gap: "8px",
            }}
          >
            <Info size={16} style={{ color: "#3b82f6", flexShrink: 0, marginTop: "2px" }} />
            <span>
              <strong>Cryptographic Scope:</strong> Computing or matching a SHA-256 hash establishes byte-for-byte equality against the compared reference snapshot, not independent cryptographic publisher identity.
            </span>
          </div>
        </div>

        {/* Right: Active Analysis Inspector */}
        <div className="panel" style={{ padding: "20px" }}>
          <h3 style={{ margin: "0 0 12px" }}>Provenance &amp; Evidence Inspector</h3>
          {!activeResult ? (
            <div
              style={{
                padding: "28px 18px",
                borderRadius: "10px",
                border: "1px dashed var(--border)",
                background: "var(--panel-soft)",
                textAlign: "center",
              }}
            >
              <FileSearch size={28} style={{ color: "var(--muted)", marginBottom: "8px" }} />
              <div style={{ fontSize: "14px", fontWeight: 700, color: "var(--text)", marginBottom: "6px" }}>
                Ready for Dataset Inspection
              </div>
              <p style={{ color: "var(--muted)", fontSize: "12.5px", margin: 0, lineHeight: 1.55 }}>
                Select one of the three methods on the left — upload a local dataset, analyze an online source URL, or compare both — to generate your SHA-256 fingerprint and provenance report.
              </p>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: "8px",
                  background: statusMeta.bg,
                  border: `1px solid ${statusMeta.border}`,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "10px",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  {activeResult.verification_status === "HASH_MATCH" ? (
                    <CheckCircle2 size={18} style={{ color: statusMeta.color }} />
                  ) : (
                    <AlertTriangle size={18} style={{ color: statusMeta.color }} />
                  )}
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "13px", color: statusMeta.color }}>
                      {activeResult.verification_status}
                    </div>
                    <div style={{ fontSize: "11.5px", color: "var(--text)" }}>{activeResult.dataset_name}</div>
                  </div>
                </div>
                <span style={{ fontSize: "11px", fontFamily: "monospace", color: "var(--muted)" }}>
                  {activeResult.dataset_id}
                </span>
              </div>

              <div className="responsive-equal-2" style={{ fontSize: "12px" }}>
                <div style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "11px" }}>Filename &amp; Dimensions</div>
                  <div style={{ fontWeight: 650, marginTop: "2px" }}>
                    {activeResult.filename} ({activeResult.file_type?.toUpperCase()})
                  </div>
                  <div style={{ color: "var(--muted)", marginTop: "2px" }}>
                    {activeResult.row_count ?? "?"} rows × {activeResult.column_count ?? "?"} cols · {(activeResult.file_size || 0).toLocaleString()} B
                  </div>
                </div>
                <div style={{ padding: "10px", background: "var(--panel-soft)", borderRadius: "8px" }}>
                  <div style={{ color: "var(--muted)", fontSize: "11px" }}>SHA-256 Fingerprint</div>
                  <div style={{ fontFamily: "monospace", fontSize: "11px", wordBreak: "break-all", marginTop: "2px" }}>
                    {activeResult.sha256_hash}
                  </div>
                  {activeResult.reference_sha256 && (
                    <div style={{ fontFamily: "monospace", fontSize: "10.5px", color: "var(--muted)", marginTop: "3px" }}>
                      Ref: {activeResult.reference_sha256.slice(0, 24)}...
                    </div>
                  )}
                </div>
              </div>

              {/* Declared vs Observed Separation */}
              <div className="responsive-equal-2" style={{ fontSize: "12px" }}>
                <div style={{ padding: "10px", border: "1px solid var(--border)", borderRadius: "8px" }}>
                  <div style={{ fontWeight: 700, fontSize: "11.5px", marginBottom: "6px", color: "var(--muted)" }}>
                    DECLARED METADATA
                  </div>
                  <div>Publisher: {activeResult.publisher || "Not Specified"}</div>
                  <div>License: {activeResult.license || "Not Specified"}</div>
                  <div>DOI: {activeResult.doi || "None"}</div>
                  <div>Version: {activeResult.version || "v1.0"}</div>
                </div>
                <div style={{ padding: "10px", border: "1px solid var(--border)", borderRadius: "8px" }}>
                  <div style={{ fontWeight: 700, fontSize: "11.5px", marginBottom: "6px", color: "#3b82f6" }}>
                    INDEPENDENTLY OBSERVED EVIDENCE
                  </div>
                  <div>Retrieved: {activeResult.retrieval_timestamp || "Local Upload"}</div>
                  <div>Byte Comparison: {activeResult.observed_evidence?.byte_comparison_performed ? "Performed" : "Not Performed"}</div>
                  <div>
                    Graph Storage:{" "}
                    <strong>
                      {activeResult.neo4j_registered
                        ? "Live Neo4j Synced"
                        : "Local DB Only (Neo4j Unavailable)"}
                    </strong>
                  </div>
                  <div style={{ wordBreak: "break-all" }}>URL: {activeResult.observed_evidence?.resolved_final_url || activeResult.source_url || "None"}</div>
                </div>
              </div>

              {activeResult.columns?.length > 0 && (
                <div style={{ fontSize: "11.5px", color: "var(--muted)" }}>
                  <strong>Columns ({activeResult.columns.length}):</strong>{" "}
                  <code>{activeResult.columns.join(", ")}</code>
                </div>
              )}

              {/* Missing Storage File Recovery Notice */}
              {activeResult.file_available === false && (
                <div
                  style={{
                    padding: "12px 14px",
                    borderRadius: "8px",
                    background: "rgba(245, 158, 11, 0.12)",
                    border: "1px solid rgba(245, 158, 11, 0.35)",
                    color: "#f59e0b",
                    fontSize: "12px",
                    display: "flex",
                    flexDirection: "column",
                    gap: "8px",
                  }}
                >
                  <div>
                    <strong>Server File Unavailable:</strong> The underlying file is missing on server storage (for example after a container restart). Re-upload the matching file to restore Pandas analysis &amp; ML eligibility without silent fallback.
                  </div>
                  <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
                    <label className="button button-secondary" style={{ fontSize: "11.5px", cursor: "pointer" }}>
                      <UploadCloud size={14} />
                      <span>
                        {busyAction === `reupload_${activeResult.dataset_id}` ? "Restoring..." : "Re-upload Matching File"}
                      </span>
                      <input
                        type="file"
                        accept=".csv,.json,.jsonl,.txt"
                        style={{ display: "none" }}
                        onChange={(e) => {
                          const picked = e.target.files?.[0];
                          if (picked) handleReuploadMissing(activeResult.dataset_id, picked);
                          e.target.value = "";
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      className="button button-secondary"
                      style={{ fontSize: "11.5px", color: "#ef4444", borderColor: "rgba(239,68,68,0.35)" }}
                      onClick={() => handleDeleteDataset(activeResult.dataset_id)}
                    >
                      <Trash2 size={14} />
                      <span>Delete Stale Record</span>
                    </button>
                  </div>
                </div>
              )}

              {/* Quick Cross-Module Actions */}
              <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", paddingTop: "6px" }}>
                <button
                  type="button"
                  className="button button-primary"
                  style={{ fontSize: "12px" }}
                  onClick={() => {
                    if (onRunWorkflowWithDataset) onRunWorkflowWithDataset(activeResult.dataset_id);
                    else if (onNavigate) onNavigate("create-workflow");
                  }}
                >
                  <Play size={14} />
                  <span>Query with AI Agent</span>
                </button>
                <button
                  type="button"
                  className="button button-secondary"
                  style={{ fontSize: "12px" }}
                  onClick={() => {
                    if (onImpactWithDataset) onImpactWithDataset({ node_type: "Dataset", node_id: activeResult.dataset_id });
                    else if (onNavigate) onNavigate("impact");
                  }}
                >
                  <Network size={14} />
                  <span>Impact Analysis</span>
                </button>
                <button
                  type="button"
                  className="button button-secondary"
                  style={{ fontSize: "12px" }}
                  onClick={() => onNavigate && onNavigate("workflow")}
                >
                  <ShieldCheck size={14} />
                  <span>Inspect Neo4j Graph</span>
                </button>
                <button
                  type="button"
                  className="button button-secondary"
                  style={{ fontSize: "12px" }}
                  disabled={busyAction !== null}
                  onClick={() => handleGenerateManifest(activeResult.dataset_id)}
                >
                  <FileText size={14} />
                  <span>{busyAction === "manifest" ? "Generating..." : "Export PDF & JSON Manifest"}</span>
                </button>
                <button
                  type="button"
                  className="button button-secondary"
                  style={{ fontSize: "12px", color: "#ef4444" }}
                  disabled={busyAction !== null}
                  onClick={() => handleDeleteDataset(activeResult.dataset_id)}
                >
                  <Trash2 size={14} />
                  <span>Delete</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Dataset Comparison & Registry */}
      <div className="panel" style={{ padding: "20px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px", marginBottom: "14px" }}>
          <h3 style={{ margin: 0 }}>Ingested Datasets &amp; Hash Comparison ({datasets.length})</h3>
          {datasets.length >= 2 && (
            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
              <select value={cmpA} onChange={(e) => setCmpA(e.target.value)} style={{ fontSize: "12px", padding: "6px 10px" }}>
                {datasets.map((d) => (
                  <option key={d.dataset_id} value={d.dataset_id}>
                    {d.filename} ({d.sha256_hash.slice(0, 8)})
                  </option>
                ))}
              </select>
              <span style={{ fontSize: "12px", color: "var(--muted)" }}>vs</span>
              <select value={cmpB} onChange={(e) => setCmpB(e.target.value)} style={{ fontSize: "12px", padding: "6px 10px" }}>
                {datasets.map((d) => (
                  <option key={d.dataset_id} value={d.dataset_id}>
                    {d.filename} ({d.sha256_hash.slice(0, 8)})
                  </option>
                ))}
              </select>
              <button type="button" className="button button-secondary" style={{ fontSize: "12px" }} onClick={handleCompareDatasets}>
                Compare SHA-256
              </button>
            </div>
          )}
        </div>

        {cmpResult && (
          <div
            style={{
              marginBottom: "14px",
              padding: "10px 14px",
              borderRadius: "8px",
              background: cmpResult.match ? "rgba(16, 185, 129, 0.1)" : "rgba(239, 68, 68, 0.1)",
              border: `1px solid ${cmpResult.match ? "rgba(16, 185, 129, 0.3)" : "rgba(239, 68, 68, 0.3)"}`,
              fontSize: "12.5px",
            }}
          >
            <strong>{cmpResult.status}:</strong> {cmpResult.explanation}
          </div>
        )}

        {datasets.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: "13px", margin: 0 }}>
            No datasets analyzed yet. Upload a CSV, JSON, JSONL, TXT, or ZIP file above to begin.
          </p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "12.5px" }}>
              <thead>
                <tr style={{ background: "var(--panel-soft)", borderBottom: "1px solid var(--border)", textAlign: "left" }}>
                  <th style={{ padding: "10px 12px" }}>Dataset Name</th>
                  <th style={{ padding: "10px 12px" }}>File &amp; Shape</th>
                  <th style={{ padding: "10px 12px" }}>SHA-256</th>
                  <th style={{ padding: "10px 12px" }}>Status</th>
                  <th style={{ padding: "10px 12px" }}>Storage</th>
                </tr>
              </thead>
              <tbody>
                {datasets.map((ds) => {
                  const st = STATUS_STYLE[ds.verification_status] || STATUS_STYLE.SOURCE_UNVERIFIED;
                  return (
                    <tr
                      key={ds.dataset_id}
                      onClick={() => setActiveResult(ds)}
                      style={{ borderBottom: "1px solid var(--border)", cursor: "pointer" }}
                    >
                      <td style={{ padding: "10px 12px", fontWeight: 600 }}>{ds.dataset_name}</td>
                      <td style={{ padding: "10px 12px" }}>
                        {ds.filename} ({ds.row_count ?? "?"}×{ds.column_count ?? "?"})
                      </td>
                      <td style={{ padding: "10px 12px", fontFamily: "monospace" }}>{ds.sha256_hash.slice(0, 16)}...</td>
                      <td style={{ padding: "10px 12px" }}>
                        <span className="badge" style={{ background: st.bg, color: st.color, border: "none" }}>
                          {ds.verification_status}
                        </span>
                      </td>
                      <td style={{ padding: "10px 12px", color: ds.file_available === false ? "#f59e0b" : "var(--muted)" }}>
                        {ds.file_available === false ? "Missing (Re-upload)" : ds.source_platform}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
