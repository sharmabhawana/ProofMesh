import api from "./api";

export const dashboardService = {
  /**
   * Fetch complete Neo4j workflow provenance graph
   */
  async getWorkflowGraph() {
    const response = await api.get("/api/workflow-graph");
    return response.data;
  },

  /**
   * Fetch SHA-256 integrity verification status
   */
  async getIntegrityStatus() {
    const response = await api.get("/api/integrity-status");
    return response.data;
  },

  /**
   * Run safe isolated tampering detection demonstration
   */
  async simulateTamper() {
    const response = await api.post("/api/integrity/simulate-tamper");
    return response.data;
  },

  /**
   * Fetch ProofMesh rule-based trust assessment
   */
  async getTrustScore() {
    const response = await api.get("/api/trust-score");
    return response.data;
  },

  /**
   * Perform dependency-based impact analysis
   * @param {Object} params
   * @param {string} params.node_type - "Agent" | "Tool" | "DataSource" | "Decision"
   * @param {string} params.node_id - node identifier
   * @param {boolean} [params.unreliable=false] - simulation flag
   * @param {boolean} [params.check_integrity=false] - verify chain during analysis
   */
  async getImpactAnalysis({
    node_type = "DataSource",
    node_id = "controlled_proofmesh_knowledge_base",
    unreliable = false,
    check_integrity = true,
  } = {}) {
    const response = await api.get("/api/impact-analysis", {
      params: {
        node_type,
        node_id,
        unreliable,
        check_integrity,
      },
    });
    return response.data;
  },

  /**
   * Fetch FastAPI backend health status
   */
  async getHealth() {
    const response = await api.get("/health");
    return response.data;
  },

  /**
   * Fetch root API home info
   */
  async getHome() {
    const response = await api.get("/");
    return response.data;
  },

  /**
   * Fetch user list for admin
   */
  async getAdminUsers() {
    const response = await api.get("/api/auth/admin/users");
    return response.data;
  },

  async getAdminOverview() {
    const response = await api.get("/api/auth/admin/overview");
    return response.data;
  },

  async getPublicOverview() {
    const response = await api.get("/api/public/overview");
    return response.data;
  },

  /**
   * Toggle user active state
   */
  async updateUserStatus(userId, isActive) {
    const response = await api.patch(`/api/auth/admin/users/${userId}/status`, {
      is_active: isActive,
    });
    return response.data;
  },

  /**
   * Execute real AI agent workflow
   */
  async runWorkflow({
    workflow_name,
    task_description,
    model_name = "gemini-3.5-flash-lite",
    dataset_id = null,
  }) {
    const payload = {
      workflow_name,
      task_description,
      model_name,
    };
    if (dataset_id) {
      payload.dataset_id = dataset_id;
    }
    const response = await api.post("/api/workflows/run", payload, {
      timeout: 120000,
    });
    return response.data;
  },

  /**
   * Fetch all user workflows
   */
  async getWorkflows() {
    const response = await api.get("/api/workflows");
    return response.data;
  },

  /**
   * Fetch specific workflow details
   */
  async getWorkflowDetails(workflowId) {
    const response = await api.get(`/api/workflows/${workflowId}`);
    return response.data;
  },

  /**
   * Upload external agent execution log or dataset with source traceability
   */
  async uploadAgentData(file, metadata = {}) {
    const formData = new FormData();
    formData.append("file", file);
    if (metadata.source_type) formData.append("source_type", metadata.source_type);
    if (metadata.source_url) formData.append("source_url", metadata.source_url);
    if (metadata.dataset_name) formData.append("dataset_name", metadata.dataset_name);
    if (metadata.declared_origin) formData.append("declared_origin", metadata.declared_origin);
    if (metadata.github_file_url) formData.append("github_file_url", metadata.github_file_url);
    if (metadata.github_repo_url) formData.append("github_repo_url", metadata.github_repo_url);
    if (metadata.file_path_in_repo) formData.append("file_path_in_repo", metadata.file_path_in_repo);
    if (metadata.branch_or_commit) formData.append("branch_or_commit", metadata.branch_or_commit);
    if (metadata.file_url) formData.append("file_url", metadata.file_url);
    if (metadata.dataset_version) formData.append("dataset_version", metadata.dataset_version);
    if (metadata.dataset_description) formData.append("dataset_description", metadata.dataset_description);
    if (metadata.dataset_type) formData.append("dataset_type", metadata.dataset_type);

    const response = await api.post("/api/uploads", formData, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
      timeout: 60000,
    });
    return response.data;
  },

  /**
   * Compare cryptographic fingerprints between two uploads/versions
   */
  async compareFingerprints(uploadIdA, uploadIdB) {
    const response = await api.post("/api/uploads/compare-fingerprints", {
      upload_id_a: uploadIdA,
      upload_id_b: uploadIdB,
    });
    return response.data;
  },

  /**
   * Register or re-link upload (:DataSource) into Neo4j graph
   */
  async registerUploadToNeo4j(uploadId) {
    const response = await api.post(`/api/uploads/${uploadId}/register-graph`, null, {
      timeout: 60000,
    });
    return response.data;
  },

  /**
   * Fetch all user uploads
   */
  async getUploads() {
    const response = await api.get("/api/uploads");
    return response.data;
  },

  /**
   * Fetch upload details
   */
  async getUploadDetails(uploadId) {
    const response = await api.get(`/api/uploads/${uploadId}`);
    return response.data;
  },

  /**
   * Fetch parsed events for upload
   */
  async getUploadEvents(uploadId) {
    const response = await api.get(`/api/uploads/${uploadId}/events`);
    return response.data;
  },

  /**
   * Fetch live recorded agent provenance events from the active ledger
   */
  async getLiveProvenanceEvents() {
    const response = await api.get("/api/workflows/ledger/events");
    return response.data;
  },

  /**
   * Fetch analysis metrics for upload
   */
  async getUploadAnalysis(uploadId) {
    const response = await api.get(`/api/uploads/${uploadId}/analysis`);
    return response.data;
  },

  /**
   * Fetch React Flow graph for upload
   */
  async getUploadGraph(uploadId) {
    const response = await api.get(`/api/uploads/${uploadId}/graph`);
    return response.data;
  },

  /**
   * Verify upload cryptographic snapshot integrity
   */
  async getUploadIntegrity(uploadId) {
    const response = await api.get(`/api/uploads/${uploadId}/integrity`);
    return response.data;
  },

  /**
   * Fetch all generated reports
   */
  async getReports() {
    const response = await api.get("/api/reports");
    return response.data;
  },

  /**
   * Download a specific report
   */
  async downloadReport(reportId, filename = "report.json") {
    const response = await api.get(`/api/reports/${reportId}/download`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => window.URL.revokeObjectURL(url), 1000);
  },

  /**
   * Dataset Engine APIs: Profiles, Generation, Validation, and Benchmarks
   */
  async getDatasetProfiles() {
    const response = await api.get("/api/datasets/profiles");
    return response.data;
  },

  async generateDataset(data) {
    const response = await api.post("/api/datasets/generate", data, {
      timeout: 60000,
    });
    return response.data;
  },

  // ==========================================================
  // Universal Data Provenance Analyzer
  // ==========================================================
  async analyzerUploadFile(file, meta = {}) {
    const formData = new FormData();
    formData.append("file", file);
    Object.entries(meta).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        formData.append(k, v);
      }
    });
    const response = await api.post("/api/analyzer/upload-file", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });
    return response.data;
  },

  async analyzerFetchUrl(payload) {
    const response = await api.post("/api/analyzer/fetch-url", payload, {
      timeout: 60000,
    });
    return response.data;
  },

  async analyzerVerifyFileWithUrl(file, meta = {}) {
    const formData = new FormData();
    formData.append("file", file);
    Object.entries(meta).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        formData.append(k, v);
      }
    });
    const response = await api.post("/api/analyzer/verify-file-with-url", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });
    return response.data;
  },

  async runTamperExperiment(payload = {}) {
    const response = await api.post("/api/analyzer/tamper-experiment", payload, {
      timeout: 60000,
    });
    return response.data;
  },

  async flagDatasetIntegrity(datasetId, compromised = true, reason = "") {
    const response = await api.post(`/api/analyzer/datasets/${datasetId}/flag-integrity`, {
      compromised,
      reason: reason || undefined,
    });
    return response.data;
  },

  async getAnalyzedDatasets() {
    const response = await api.get("/api/analyzer/datasets");
    return response.data;
  },

  async getAnalyzedDatasetDetail(datasetId) {
    const response = await api.get(`/api/analyzer/datasets/${datasetId}`);
    return response.data;
  },

  async compareAnalyzedDatasets(datasetIdA, datasetIdB) {
    const response = await api.post("/api/analyzer/compare", {
      dataset_id_a: datasetIdA,
      dataset_id_b: datasetIdB,
    });
    return response.data;
  },

  async reuploadDatasetFile(datasetId, file) {
    const formData = new FormData();
    formData.append("file", file);
    const response = await api.post(`/api/analyzer/datasets/${datasetId}/reupload`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });
    return response.data;
  },

  async deleteAnalyzedDataset(datasetId) {
    const response = await api.delete(`/api/analyzer/datasets/${datasetId}`);
    return response.data;
  },

  async deleteUpload(uploadId) {
    const response = await api.delete(`/api/uploads/${uploadId}`);
    return response.data;
  },

  // ==========================================================
  // Optional Reproducible ML Provenance Experiment (Generic Tabular CSV)
  // ==========================================================
  async inspectMlDatasetSchema(datasetId) {
    const response = await api.get(`/api/ml/datasets/${datasetId}/schema`);
    return response.data;
  },

  async trainMlModel(payload = {}) {
    const response = await api.post("/api/ml/train-model", payload, {
      timeout: 90000,
    });
    return response.data;
  },

  async getMlRuns() {
    const response = await api.get("/api/ml/runs");
    return response.data;
  },

  async predictMlModel(runId, features) {
    const response = await api.post("/api/ml/predict", {
      run_id: runId,
      features,
    });
    return response.data;
  },

  // ==========================================================
  // PDF & JSON Provenance Manifest Generation
  // ==========================================================
  async generateProvenanceManifest({ dataset_id = null, format = "both" } = {}) {
    const response = await api.post(
      "/api/reports/provenance-manifest",
      { dataset_id, format },
      { timeout: 60000 }
    );
    return response.data;
  },

  async validateDataset(data) {
    const response = await api.post("/api/datasets/validate", data);
    return response.data;
  },

  async getDatasetBenchmarks() {
    const response = await api.get("/api/datasets/benchmarks");
    return response.data;
  },
};

export default dashboardService;

