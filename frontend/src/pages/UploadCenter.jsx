import { useState, useEffect } from "react";
import {
  UploadCloud,
  FileCheck,
  FileText,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Eye,
  Lock,
  Layers,
  X,
  Database,
  Sparkles,
  GitBranch,
  ExternalLink,
  GitCompare,
  Trash2,
} from "lucide-react";
import dashboardService from "../services/dashboardService";

export default function UploadCenter({ onNavigate, onSelectUploadForGraph }) {
  const [uploads, setUploads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("upload"); // "upload" | "generate" | "compare"

  // Upload state
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [datasetType, setDatasetType] = useState("dataset"); // "dataset" | "provenance_log"
  const [sourcePlatform, setSourcePlatform] = useState("GITHUB");
  const [sourceUrl, setSourceUrl] = useState("");
  const [datasetName, setDatasetName] = useState("");
  const [declaredOrigin, setDeclaredOrigin] = useState("");
  const [branchOrCommit, setBranchOrCommit] = useState("main");
  const [datasetVersion, setDatasetVersion] = useState("v1.0.0");
  const [datasetDescription, setDatasetDescription] = useState("");

  // Synthetic generator state
  const [genProfile, setGenProfile] = useState("normal_execution");
  const [genTargetEvents, setGenTargetEvents] = useState(100);
  const [genSeed, setGenSeed] = useState(42);
  const [genLoading, setGenLoading] = useState(false);

  // Fingerprint comparison state
  const [compareIdA, setCompareIdA] = useState("");
  const [compareIdB, setCompareIdB] = useState("");
  const [comparisonResult, setComparisonResult] = useState(null);
  const [comparing, setComparing] = useState(false);

  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  // Inspection modal state
  const [inspectUpload, setInspectUpload] = useState(null);
  const [uploadEvents, setUploadEvents] = useState([]);
  const [integrityResult, setIntegrityResult] = useState(null);
  const [validationResult, setValidationResult] = useState(null);
  const [validating, setValidating] = useState(false);
  const [neo4jActionStatus, setNeo4jActionStatus] = useState(null);

  const fetchUploads = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await dashboardService.getUploads();
      setUploads(data);
      setLastUpdated(new Date());
      if (data.length >= 2 && !compareIdA && !compareIdB) {
        setCompareIdA(data[0].upload_id);
        setCompareIdB(data[1].upload_id);
      }
    } catch (err) {
      console.error("Failed to fetch uploads:", err);
      setError(err?.response?.data?.detail || "Failed to refresh upload history.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    dashboardService
      .getUploads()
      .then((data) => {
        if (!active) return;
        setUploads(data);
        setLastUpdated(new Date());
        setError(null);
        if (data.length >= 2) {
          setCompareIdA((prev) => prev || data[0].upload_id);
          setCompareIdB((prev) => prev || data[1].upload_id);
        }
      })
      .catch((err) => {
        if (!active) return;
        console.error("Failed to fetch uploads:", err);
        setError(err?.response?.data?.detail || "Failed to refresh upload history.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      setError(null);
      setSuccessMsg(null);
    }
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Please select a valid execution log or dataset file (JSON, JSONL, CSV, TXT, or ZIP).");
      return;
    }

    setUploading(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const payloadMeta = {
        dataset_type: datasetType,
        source_type: sourcePlatform,
        source_url: sourceUrl,
        dataset_name: datasetName,
        declared_origin: declaredOrigin,
        branch_or_commit: branchOrCommit,
        dataset_version: datasetVersion,
        dataset_description: datasetDescription,
      };
      if (sourcePlatform === "GITHUB" && sourceUrl) {
        payloadMeta.github_file_url = sourceUrl;
        payloadMeta.github_repo_url = sourceUrl;
      }

      const result = await dashboardService.uploadAgentData(selectedFile, payloadMeta);

      const sourceVer = result.source_traceability || result.github_verification || {};
      const statusBadge = sourceVer.verification_status || "SOURCE UNKNOWN";

      setSuccessMsg(
        `Successfully ingested ${result.filename}! [Platform: ${sourceVer.source_platform || sourcePlatform} | Status: ${statusBadge}] SHA-256: ${result.snapshot_sha256.substring(0, 16)}...`
      );
      setSelectedFile(null);
      fetchUploads();
    } catch (err) {
      setError(
        err?.response?.data?.detail || "Failed to process upload. Please verify the file format."
      );
    } finally {
      setUploading(false);
    }
  };

  const handleGenerateSynthetic = async (e) => {
    e.preventDefault();
    setGenLoading(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const result = await dashboardService.generateDataset({
        profile: genProfile,
        target_events: parseInt(genTargetEvents, 10),
        seed: parseInt(genSeed, 10),
        save_to_upload_center: true,
      });

      setSuccessMsg(
        `Generated synthetic dataset '${result.dataset_name}' (${result.total_events} events)! Automatically ingested as ${result.saved_upload_id}.`
      );
      fetchUploads();
    } catch (err) {
      setError(
        err?.response?.data?.detail || "Failed to generate synthetic dataset."
      );
    } finally {
      setGenLoading(false);
    }
  };

  const handleRunComparison = async (e) => {
    e.preventDefault();
    if (!compareIdA || !compareIdB) {
      setError("Please select two distinct uploads to compare.");
      return;
    }
    setComparing(true);
    setError(null);
    setComparisonResult(null);

    try {
      const res = await dashboardService.compareFingerprints(compareIdA, compareIdB);
      setComparisonResult(res);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to compare dataset fingerprints.");
    } finally {
      setComparing(false);
    }
  };

  const handleRegisterNeo4j = async (uploadId) => {
    setNeo4jActionStatus({ loading: true, message: "Registering to Neo4j..." });
    try {
      const res = await dashboardService.registerUploadToNeo4j(uploadId);
      setNeo4jActionStatus({
        loading: false,
        success: res.registered,
        message: res.message,
      });
      fetchUploads();
    } catch (err) {
      setNeo4jActionStatus({
        loading: false,
        success: false,
        message: err?.response?.data?.detail || "Neo4j registration failed.",
      });
    }
  };

  const handleInspect = async (upload) => {
    setInspectUpload(upload);
    setIntegrityResult(null);
    setValidationResult(null);
    setNeo4jActionStatus(null);
    try {
      const events = await dashboardService.getUploadEvents(upload.upload_id);
      setUploadEvents(events);
    } catch (err) {
      console.error("Failed to load events:", err);
    }
  };

  const handleVerifyIntegrity = async (uploadId) => {
    try {
      const result = await dashboardService.getUploadIntegrity(uploadId);
      setIntegrityResult(result);
    } catch (err) {
      setError(err?.response?.data?.detail || "Integrity verification failed.");
    }
  };

  const handleAuditDataset = async (uploadId) => {
    setValidating(true);
    try {
      const result = await dashboardService.validateDataset({ upload_id: uploadId });
      setValidationResult(result);
    } catch (err) {
      setError(err?.response?.data?.detail || "Dataset audit failed.");
    } finally {
      setValidating(false);
    }
  };

  const handleDeleteUpload = async (uploadId) => {
    try {
      await dashboardService.deleteUpload(uploadId);
      setUploads((prev) => prev.filter((item) => item.upload_id !== uploadId));
      if (inspectUpload?.upload_id === uploadId) setInspectUpload(null);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to delete upload record.");
    }
  };

  const getStatusStyle = (status) => {
    switch (status) {
      case "CONTENT MATCHED":
      case "SOURCE MATCHED":
        return { bg: "rgba(16, 185, 129, 0.15)", color: "#10b981", border: "1px solid rgba(16, 185, 129, 0.3)" };
      case "CONTENT MISMATCH":
        return { bg: "rgba(239, 68, 68, 0.15)", color: "#ef4444", border: "1px solid rgba(239, 68, 68, 0.3)" };
      case "SOURCE VERIFIED":
        return { bg: "rgba(6, 182, 212, 0.15)", color: "#06b6d4", border: "1px solid rgba(6, 182, 212, 0.3)" };
      case "SOURCE DECLARED":
        return { bg: "rgba(139, 92, 246, 0.15)", color: "#8b5cf6", border: "1px solid rgba(139, 92, 246, 0.3)" };
      case "SOURCE NOT ACCESSIBLE":
      case "SOURCE NOT VERIFIED":
        return { bg: "rgba(245, 158, 11, 0.15)", color: "#f59e0b", border: "1px solid rgba(245, 158, 11, 0.3)" };
      case "SOURCE UNKNOWN":
      case "VERIFICATION NOT SUPPORTED":
      default:
        return { bg: "rgba(148, 163, 184, 0.15)", color: "#94a3b8", border: "1px solid rgba(148, 163, 184, 0.3)" };
    }
  };

  const getSourceUrlPlaceholder = (platform) => {
    switch (platform) {
      case "GITHUB":
        return "https://github.com/sharmabhawana/ProofMesh/blob/main/data/sample.csv";
      case "HUGGINGFACE":
        return "https://huggingface.co/datasets/username/dataset-name/raw/main/data.json";
      case "KAGGLE":
        return "https://www.kaggle.com/datasets/username/dataset-name";
      case "GOOGLE_DRIVE":
        return "https://drive.google.com/file/d/1A2B3C4D5E/view";
      case "DROPBOX":
        return "https://www.dropbox.com/s/example/dataset.csv";
      case "WEBSITE":
        return "https://data.example.org/telemetry.json";
      case "REST_API":
        return "https://api.example.com/v1/metrics";
      case "DATABASE":
        return "postgresql://user:***@localhost:5432/production_db";
      case "LOCAL_UPLOAD":
        return "Local environment / workstation path or benchmark ID";
      default:
        return "Declared source URL, origin identifier, or URI";
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <span className="badge">Universal Dataset Provenance & Cryptographic Traceability</span>
          <h2>Customer Data Upload Center</h2>
          <p>
            Upload external datasets and AI-agent execution logs to perform multi-source origin attribution (GitHub, Hugging Face, Kaggle, Drive, Dropbox, APIs, Local files),
            compute SHA-256 fingerprints, compare version changes, and link into Neo4j graph lineage.
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
          {lastUpdated && (
            <span style={{ fontSize: "11px", color: "var(--muted)" }}>
              Updated {lastUpdated.toLocaleTimeString()}
            </span>
          )}
          <button
            type="button"
            className="button button-secondary"
            onClick={fetchUploads}
            disabled={loading}
            style={{ height: "38px" }}
            title="Reload uploaded datasets and provenance audits"
          >
            <RefreshCw size={16} className={loading ? "spin" : ""} />
            <span>{loading ? "Refreshing..." : "Refresh"}</span>
          </button>
        </div>
      </div>

      {/* Ingestion Mode Tabs */}
      <div style={{ display: "flex", gap: "12px", marginBottom: "20px", flexWrap: "wrap" }}>
        <button
          type="button"
          onClick={() => setActiveTab("upload")}
          style={{
            padding: "10px 18px",
            borderRadius: "8px",
            border: "1px solid var(--border)",
            background: activeTab === "upload" ? "var(--accent)" : "var(--panel)",
            color: activeTab === "upload" ? "#fff" : "var(--text)",
            fontWeight: 650,
            fontSize: "13px",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "8px",
          }}
        >
          <UploadCloud size={16} />
          <span>Upload Dataset / Execution Log</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("compare")}
          style={{
            padding: "10px 18px",
            borderRadius: "8px",
            border: "1px solid var(--border)",
            background: activeTab === "compare" ? "var(--accent)" : "var(--panel)",
            color: activeTab === "compare" ? "#fff" : "var(--text)",
            fontWeight: 650,
            fontSize: "13px",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "8px",
          }}
        >
          <GitCompare size={16} />
          <span>Fingerprint Version Comparison</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("generate")}
          style={{
            padding: "10px 18px",
            borderRadius: "8px",
            border: "1px solid var(--border)",
            background: activeTab === "generate" ? "var(--accent)" : "var(--panel)",
            color: activeTab === "generate" ? "#fff" : "var(--text)",
            fontWeight: 650,
            fontSize: "13px",
            cursor: "pointer",
            display: "flex",
            alignItems: "center",
            gap: "8px",
          }}
        >
          <Sparkles size={16} />
          <span>Synthetic Dataset Generator (10 Profiles)</span>
        </button>
      </div>

      <div className="two-col-split" style={{ display: "grid", gridTemplateColumns: "1.1fr 0.9fr", gap: "24px", marginBottom: "24px" }}>
        {/* Main Action Panel */}
        {activeTab === "upload" ? (
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>Upload Dataset & Verify Source</h3>
                <p>Provide a source reference to verify provenance and content integrity.</p>
              </div>
              <UploadCloud size={20} style={{ color: "var(--accent)" }} />
            </div>

            {error && (
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "10px",
                  padding: "12px",
                  background: "rgba(239, 68, 68, 0.1)",
                  border: "1px solid rgba(239, 68, 68, 0.25)",
                  borderRadius: "8px",
                  color: "#ef4444",
                  fontSize: "13px",
                  marginBottom: "16px",
                }}
              >
                <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{error}</span>
              </div>
            )}

            {successMsg && (
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "10px",
                  padding: "12px",
                  background: "rgba(16, 185, 129, 0.1)",
                  border: "1px solid rgba(16, 185, 129, 0.25)",
                  borderRadius: "8px",
                  color: "#10b981",
                  fontSize: "13px",
                  marginBottom: "16px",
                }}
              >
                <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{successMsg}</span>
              </div>
            )}

            <form onSubmit={handleUploadSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              {/* File Dropzone */}
              <div
                style={{
                  border: "2px dashed var(--border)",
                  borderRadius: "10px",
                  padding: "24px 16px",
                  textAlign: "center",
                  background: "var(--panel-soft)",
                  cursor: "pointer",
                }}
                onClick={() => document.getElementById("file-upload-input").click()}
              >
                <FileText size={32} style={{ color: "var(--accent)", margin: "0 auto 8px" }} />
                <div style={{ fontWeight: 650, fontSize: "14px", color: "var(--text)" }}>
                  {selectedFile ? selectedFile.name : "Click to select or drop dataset / agent log file"}
                </div>
                <div style={{ fontSize: "12px", color: "var(--muted)", marginTop: "4px" }}>
                  {selectedFile
                    ? `${(selectedFile.size / 1024).toFixed(1)} KB`
                    : "JSON, JSONL, CSV, TXT, or ZIP (Max: 25 MB)"}
                </div>
                <input
                  id="file-upload-input"
                  type="file"
                  accept=".json,.jsonl,.csv,.txt,.zip"
                  onChange={handleFileChange}
                  style={{ display: "none" }}
                />
              </div>

              {/* Dataset Type Selection */}
              <div style={{ display: "flex", gap: "16px" }}>
                <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", cursor: "pointer" }}>
                  <input
                    type="radio"
                    name="datasetType"
                    value="dataset"
                    checked={datasetType === "dataset"}
                    onChange={() => setDatasetType("dataset")}
                  />
                  <strong>Training / Benchmark Dataset</strong>
                </label>
                <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", cursor: "pointer" }}>
                  <input
                    type="radio"
                    name="datasetType"
                    value="provenance_log"
                    checked={datasetType === "provenance_log"}
                    onChange={() => setDatasetType("provenance_log")}
                  />
                  <strong>Agent Execution Log</strong>
                </label>
              </div>

              {/* Universal Source Platform Selection */}
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                    Source Platform / Provenance Type:
                  </label>
                  <select
                    value={sourcePlatform}
                    onChange={(e) => setSourcePlatform(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 12px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  >
                    <option value="GITHUB">GitHub (Repo / Blob / Raw URL)</option>
                    <option value="HUGGINGFACE">Hugging Face (Hub / Dataset URL)</option>
                    <option value="KAGGLE">Kaggle (Dataset / Kernel URL)</option>
                    <option value="GOOGLE_DRIVE">Google Drive (Shared File URL/ID)</option>
                    <option value="DROPBOX">Dropbox (Shared Link)</option>
                    <option value="WEBSITE">Public Website (Direct HTTP/HTTPS)</option>
                    <option value="REST_API">REST API Endpoint</option>
                    <option value="LOCAL_UPLOAD">Local File / Research Benchmark</option>
                    <option value="DATABASE">Relational Database / SQL Dump</option>
                    <option value="UNKNOWN">Third-Party / Unknown Origin</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                    Dataset Name (Optional):
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Heart Disease Benchmark"
                    value={datasetName}
                    onChange={(e) => setDatasetName(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 12px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  />
                </div>
              </div>

              {/* Source URL or URI */}
              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                  {sourcePlatform === "GITHUB"
                    ? "GitHub File / Repo URL:"
                    : sourcePlatform === "DATABASE"
                    ? "Database Connection URI or Table Reference:"
                    : sourcePlatform === "LOCAL_UPLOAD"
                    ? "Local File Path / Benchmark Identifier (Optional):"
                    : "Source URL / URI / Remote Reference:"}
                </label>
                <input
                  type="text"
                  placeholder={getSourceUrlPlaceholder(sourcePlatform)}
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "8px 12px",
                    borderRadius: "6px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13px",
                  }}
                />
                <span style={{ fontSize: "11px", color: "var(--muted)", marginTop: "3px", display: "block" }}>
                  {sourcePlatform === "GITHUB" || sourcePlatform === "HUGGINGFACE" || sourcePlatform === "WEBSITE" || sourcePlatform === "DROPBOX"
                    ? "Remote bytes will be independently retrieved and compared via SHA-256 when publicly accessible."
                    : sourcePlatform === "DATABASE"
                    ? "Database passwords are automatically redacted before storing provenance records."
                    : "Source attribution and local SHA-256 fingerprint are recorded; remote byte matching requires a publicly accessible file endpoint."}
                </span>
              </div>

              {/* Declared Origin Attribution */}
              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                  Declared Origin / Supply Notes:
                </label>
                <input
                  type="text"
                  placeholder="e.g. Downloaded from Kaggle by research team on 2026-11-20"
                  value={declaredOrigin}
                  onChange={(e) => setDeclaredOrigin(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "8px 12px",
                    borderRadius: "6px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13px",
                  }}
                />
              </div>

              {/* Version and Revision */}
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                    {sourcePlatform === "GITHUB" || sourcePlatform === "HUGGINGFACE"
                      ? "Branch or Immutable Commit SHA:"
                      : "Source Revision / Snapshot Tag:"}
                  </label>
                  <input
                    type="text"
                    placeholder={
                      sourcePlatform === "GITHUB" || sourcePlatform === "HUGGINGFACE"
                        ? "e.g. main or 7a9c8b"
                        : "e.g. snapshot-2026-12"
                    }
                    value={branchOrCommit}
                    onChange={(e) => setBranchOrCommit(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 12px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  />
                </div>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                    Dataset Version:
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. v1.0.0"
                    value={datasetVersion}
                    onChange={(e) => setDatasetVersion(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 12px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  />
                </div>
              </div>

              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "4px", color: "var(--text)" }}>
                  Description / Provenance Context:
                </label>
                <input
                  type="text"
                  placeholder="Evaluation benchmark or input dataset context"
                  value={datasetDescription}
                  onChange={(e) => setDatasetDescription(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "8px 12px",
                    borderRadius: "6px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13px",
                  }}
                />
              </div>

              <button
                type="submit"
                disabled={uploading || !selectedFile}
                className="button button-primary"
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "8px",
                  padding: "12px",
                  fontWeight: 650,
                  fontSize: "13px",
                  cursor: uploading || !selectedFile ? "not-allowed" : "pointer",
                  opacity: uploading || !selectedFile ? 0.6 : 1,
                  marginTop: "4px",
                }}
              >
                <UploadCloud size={16} />
                <span>{uploading ? "Ingesting & Verifying Source..." : "Upload Dataset & Verify Source"}</span>
              </button>
            </form>
          </div>
        ) : activeTab === "compare" ? (
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>Upload-to-Upload Fingerprint Comparison</h3>
                <p>Compare SHA-256 digests between two locally uploaded versions (Independent from remote source verification)</p>
              </div>
              <GitCompare size={20} style={{ color: "var(--accent)" }} />
            </div>

            {error && (
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "10px",
                  padding: "12px",
                  background: "rgba(239, 68, 68, 0.1)",
                  border: "1px solid rgba(239, 68, 68, 0.25)",
                  borderRadius: "8px",
                  color: "#ef4444",
                  fontSize: "13px",
                  marginBottom: "16px",
                }}
              >
                <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleRunComparison} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px" }}>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "6px", color: "var(--text)" }}>
                    Base Upload (Version A):
                  </label>
                  <select
                    value={compareIdA}
                    onChange={(e) => setCompareIdA(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 10px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "12px",
                    }}
                  >
                    <option value="">Select Base Upload...</option>
                    {uploads.map((u) => (
                      <option key={u.id} value={u.upload_id}>
                        {u.original_filename} ({u.upload_id})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "6px", color: "var(--text)" }}>
                    Comparison Target (Version B):
                  </label>
                  <select
                    value={compareIdB}
                    onChange={(e) => setCompareIdB(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "8px 10px",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "12px",
                    }}
                  >
                    <option value="">Select Comparison Target...</option>
                    {uploads.map((u) => (
                      <option key={u.id} value={u.upload_id}>
                        {u.original_filename} ({u.upload_id})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="submit"
                disabled={comparing || !compareIdA || !compareIdB}
                className="button button-primary"
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "8px",
                  padding: "10px",
                  fontWeight: 650,
                  fontSize: "13px",
                  cursor: comparing ? "not-allowed" : "pointer",
                }}
              >
                <GitCompare size={16} />
                <span>{comparing ? "Comparing..." : "Compare SHA-256 Fingerprints"}</span>
              </button>
            </form>

            {comparisonResult && (
              <div
                style={{
                  marginTop: "16px",
                  padding: "14px",
                  background:
                    comparisonResult.status === "IDENTICAL"
                      ? "rgba(16, 185, 129, 0.1)"
                      : comparisonResult.status === "MODIFIED"
                      ? "rgba(245, 158, 11, 0.1)"
                      : "rgba(99, 102, 241, 0.1)",
                  border: `1px solid ${
                    comparisonResult.status === "IDENTICAL"
                      ? "rgba(16, 185, 129, 0.3)"
                      : comparisonResult.status === "MODIFIED"
                      ? "rgba(245, 158, 11, 0.3)"
                      : "rgba(99, 102, 241, 0.3)"
                  }`,
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                  <strong
                    style={{
                      fontSize: "14px",
                      color:
                        comparisonResult.status === "IDENTICAL"
                          ? "#10b981"
                          : comparisonResult.status === "MODIFIED"
                          ? "#f59e0b"
                          : "#6366f1",
                    }}
                  >
                    Result: {comparisonResult.status}
                  </strong>
                  <span className="badge">Fingerprint Comparison</span>
                </div>
                <div style={{ color: "var(--text)", marginBottom: "10px", lineHeight: 1.5 }}>
                  {comparisonResult.explanation}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", fontSize: "11px", fontFamily: "monospace" }}>
                  <div style={{ padding: "8px", background: "var(--panel)", borderRadius: "6px" }}>
                    <strong>Upload A ({comparisonResult.upload_a?.version || "v1"}):</strong>
                    <div style={{ color: "var(--muted)", wordBreak: "break-all", marginTop: "2px" }}>
                      {comparisonResult.upload_a?.sha256}
                    </div>
                  </div>
                  <div style={{ padding: "8px", background: "var(--panel)", borderRadius: "6px" }}>
                    <strong>Upload B ({comparisonResult.upload_b?.version || "v2"}):</strong>
                    <div style={{ color: "var(--muted)", wordBreak: "break-all", marginTop: "2px" }}>
                      {comparisonResult.upload_b?.sha256}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>Controlled Synthetic Dataset Generator</h3>
                <p>Generate reproducible benchmarks with valid hash chains</p>
              </div>
              <Sparkles size={20} style={{ color: "var(--accent)" }} />
            </div>

            {error && (
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "10px",
                  padding: "12px",
                  background: "rgba(239, 68, 68, 0.1)",
                  border: "1px solid rgba(239, 68, 68, 0.25)",
                  borderRadius: "8px",
                  color: "#ef4444",
                  fontSize: "13px",
                  marginBottom: "16px",
                }}
              >
                <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{error}</span>
              </div>
            )}

            {successMsg && (
              <div
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "10px",
                  padding: "12px",
                  background: "rgba(16, 185, 129, 0.1)",
                  border: "1px solid rgba(16, 185, 129, 0.25)",
                  borderRadius: "8px",
                  color: "#10b981",
                  fontSize: "13px",
                  marginBottom: "16px",
                }}
              >
                <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{successMsg}</span>
              </div>
            )}

            <form onSubmit={handleGenerateSynthetic} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div>
                <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "6px", color: "var(--text)" }}>
                  Scenario Profile:
                </label>
                <select
                  value={genProfile}
                  onChange={(e) => setGenProfile(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "9px 12px",
                    borderRadius: "8px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13px",
                  }}
                >
                  <option value="normal_execution">Normal Execution (Baseline End-to-End)</option>
                  <option value="multi_agent_execution">Multi-Agent Collaboration (Orchestrator, Researcher, Auditor)</option>
                  <option value="missing_provenance">Missing Provenance (Completeness Penalty Test)</option>
                  <option value="unreliable_source">Unreliable Source (Untrusted External API Test)</option>
                  <option value="tool_failure">Tool Failure (Timeout & Exception Recovery)</option>
                  <option value="integrity_tampering">Integrity Tampering (Isolated Tamper Detection)</option>
                  <option value="high_volume">High Volume Ingestion Benchmark</option>
                  <option value="cyclic_workflow">Cyclic Agent Workflow Execution</option>
                  <option value="noisy_telemetry">Noisy Telemetry (Missing Decision Attributes)</option>
                  <option value="zero_evidence">Zero Evidence (Untrusted Source Isolation)</option>
                </select>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px" }}>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "6px", color: "var(--text)" }}>
                    Target Scale:
                  </label>
                  <select
                    value={genTargetEvents}
                    onChange={(e) => setGenTargetEvents(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "9px 12px",
                      borderRadius: "8px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  >
                    <option value={100}>Small — 100 Events</option>
                    <option value={1000}>Medium — 1,000 Events</option>
                    <option value={10000}>Large — 10,000 Events</option>
                  </select>
                </div>

                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: 650, marginBottom: "6px", color: "var(--text)" }}>
                    Random Seed:
                  </label>
                  <input
                    type="number"
                    value={genSeed}
                    onChange={(e) => setGenSeed(e.target.value)}
                    style={{
                      width: "100%",
                      padding: "9px 12px",
                      borderRadius: "8px",
                      border: "1px solid var(--border)",
                      background: "var(--panel-soft)",
                      color: "var(--text)",
                      fontSize: "13px",
                    }}
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={genLoading}
                className="button button-primary"
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "8px",
                  padding: "12px",
                  fontWeight: 650,
                  fontSize: "13px",
                  cursor: genLoading ? "not-allowed" : "pointer",
                  opacity: genLoading ? 0.6 : 1,
                  marginTop: "6px",
                }}
              >
                <Sparkles size={16} />
                <span>{genLoading ? "Synthesizing Dataset..." : "Generate Controlled Dataset"}</span>
              </button>
            </form>
          </div>
        )}

        {/* Security & Cryptographic Notice */}
        <div className="panel">
          <div className="panel-header">
            <div>
              <h3>Universal Source Verification Standards</h3>
              <p>Cryptographic content verification vs. origin attribution</p>
            </div>
            <Lock size={20} style={{ color: "var(--accent)" }} />
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "10px", fontSize: "13px", color: "var(--muted)", lineHeight: 1.5 }}>
            <p>
              ProofMesh distinguishes <strong>Source Attribution</strong> (who supplied it, where it came from) from <strong>Content Verification</strong> (independent remote byte comparison).
            </p>
            <div style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", border: "1px solid var(--border)" }}>
              <strong style={{ color: "#10b981" }}>CONTENT MATCHED:</strong>
              <div style={{ fontSize: "11px" }}>Uploaded file SHA-256 byte digest perfectly matches independently retrieved remote content.</div>
            </div>
            <div style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", border: "1px solid var(--border)" }}>
              <strong style={{ color: "#ef4444" }}>CONTENT MISMATCH:</strong>
              <div style={{ fontSize: "11px" }}>Remote source file was retrieved, but its SHA-256 digest differs from uploaded bytes.</div>
            </div>
            <div style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", border: "1px solid var(--border)" }}>
              <strong style={{ color: "#06b6d4" }}>SOURCE VERIFIED:</strong>
              <div style={{ fontSize: "11px" }}>Origin confirmed via platform API/registry metadata or certified connector.</div>
            </div>
            <div style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", border: "1px solid var(--border)" }}>
              <strong style={{ color: "#8b5cf6" }}>SOURCE DECLARED:</strong>
              <div style={{ fontSize: "11px" }}>Origin and metadata recorded as declared by user/agent when direct retrieval is not possible.</div>
            </div>
            <div style={{ padding: "8px 10px", background: "var(--panel-soft)", borderRadius: "6px", border: "1px solid var(--border)" }}>
              <strong style={{ color: "#f59e0b" }}>SOURCE NOT ACCESSIBLE:</strong>
              <div style={{ fontSize: "11px" }}>Remote endpoint returned 404, rate limit, authentication barrier, or network timeout.</div>
            </div>
          </div>
        </div>
      </div>

      {/* Uploaded History Table */}
      <div className="panel" style={{ padding: 0, overflow: "hidden" }}>
        <div className="panel-header" style={{ padding: "16px 20px" }}>
          <div>
            <h3>Uploaded Datasets & Provenance Records</h3>
            <p>Ingested datasets, universal source verification statuses, and validation audits</p>
          </div>
        </div>

        {loading ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>
            Loading upload history...
          </div>
        ) : uploads.length === 0 ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>
            No agent data uploaded yet. Select a file above to begin external provenance exploration.
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
              <thead>
                <tr style={{ background: "var(--panel-soft)", borderBottom: "1px solid var(--border)", textAlign: "left" }}>
                  <th style={{ padding: "12px 16px" }}>Filename</th>
                  <th style={{ padding: "12px 16px" }}>Source & Verification Status</th>
                  <th style={{ padding: "12px 16px" }}>Format</th>
                  <th style={{ padding: "12px 16px" }}>Total Events</th>
                  <th style={{ padding: "12px 16px" }}>Agents</th>
                  <th style={{ padding: "12px 16px" }}>Processing</th>
                  <th style={{ padding: "12px 16px", textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {uploads.map((u) => {
                  const summary = u.validation_summary || {};
                  const trace = summary.source_traceability || summary.github_verification || {};
                  const vStatus = trace.verification_status || "SOURCE UNKNOWN";
                  const platformLabel = trace.source_platform || trace.source_type || "Local";
                  const style = getStatusStyle(vStatus);

                  return (
                    <tr key={u.id} style={{ borderBottom: "1px solid var(--border)" }}>
                      <td style={{ padding: "12px 16px", fontWeight: 600 }}>
                        <div>{u.original_filename}</div>
                        <span style={{ fontSize: "11px", color: "var(--muted)", fontFamily: "monospace" }}>
                          {u.upload_id}
                        </span>
                      </td>
                      <td style={{ padding: "12px 16px" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                          <span
                            className="badge"
                            style={{
                              background: "var(--panel-soft)",
                              color: "var(--text)",
                              border: "1px solid var(--border)",
                              fontSize: "10px",
                              fontWeight: 650,
                            }}
                          >
                            {platformLabel}
                          </span>
                          <span
                            className="badge"
                            style={{
                              background: style.bg,
                              color: style.color,
                              border: style.border,
                              fontSize: "11px",
                              fontWeight: 700,
                            }}
                          >
                            {vStatus}
                          </span>
                        </div>
                        {(trace.dataset_name || trace.repo_name) && (
                          <div style={{ fontSize: "11px", color: "var(--muted)", marginTop: "3px" }}>
                            {trace.dataset_name || trace.repo_name} {trace.branch_or_commit_sha ? `(${trace.branch_or_commit_sha})` : ""}
                          </div>
                        )}
                      </td>
                      <td style={{ padding: "12px 16px", textTransform: "uppercase", fontSize: "12px" }}>
                        {u.file_type}
                      </td>
                      <td style={{ padding: "12px 16px" }}>{u.total_events}</td>
                      <td style={{ padding: "12px 16px" }}>{u.total_agents}</td>
                      <td style={{ padding: "12px 16px" }}>
                        <span
                          className="badge"
                          style={{
                            background: u.processing_status === "processed" ? "rgba(16, 185, 129, 0.15)" : "rgba(239, 68, 68, 0.15)",
                            color: u.processing_status === "processed" ? "#10b981" : "#ef4444",
                            border: "none",
                          }}
                        >
                          {u.processing_status.toUpperCase()}
                        </span>
                      </td>
                      <td style={{ padding: "12px 16px", textAlign: "right" }}>
                        <div style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}>
                          {u.file_available === false && (
                            <span
                              className="badge"
                              style={{ background: "rgba(245, 158, 11, 0.14)", color: "#f59e0b", border: "none", fontSize: "10.5px" }}
                            >
                              Missing File
                            </span>
                          )}
                          <button
                            type="button"
                            className="button"
                            onClick={() => handleInspect(u)}
                            style={{ padding: "4px 8px", fontSize: "12px" }}
                          >
                            <Eye size={15} style={{ marginRight: "4px" }} />
                            Inspect
                          </button>
                          <button
                            type="button"
                            className="button button-secondary"
                            onClick={() => handleDeleteUpload(u.upload_id)}
                            title="Delete upload record"
                            style={{ padding: "4px 8px", fontSize: "12px", color: "#ef4444" }}
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Inspect Modal */}
      {inspectUpload && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0, 0, 0, 0.6)",
            backdropFilter: "blur(4px)",
            display: "grid",
            placeItems: "center",
            padding: "20px",
            zIndex: 1000,
          }}
          onClick={() => setInspectUpload(null)}
        >
          <div
            className="panel"
            style={{ width: "100%", maxWidth: "750px", maxHeight: "88vh", overflowY: "auto" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
              <div>
                <h3 style={{ margin: "0 0 4px" }}>{inspectUpload.original_filename}</h3>
                <span style={{ fontSize: "12px", color: "var(--muted)", fontFamily: "monospace" }}>
                  {inspectUpload.upload_id}
                </span>
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={() => setInspectUpload(null)}
                aria-label="Close"
              >
                <X size={18} />
              </button>
            </div>

            {/* Universal Source Traceability & Fingerprint Card */}
            {(() => {
              const summary = inspectUpload.validation_summary || {};
              const trace = summary.source_traceability || summary.github_verification || {};
              const vStatus = trace.verification_status || "SOURCE UNKNOWN";
              const style = getStatusStyle(vStatus);
              const upHash = trace.content_sha256 || trace.uploaded_file_sha256 || summary.snapshot_sha256 || "N/A";
              const remoteHash = trace.remote_file_sha256 || "N/A";
              const sourcePlatform = trace.source_platform || trace.source_type || "Local Upload";
              const targetUrl = trace.source_url || trace.github_file_url;

              return (
                <div
                  style={{
                    padding: "14px",
                    background: "var(--panel-soft)",
                    borderRadius: "8px",
                    border: "1px solid var(--border)",
                    marginBottom: "16px",
                    fontSize: "12px",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                      <GitBranch size={16} style={{ color: "var(--accent)" }} />
                      <strong style={{ fontSize: "13px" }}>Universal Source Provenance &amp; SHA-256 Fingerprint</strong>
                    </div>
                    <span
                      className="badge"
                      style={{
                        background: style.bg,
                        color: style.color,
                        border: style.border,
                        fontWeight: 700,
                      }}
                    >
                      {vStatus}
                    </span>
                  </div>

                  <div style={{ color: "var(--text)", margin: "6px 0 10px", lineHeight: 1.5 }}>
                    {trace.explanation || "No explanation recorded."}
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "8px", marginBottom: "8px" }}>
                    <div>
                      <span style={{ color: "var(--muted)" }}>Platform: </span>
                      <strong>{sourcePlatform}</strong>
                    </div>
                    <div>
                      <span style={{ color: "var(--muted)" }}>Version: </span>
                      <strong>{trace.dataset_version || "v1.0.0"}</strong>
                    </div>
                    <div>
                      <span style={{ color: "var(--muted)" }}>Source ID: </span>
                      <strong style={{ fontFamily: "monospace" }}>{trace.source_id || "N/A"}</strong>
                    </div>
                    <div>
                      <span style={{ color: "var(--muted)" }}>Provenance Confidence: </span>
                      <strong>{trace.provenance_confidence !== undefined ? `${trace.provenance_confidence}%` : "Recorded"}</strong>
                    </div>
                  </div>

                  {trace.declared_origin && (
                    <div style={{ marginBottom: "8px" }}>
                      <span style={{ color: "var(--muted)" }}>Declared Origin: </span>
                      <strong>{trace.declared_origin}</strong>
                    </div>
                  )}

                  {targetUrl && (
                    <div style={{ marginBottom: "8px" }}>
                      <span style={{ color: "var(--muted)" }}>Source Reference URI: </span>
                      {targetUrl.startsWith("http") ? (
                        <a
                          href={targetUrl}
                          target="_blank"
                          rel="noreferrer"
                          style={{ color: "var(--accent)", textDecoration: "underline", display: "inline-flex", alignItems: "center", gap: "4px" }}
                        >
                          {targetUrl} <ExternalLink size={12} />
                        </a>
                      ) : (
                        <span style={{ fontFamily: "monospace" }}>{targetUrl}</span>
                      )}
                    </div>
                  )}

                  {/* Dual SHA-256 Display */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px", margin: "10px 0" }}>
                    <div style={{ padding: "8px", background: "var(--panel)", borderRadius: "6px", fontFamily: "monospace", fontSize: "11px" }}>
                      <div style={{ color: "var(--muted)", marginBottom: "2px" }}>Uploaded File SHA-256:</div>
                      <div style={{ color: "var(--text)", wordBreak: "break-all" }}>{upHash}</div>
                    </div>
                    <div style={{ padding: "8px", background: "var(--panel)", borderRadius: "6px", fontFamily: "monospace", fontSize: "11px" }}>
                      <div style={{ color: "var(--muted)", marginBottom: "2px" }}>Remote Source SHA-256:</div>
                      <div style={{ color: remoteHash !== "N/A" ? "var(--text)" : "var(--muted)", wordBreak: "break-all" }}>
                        {remoteHash}
                      </div>
                    </div>
                  </div>

                  {neo4jActionStatus && (
                    <div
                      style={{
                        marginTop: "8px",
                        padding: "8px",
                        background: neo4jActionStatus.success ? "rgba(16, 185, 129, 0.1)" : "rgba(239, 68, 68, 0.1)",
                        borderRadius: "6px",
                        color: neo4jActionStatus.success ? "#10b981" : "#ef4444",
                      }}
                    >
                      {neo4jActionStatus.message}
                    </div>
                  )}
                </div>
              );
            })()}

            <div style={{ display: "flex", gap: "10px", marginBottom: "16px", flexWrap: "wrap" }}>
              <button
                type="button"
                className="button"
                onClick={() => handleVerifyIntegrity(inspectUpload.upload_id)}
                style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px" }}
              >
                <Lock size={15} />
                <span>Verify Snapshot Digest</span>
              </button>
              <button
                type="button"
                className="button"
                onClick={() => handleAuditDataset(inspectUpload.upload_id)}
                disabled={validating}
                style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px" }}
              >
                <FileCheck size={15} />
                <span>{validating ? "Auditing Schema..." : "Audit Quality & Completeness"}</span>
              </button>
              <button
                type="button"
                className="button"
                onClick={() => handleRegisterNeo4j(inspectUpload.upload_id)}
                style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px" }}
              >
                <Database size={15} />
                <span>Register to Neo4j Graph</span>
              </button>
              <button
                type="button"
                className="button button-primary"
                onClick={() => {
                  setInspectUpload(null);
                  if (onSelectUploadForGraph) onSelectUploadForGraph(inspectUpload.upload_id);
                  if (onNavigate) onNavigate("workflow");
                }}
                style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px" }}
              >
                <Layers size={15} />
                <span>Visualize in Graph</span>
              </button>
            </div>

            {/* Dataset Quality Validation Card */}
            {validationResult && (
              <div
                style={{
                  padding: "14px",
                  background: validationResult.valid ? "rgba(16, 185, 129, 0.08)" : "rgba(239, 68, 68, 0.08)",
                  border: `1px solid ${validationResult.valid ? "rgba(16, 185, 129, 0.25)" : "rgba(239, 68, 68, 0.25)"}`,
                  borderRadius: "8px",
                  marginBottom: "16px",
                  fontSize: "12px",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                  <strong style={{ display: "inline-flex", alignItems: "center", gap: "6px", color: validationResult.valid ? "#10b981" : "#ef4444", fontSize: "13px" }}>
                    {validationResult.valid ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
                    <span>{validationResult.valid ? "Schema & Provenance Audit PASSED" : "Quality Issues Detected"}</span>
                  </strong>
                  <span
                    style={{
                      padding: "2px 8px",
                      borderRadius: "4px",
                      background: "var(--panel-soft)",
                      fontWeight: 700,
                      color: "var(--accent)",
                    }}
                  >
                    Completeness: {validationResult.completeness_score}% ({validationResult.completeness_classification})
                  </span>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "8px", margin: "8px 0" }}>
                  <div style={{ padding: "6px 8px", background: "var(--panel)", borderRadius: "6px" }}>
                    <strong>Total Events:</strong> {validationResult.total_events}
                  </div>
                  <div style={{ padding: "6px 8px", background: "var(--panel)", borderRadius: "6px" }}>
                    <strong>Missing Fields:</strong> {validationResult.missing_fields_count}
                  </div>
                  <div style={{ padding: "6px 8px", background: "var(--panel)", borderRadius: "6px" }}>
                    <strong>Duplicates:</strong> {validationResult.duplicate_count}
                  </div>
                </div>
              </div>
            )}

            {integrityResult && (
              <div
                style={{
                  padding: "12px",
                  background: integrityResult.verified ? "rgba(16, 185, 129, 0.1)" : "rgba(239, 68, 68, 0.1)",
                  border: `1px solid ${integrityResult.verified ? "rgba(16, 185, 129, 0.3)" : "rgba(239, 68, 68, 0.3)"}`,
                  borderRadius: "8px",
                  marginBottom: "16px",
                  fontSize: "12px",
                  lineHeight: 1.5,
                }}
              >
                <strong style={{ display: "inline-flex", alignItems: "center", gap: "6px", color: integrityResult.verified ? "#10b981" : "#ef4444" }}>
                  {integrityResult.verified ? <CheckCircle2 size={15} /> : <XCircle size={15} />}
                  <span>{integrityResult.verified ? "Snapshot Integrity PASS" : "Tampering Detected"}</span>
                </strong>
                <div>Hash: {integrityResult.current_snapshot_hash}</div>
                <div style={{ color: "var(--muted)", marginTop: "4px" }}>{integrityResult.explanation}</div>
              </div>
            )}

            <div style={{ fontSize: "13px" }}>
              <h4 style={{ margin: "0 0 10px" }}>Extracted Provenance Events ({uploadEvents.length})</h4>
              <div style={{ maxHeight: "260px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "8px" }}>
                {uploadEvents.map((ev, i) => (
                  <div
                    key={i}
                    style={{
                      padding: "10px",
                      background: "var(--panel-soft)",
                      borderRadius: "6px",
                      border: "1px solid var(--border)",
                      fontSize: "12px",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
                      <span style={{ fontWeight: 650, color: "var(--accent)" }}>{ev.event_type}</span>
                      <span style={{ color: "var(--muted)" }}>{ev.timestamp}</span>
                    </div>
                    {ev.tool && <div><strong>Tool:</strong> {ev.tool}</div>}
                    {ev.output && <div style={{ color: "var(--muted)", marginTop: "2px" }}><strong>Output:</strong> {String(ev.output).substring(0, 100)}...</div>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
