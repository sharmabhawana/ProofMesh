# ProofMesh — Cryptographically Verifiable Provenance, Integrity, and Trust Framework for Autonomous AI Agents

**B.Tech Minor Degree Project Technical Documentation**

- **Repository:** `https://github.com/sharmabhawana/ProofMesh` (`main` branch)
- **Live Frontend:** `https://proofmesh-frontend.onrender.com`
- **Live Backend:** `https://proofmesh-backend.onrender.com`

---

## 1. Problem Statement

Autonomous AI agents powered by Large Language Models (LLMs) increasingly retrieve external datasets, execute analytical tools, and generate decisions or recommendations. In practice, three critical accountability gaps arise:

1. **Opaque Data Lineage:** It is rarely clear which exact dataset snapshot, URL, version, or modified copy an agent actually processed.
2. **Silent Data Tampering:** Without cryptographic fingerprinting (SHA-256), unauthorized edits to input CSV/JSON files or intermediate execution logs go undetected.
3. **Unverified Trust & Downstream Impact:** When a dataset fails integrity verification or lacks verifiable origin attribution, operators cannot systematically trace which workflows, decisions, or trained ML artifacts depended on the affected file.

**ProofMesh** addresses these gaps by recording verifiable cryptographic provenance across dataset ingestion, controlled AI-agent execution, reproducible ML experiments, graph lineage (Neo4j), relational persistence (PostgreSQL), evidence-based trust evaluation, and dependency-based impact traversal (NetworkX/BFS).

---

## 2. Project Objectives

1. **Data Provenance:** Capture origin metadata, retrieval timestamps, file schemas, and user ownership.
2. **Source Traceability:** Distinguish user-declared attribution from independently retrieved online evidence.
3. **Cryptographic Integrity:** Compute SHA-256 file digests and tamper-evident hash chains over AI-agent events, demonstrating detection of unauthorized modifications (`HASH_MATCH` vs `HASH_MISMATCH`).
4. **AI-Agent Transparency:** Bind Google Gemini + LangChain tool executions directly to dataset IDs, SHA-256 digests, and controlled Pandas statistics so numerical outputs are computed rather than invented.
5. **Evidence-Based Trust Assessment:** Evaluate confidence transparently across documented provenance factors without claiming arbitrary objectivity.
6. **Dependency-Based Impact Analysis:** Traverse directed provenance graphs to flag workflows and decisions whose supporting dataset integrity requires review.
7. **Auditable Reporting:** Export machine-readable JSON and human-readable PDF provenance manifests.

---

## 3. Dataset Selection, Justification & Official Citation

### Why the UCI Bike Sharing Dataset Was Selected
- **Real-world public benchmark:** Widely peer-reviewed, non-synthetic temporal demand dataset spanning two years (2011–2012).
- **Rich multimodal structure:** Combines calendar, meteorological, seasonal, and hourly/daily demand features (`cnt = casual + registered`), enabling meaningful controlled Pandas analytics (`dataset_analysis_tool`), clear Gemini natural-language summaries, and reproducible tabular regression (`RandomForestRegressor`).
- **Dual granularity:** `hour.csv` serves as the primary benchmark (`17,379` rows × `17` columns, `1,156,736` bytes), and `day.csv` serves as a structural comparison dataset (`731` rows × `16` columns, `57,569` bytes). Note: While the UCI catalog page summary notes 17,389 instances, the actual `hour.csv` file distributed in the official UCI archive contains `17,379` data rows (`17,380` lines including header).

### Official Attribution & Citation
- **Dataset Name:** Bike Sharing Dataset (ID: 275)
- **Repository:** UCI Machine Learning Repository
- **Official Page:** `https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset`
- **Direct Archive URL:** `https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip`
- **DOI:** `10.24432/C5W894`
- **Original Contributor:** Hadi Fanaee-T
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Citation:**
  > Fanaee-T, H. (2013). *Bike Sharing Dataset* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5W894

---

## 4. Conceptual Distinction: Dataset Provenance vs. ML Model Training vs. AI-Agent Execution

A frequent academic question is whether "ProofMesh is trained." ProofMesh itself is **not a machine learning model**; it is a software provenance, cryptographic verification, and graph-traceability framework:

