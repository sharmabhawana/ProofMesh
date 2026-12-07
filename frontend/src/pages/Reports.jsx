import { useState, useEffect } from "react";
import {
  FileText,
  Download,
  Search,
  RefreshCw,
} from "lucide-react";
import dashboardService from "../services/dashboardService";

export default function Reports() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [downloadingId, setDownloadingId] = useState(null);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const [datasets, setDatasets] = useState([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [manifestFormat, setManifestFormat] = useState("both");
  const [generating, setGenerating] = useState(false);

  const fetchReports = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await dashboardService.getReports();
      setReports(data);
      setLastUpdated(new Date());
    } catch (err) {
      console.error("Failed to fetch reports:", err);
      setError(err?.response?.data?.detail || "Failed to load analytical reports.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.allSettled([dashboardService.getReports(), dashboardService.getAnalyzedDatasets()])
      .then(([repRes, dsRes]) => {
        if (!active) return;
        if (repRes.status === "fulfilled") {
          setReports(repRes.value);
          setLastUpdated(new Date());
          setError(null);
        } else {
          setError(repRes.reason?.response?.data?.detail || "Failed to load analytical reports.");
        }
        if (dsRes.status === "fulfilled") {
          const dsList = dsRes.value || [];
          setDatasets(dsList);
          if (dsList.length > 0) setSelectedDatasetId(dsList[0].dataset_id);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleDownload = async (report) => {
    setDownloadingId(report.report_id);
    try {
      const isPdf =
        report.report_type?.includes("pdf") ||
        String(report.safe_file_reference || "").toLowerCase().endsWith(".pdf");
      const ext = isPdf ? "pdf" : "json";
      const filename = `${report.report_name.replace(/[^a-zA-Z0-9_-]/g, "_")}.${ext}`;
      await dashboardService.downloadReport(report.report_id, filename);
    } catch {
      alert("Failed to download report. Check your session permissions.");
    } finally {
      setDownloadingId(null);
    }
  };

  const handleGenerateManifest = async () => {
    setGenerating(true);
    setError(null);
    try {
      await dashboardService.generateProvenanceManifest({
        dataset_id: selectedDatasetId || null,
        format: manifestFormat,
      });
      await fetchReports();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to generate Provenance Manifest.");
    } finally {
      setGenerating(false);
    }
  };

  const filteredReports = reports.filter((r) => {
    const matchesSearch =
      r.report_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      r.report_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (r.workflow_id && r.workflow_id.toLowerCase().includes(searchTerm.toLowerCase()));

    const matchesType = typeFilter === "all" || r.report_type === typeFilter;
    return matchesSearch && matchesType;
  });

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <span className="badge">Audit & Compliance Artifacts</span>
          <h2>Analytical Reports</h2>
          <p>
            Inspect and securely download cryptographically verified audit reports, including live AI
            workflow provenance trails, ingestion integrity audits, and trust evaluations.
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
            onClick={fetchReports}
            disabled={loading}
            style={{ height: "38px" }}
            title="Reload analytical reports"
          >
            <RefreshCw size={16} className={loading ? "spin" : ""} />
            <span>{loading ? "Refreshing..." : "Refresh"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="error-banner" style={{ marginBottom: "16px" }}>
          {error}
        </div>
      )}

      {/* Provenance Manifest Generator Bar (PDF & JSON) */}
      <div className="panel" style={{ padding: "16px 20px", marginBottom: "16px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
          <div>
            <strong style={{ fontSize: "13.5px" }}>Generate Verifiable Provenance Manifest (PDF &amp; JSON)</strong>
            <div style={{ fontSize: "12px", color: "var(--muted)" }}>
              Includes source attribution, DOI/license (if provided), SHA-256 comparison, AI workflow evidence, trust factors, impact analysis, and limitations.
            </div>
          </div>
          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
            <select value={selectedDatasetId} onChange={(e) => setSelectedDatasetId(e.target.value)} style={{ height: "36px", minWidth: "200px" }}>
              <option value="">System Provenance Ledger</option>
              {datasets.map((d) => (
                <option key={d.dataset_id} value={d.dataset_id}>
                  {d.dataset_name} ({d.verification_status})
                </option>
              ))}
            </select>
            <select value={manifestFormat} onChange={(e) => setManifestFormat(e.target.value)} style={{ height: "36px" }}>
              <option value="both">PDF + JSON</option>
              <option value="pdf">PDF Only</option>
              <option value="json">JSON Only</option>
            </select>
            <button type="button" className="button button-primary" disabled={generating} onClick={handleGenerateManifest} style={{ height: "36px" }}>
              <FileText size={15} />
              <span>{generating ? "Generating..." : "Generate Manifest"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="panel" style={{ padding: "16px 20px", marginBottom: "20px" }}>
        <div style={{ display: "flex", gap: "14px", flexWrap: "wrap", alignItems: "center" }}>
          <div style={{ position: "relative", flex: 1, minWidth: "240px" }}>
            <Search
              size={16}
              style={{
                position: "absolute",
                left: "12px",
                top: "50%",
                transform: "translateY(-50%)",
                color: "var(--muted)",
                pointerEvents: "none",
              }}
            />
            <input
              type="text"
              placeholder="Search reports by name, ID, or workflow..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                width: "100%",
                height: "38px",
                paddingLeft: "36px",
              }}
            />
          </div>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            style={{
              height: "38px",
              minWidth: "200px",
            }}
          >
            <option value="all">All Report Categories</option>
            <option value="provenance_manifest_pdf">Provenance Manifest (PDF)</option>
            <option value="provenance_manifest_json">Provenance Manifest (JSON)</option>
            <option value="provenance">Provenance Execution</option>
            <option value="upload_validation">Ingestion &amp; Validation</option>
            <option value="trust">Trust Assessment</option>
            <option value="integrity">Integrity Verification</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="panel" style={{ padding: 0, overflow: "hidden" }}>
        {loading ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>
            Loading audit reports from storage...
          </div>
        ) : filteredReports.length === 0 ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>
            No reports available yet. Run an AI workflow or ingest agent logs to generate analytical reports.
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
              <thead>
                <tr style={{ background: "var(--panel-soft)", borderBottom: "1px solid var(--border)", textAlign: "left" }}>
                  <th style={{ padding: "12px 16px" }}>Report Title</th>
                  <th style={{ padding: "12px 16px" }}>Category</th>
                  <th style={{ padding: "12px 16px" }}>Report ID</th>
                  <th style={{ padding: "12px 16px" }}>Generated At</th>
                  <th style={{ padding: "12px 16px", textAlign: "right" }}>Download</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.map((r) => (
                  <tr key={r.id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "12px 16px", fontWeight: 650 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                        <FileText size={16} style={{ color: "var(--accent)" }} />
                        <span>{r.report_name}</span>
                      </div>
                    </td>
                    <td style={{ padding: "12px 16px" }}>
                      <span className="badge" style={{ textTransform: "capitalize" }}>
                        {r.report_type.replace("_", " ")}
                      </span>
                    </td>
                    <td style={{ padding: "12px 16px", fontFamily: "monospace", fontSize: "12px", color: "var(--muted)" }}>
                      {r.report_id}
                    </td>
                    <td style={{ padding: "12px 16px", color: "var(--muted)", fontSize: "12px" }}>
                      {r.created_at ? new Date(r.created_at).toLocaleString() : "N/A"}
                    </td>
                    <td style={{ padding: "12px 16px", textAlign: "right" }}>
                      <button
                        type="button"
                        className="button button-primary"
                        disabled={downloadingId === r.report_id}
                        onClick={() => handleDownload(r)}
                        style={{
                          padding: "6px 12px",
                          fontSize: "12px",
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "6px",
                        }}
                      >
                        <Download size={16} />
                        <span>
                          {downloadingId === r.report_id
                            ? "Downloading..."
                            : r.report_type?.includes("pdf") || String(r.safe_file_reference || "").toLowerCase().endsWith(".pdf")
                            ? "Download PDF"
                            : "Download JSON"}
                        </span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