| Dimension | Dataset Provenance (`universal_analyzer.py`) | AI-Agent Execution (`routers/workflows.py` + `dataset_tools.py`) | Reproducible ML Experiment (`ml_experiment.py`) |
|---|---|---|---|
| **Purpose** | Verify origin, schema, retrieval evidence, and SHA-256 fingerprint of input files | Answer natural-language questions using Google Gemini grounded by deterministic Pandas tools | Optional demonstration showing how ML training runs and predictions bind to dataset hashes |
| **Learning / Training?** | None (deterministic hashing & parsing) | None (uses pre-trained Gemini API via LangChain; no fine-tuning) | Yes (`RandomForestRegressor` fit on 80/20 split of `hour.csv`, `random_state=42`) |
| **Output Artifacts** | `DatasetRecord`, `VerificationEventRecord`, Neo4j `Dataset -> DatasetFile -> SHA256Hash` | `Workflow`, 9-step SHA-256 ledger events, Neo4j `Dataset -> Workflow -> Tool -> Evidence -> Decision` | `MLTrainingRun`, `.joblib` model artifact, MAE/RMSE/R², Neo4j `Dataset -> TrainingRun -> ModelVersion -> Prediction` |

---

## 5. System Architecture & Module Breakdown

```
React + Vite Frontend (9 Core Areas)
   │  Axios + JWT Bearer Auth (30s default / 120s workflow timeout)
   ▼
FastAPI Backend (`main.py`)
   ├── Auth & RBAC (`auth/`) ───────────────► PostgreSQL (Supabase Prod / SQLite Dev)
   ├── Universal Analyzer (`universal_analyzer.py`, `routers/provenance_analyzer.py`)
   │     ├── SSRF-Safe Fetcher (`security_utils.py`)
   │     └── SHA-256 Hashing & Tamper Copy Experiment
   ├── Dataset-Aware AI Agent (`routers/workflows.py`, `dataset_tools.py`, `provenance_logger.py`)
   │     ├── Controlled Pandas Tool (`dataset_analysis_tool`)
   │     ├── Google Gemini LLM via LangChain Callbacks
   │     └── Cryptographic Hash Chain (`provenance_integrity.py`)
   ├── Optional ML Provenance (`ml_experiment.py`, `routers/ml.py`)
   ├── Neo4j Provenance Graph (`neo4j_loader.py`) ──► Neo4j AuraDB
   ├── Evidence-Based Trust Engine (`trust_assessment.py`)
   ├── Dependency Impact Analysis (`impact_analysis.py` — BFS / NetworkX)
   └── PDF & JSON Manifest Generator (`report_generator.py`, `routers/reports.py`)
```

---

## 6. Dataset Ingestion, Security & SHA-256 Integrity Verification

### Universal Data Provenance Analyzer (`universal_analyzer.py`)
Supports three input methods plus one-click UCI Benchmark import (`hour.csv` / `day.csv`), accepting `.csv`, `.json`, `.jsonl`, `.txt`, and `.zip` up to 25 MB:
- **Method A (Local File Upload):** Hashes uploaded bytes with SHA-256 and classifies as `SOURCE_NOT_PROVIDED` (if no origin metadata) or `SOURCE_UNVERIFIED` (if metadata is only user-declared).
- **Method B (Online Dataset URL):** Safely fetches remote content via `security_utils.safe_fetch_url`, parses ZIP archives if needed, and records independent HTTP retrieval metadata.
- **Method C (File Upload + Original Source URL):** Downloads the declared source independently, computes both hashes, and emits `HASH_MATCH`, `HASH_MISMATCH`, or `SOURCE_UNAVAILABLE`.

### Security Controls (`security_utils.py`)
- **SSRF Prevention:** `validate_public_url` restricts schemes to `http`/`https`, rejects embedded URL credentials, resolves DNS records, and blocks loopback (`127.0.0.0/8`, `::1`), private networks (`10/8`, `172.16/12`, `192.168/16`), link-local / cloud metadata (`169.254.169.254`, `metadata.google.internal`), and multicast/reserved IPs.
- **Redirect & Archive Hardening:** Every HTTP redirect target is re-validated before following (`max_redirects=5`). ZIP extraction checks against path traversal (`..`, absolute paths, Windows drive letters), file count caps (`100`), and uncompressed size limits (`100 MB`).
- **Cryptographic Scope Accuracy:** ProofMesh explicitly documents that a matching SHA-256 establishes **byte-for-byte equality against the compared reference**, *not* cryptographic publisher identity unless accompanied by a trusted digital signature.

---

## 7. Neo4j Graph Model & PostgreSQL Persistence

### Neo4j Provenance Graph (`neo4j_loader.py`)
- **Dataset Cryptographic Lifecycle:** `(:DataSource) <-[:PROVIDED_BY]- (:Dataset) -[:HAS_FILE]-> (:DatasetFile) -[:HAS_HASH]-> (:SHA256Hash) -[:VERIFIED_BY]-> (:VerificationEvent)`
- **AI Agent Execution Lineage:** `(:Dataset) -[:USED_IN_WORKFLOW]-> (:Workflow) -[:INVOKED_TOOL]-> (:Tool) -[:CAPTURED_EVIDENCE]-> (:Evidence) -[:SUPPORTED_DECISION]-> (:Decision)`
- **Optional ML Provenance:** `(:Dataset) -[:TRAINED_MODEL_IN]-> (:TrainingRun) -[:PRODUCED_VERSION]-> (:ModelVersion) -[:GENERATED_PREDICTION]-> (:Prediction)`

### PostgreSQL Tables (`auth/models.py` + Alembic)
Alongside existing `users`, `workflows`, `reports`, `uploads`, `revoked_tokens`, and `password_reset_tokens` tables, four normalized tables persist dataset provenance cleanly:
- `dataset_records`: Schema dimensions, source URL, declared vs observed JSON metadata, SHA-256 digests, verification status, compromise flag, user ownership FK.
- `verification_events`: Immutable log of verification checks (`INITIAL_ANALYSIS`, `UCI_BENCHMARK_IMPORT`, `TAMPER_EXPERIMENT_MISMATCH`, `CONTROLLED_INTEGRITY_FLAG`).
- `ml_training_runs`: Dataset hash binding, feature/leakage columns, hyperparameters, MAE/RMSE/R², artifact path.
- `impact_analysis_records`: Saved root node traversals and affected decisions.

---

## 8. Trust Assessment & Dependency-Based Impact Analysis

### Evidence-Based Trust Assessment (`trust_assessment.py`)
For system provenance chains: $T = 0.40 S + 0.30 P + 0.30 I$ (capped at `59` on hash-chain failure).
For datasets (`assess_dataset_trust`):
$$T_{\text{dataset}} = 0.30 \cdot \text{Integrity} + 0.20 \cdot \text{SourceID} + 0.15 \cdot \text{Publisher} + 0.10 \cdot \text{Version} + 0.15 \cdot \text{Completeness} + 0.10 \cdot \text{Evidence}$$
- Distinguishes six explicit flags: `source_identified`, `source_declared`, `source_independently_observed`, `content_hash_matched`, `content_hash_mismatched`, and `source_authenticity_unknown`.
- On `HASH_MISMATCH`, `confidence_index` is capped at `35.0` (`Low (Integrity Compromised)`) and all dependent workflows are marked `FLAGGED_FOR_REVIEW`.

### Dependency-Based Impact Analysis (`impact_analysis.py`)
Runs Breadth-First Search (BFS) over outgoing provenance graph edges starting from `Dataset`, `DataSource`, `Agent`, `Tool`, `TrainingRun`, or `Decision`. When a root `Dataset` is marked `HASH_MISMATCH`, downstream `Decision` nodes receive status `INTEGRITY_REVIEW_REQUIRED` with the honest advisory that their supporting data integrity requires review (never claiming the decision itself is automatically factually false).

---

## 9. Experimental Setup & Measured Results (`docs/EXPERIMENT_RESULTS.json`)

All six academic experiments were executed against live integrations (`scripts/run_academic_experiments.py`):

| Experiment | Input / Action | Actual Measured Result |
|---|---|---|
| **Exp 1: Official UCI Import (`hour.csv`)** | Downloaded live from UCI (`archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip`) | `1,156,736` bytes, `17,379` rows × `17` cols, SHA-256 `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f`, Status: `HASH_MATCH`, Neo4j registered: `true` |
| **Exp 1b: Comparison (`day.csv`)** | Extracted from same official UCI ZIP | `57,569` bytes, `731` rows × `16` cols, SHA-256 `a6bcf826782d3c0fbfdcbeead17cd0884185a0dafe8ff10cd48a874ee7ba18be`, Status: `HASH_MATCH` |
| **Exp 2: Modified Dataset Copy** | Altered `hour.csv` row `0`, col `cnt` (`16` → `516`) in an isolated copy | Modified SHA-256 `cc1c25a513578c6f3d5e26f3e64223524269776eb2da04cd59b1d183da76517a`, Status: `HASH_MISMATCH`, `is_integrity_compromised: true` (original unmodified) |
| **Exp 3: Missing Source Upload** | Uploaded `unattributed_hour_copy.csv` with no URL or declared origin | Same SHA-256 `e03de4ee...`, Status: `SOURCE_NOT_PROVIDED` (hash recorded; origin unknown) |
| **Exp 4: Dataset-Aware AI Agent** | Executed Gemini (`gemini-3.5-flash-lite`) bound to `ds_1e501742c349` via `dataset_analysis_tool` | Workflow `wf_20001663e374` completed in `6.01s`, `9` provenance events captured, Neo4j `connected`. Computed stats: `3,292,679` total rentals (`registered: 2,672,662 [81.17%]`, `casual: 620,017 [18.83%]`), highest season `Season 3 (Fall)` (`1,061,129`), peak hour `17` (avg `461.45`), temp Pearson $r = 0.4048$ |
| **Exp 5: Impact Analysis** | Flagged `ds_1e501742c349` as `HASH_MISMATCH` and traversed dependencies | Visited `4` nodes, flagged `1` dependent decision (`decision_wf_20001663e374` → `INTEGRITY_REVIEW_REQUIRED`), Trust Index dropped to `35.0` (`Low (Integrity Compromised)`) |
| **Exp 6: Reproducible Random Forest** | Trained `RandomForestRegressor` (`n_estimators=80`, `max_depth=14`, `random_state=42`) dropping leakage cols (`casual`, `registered`, `instant`, `dteday`, `cnt`) | `13,903` train / `3,476` test rows bound to `e03de4ee...`; Test `MAE = 25.5608`, `RMSE = 42.8544`, $R^2 = 0.942$, registered in Neo4j (`mlrun_1f5e76df57cd`) |

---

## 10. Test Case Summary Table

| Test ID | Area Verified | Expected Outcome | Status |
|---|---|---|---|
| `TC-01` | SSRF URL Validation | Block `localhost`, `127.0.0.1`, `169.254.169.254`, `metadata.google.internal`, `10.x`, `file://`, `ftp://` | Verified in `test_ssrf_blocks_private_loopback_and_metadata_urls` |
| `TC-02` | ZIP Traversal Protection | Reject archive entries containing `..` or absolute paths | Verified in `test_safe_zip_rejects_path_traversal` |
| `TC-03` | Analyzer Status Taxonomy | Distinguish `SOURCE_NOT_PROVIDED`, `SOURCE_UNVERIFIED`, `HASH_MATCH`, and `HASH_MISMATCH` | Verified in `test_universal_analyzer_statuses_and_tamper_detection` |
| `TC-04` | Pandas Tool & Deterministic RF | Exact rental sums, leakage cols excluded, identical MAE/R² across `random_state=42` runs | Verified in `test_controlled_pandas_and_reproducible_random_forest` |
| `TC-05` | Full Pipeline + PDF/JSON Manifest | Upload → Agent Run → ML Run → Flag Mismatch → Trust Drop → Impact Review → Valid `%PDF` & JSON download | Verified in `test_end_to_end_dataset_workflow_impact_and_manifest` |
| `TC-06` | Evidence Distinction Flags | Explicitly distinguish matched hash vs independent source observation | Verified in `test_trust_distinction_flags` |

---

## 11. Limitations & Future Scope

### Limitations
1. **Hash Scope vs. Publisher Identity:** SHA-256 verification proves byte-for-byte equivalence with a reference source or baseline; it does not establish cryptographic publisher identity without asymmetric PKI/GPG signatures.
2. **Local Storage Vulnerability Boundary:** While PostgreSQL, Neo4j, and JSON hash chains detect post-hoc edits, an attacker with full write privileges to all storage layers simultaneously could rewrite both data and metadata unless anchored to an external immutable timestamping service.
3. **Rule-Based Trust Weights:** Trust indices are transparent heuristic indicators of provenance completeness and verification evidence, not statistical probabilities of semantic factual truth.
4. **Ephemeral Container Filesystems:** On Render's stateless disk, uploaded dataset CSV binaries stored in `uploads_storage/` reset on container restart unless backed by persistent object storage (S3/R2), though PostgreSQL metadata, SHA-256 hashes, and Neo4j graph lineage persist.

### Future Scope
- External object storage (`S3`/`Cloudflare R2`) for dataset binary durability across container restarts.
- Cryptographic digital signatures (Sigstore / GPG / Ed25519) verifying publisher identity in addition to SHA-256 file hashes.
- Streaming ingestion & chunked hashing for multi-gigabyte datasets.

---

## 12. Viva Preparation & Step-by-Step Demonstration Sequence

### Live 5-Minute Demonstration Sequence
1. **Dashboard Overview:** Confirm `FastAPI Operational`, PostgreSQL connected, Neo4j AuraDB connected.
2. **Provenance Analyzer:** Click **Import UCI hour.csv** → show `17,379 × 17` schema, DOI `10.24432/C5W894`, `CC BY 4.0`, computed SHA-256, and Declared vs. Observed Evidence.
3. **Tampering Demo:** Click **Run Tampering Demo** → show modified copy (`cnt` altered), new SHA-256, and `HASH_MISMATCH`.
4. **Dataset-Aware AI Agent:** Open **AI Workflow & ML**, keep verified `hour.csv` selected, run *"Bike Demand & Seasons"* → inspect `DATASET_USED`, `dataset_analysis_tool` evidence (`3,292,679` rentals, Fall highest), and Gemini's grounded answer.
5. **Optional ML Provenance:** Click **Train RandomForestRegressor** → show dataset hash binding, dropped leakage columns (`casual`, `registered`), MAE/RMSE/$R^2$, and live sample inference.
6. **Provenance Explorer (Neo4j):** Show `DataSource → Dataset → DatasetFile → SHA256Hash → VerificationEvent` and `Dataset → Workflow → Tool → Evidence → Decision`.
7. **Impact Analysis & Trust:** Simulate integrity failure on the dataset or select tampered dataset → show Trust Index drop (`35/100`) and BFS traversal flagging the dependent workflow decision as `INTEGRITY_REVIEW_REQUIRED`.
8. **Reports:** Open **Reports**, generate **PDF + JSON Provenance Manifest**, and download the formatted `.pdf`.

### Key Viva Questions & Concise Answers
- **Q: Does ProofMesh prove a dataset is factually true?**
  *No. SHA-256 proves byte-for-byte equality against a reference, and provenance logs prove what the agent used and computed. Factual truthfulness requires domain validation.*
- **Q: Is ProofMesh an AI model that needs training?**
  *No. ProofMesh is a provenance and trust framework. The Gemini agent uses pre-trained inference via LangChain + controlled Pandas tools, while the Random Forest Regressor is an optional experiment showing ML training provenance.*
- **Q: How do you prevent target leakage in the Bike Sharing ML experiment?**
  *Because `cnt = casual + registered`, both `casual` and `registered` (along with `instant` and `dteday`) are explicitly excluded from `X` before `train_test_split`.*
- **Q: What happens when a dataset's hash mismatches?**
  *ProofMesh marks `HASH_MISMATCH`, drops confidence index to `Low (Integrity Compromised)`, logs a `VerificationEvent`, and uses BFS Impact Analysis to flag downstream decisions as `INTEGRITY_REVIEW_REQUIRED` rather than silently trusting them.*
