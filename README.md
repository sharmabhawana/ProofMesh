# ProofMesh: Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19.3-61DAFB.svg?style=flat&logo=react)](https://react.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg?style=flat&logo=postgresql)](https://www.postgresql.org)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.x-008CC1.svg?style=flat&logo=neo4j)](https://neo4j.com)
[![Cryptography](https://img.shields.io/badge/Integrity-SHA--256-green.svg)](https://en.wikipedia.org/wiki/SHA-2)

**ProofMesh** provides observable provenance collection, universal data-source traceability, Neo4j dependency modeling, SHA-256 hash-chain tamper detection, BFS impact analysis, and explainable trust assessment for autonomous AI agents.

**Academic Identity:**  
- **Student:** Bhawana Sharma (Roll No: `2023A1R076`)  
- **Degree:** B.Tech Computer Science and Engineering (2023–2027), Course `COM-711`  
- **Institution:** Model Institute of Engineering and Technology (Autonomous), Jammu  
- **Supervisor:** Dr. Naveed Jeelani Khan

---

## 1. System Architecture

```mermaid
flowchart TD
    subgraph Frontend["React 19 Dashboard (Vite)"]
        UI_Overview["Dashboard (Overview & KPIs)"]
        UI_Sources["Data Sources (Provenance Analyzer & Explorer)"]
        UI_Workflow["AI Workflows (Runner, History & Agent Logs)"]
        UI_Explorer["Provenance Explorer (Interactive Topology)"]
        UI_Integrity["Integrity & Trust (SHA-256 Chain & T = 0.40S + 0.30P + 0.30I)"]
        UI_Impact["Impact Analysis (BFS Downstream Tracing)"]
        UI_Reports["Reports (JSON & PDF Manifest Exports)"]
    end

    subgraph API["FastAPI Backend (Python 3.13)"]
        AuthRouter["auth_routes: JWT, RBAC & Password Reset"]
        WorkflowRouter["workflows: LangChain + Gemini Runner & Rollback"]
        UploadRouter["uploads: Universal Ingestion & SHA-256 Fingerprinting"]
        ReportRouter["reports: Safe JSON Exporters"]
        DatasetRouter["datasets: Synthetic Generator & Benchmarks"]
    end

    subgraph Core["ProofMesh Provenance & Trust Engines"]
        AgentWorkflow["LangChain Agent (Google Gemini + knowledge_lookup)"]
        ProvLogger["ProvenanceLogger: 8 Observable Event Types"]
        HashChain["provenance_integrity: SHA-256 Chained Digests"]
        SourceTrace["source_traceability: 10-Platform Universal Connectors"]
        TrustEngine["trust_assessment: T = 0.40S + 0.30P + 0.30I"]
        ImpactEngine["impact_analysis: BFS Dependency Traversal"]
    end

    subgraph Storage["Persistence & Ledgers"]
        PG["PostgreSQL (SQLite dev fallback): Users, Workflows, Uploads, Reports"]
        Neo4j[("Neo4j Property Graph: Lineage & Causal Edges")]
        LedgerLogs["provenance_logs.json: Recorded Event Ledger"]
        LedgerChain["provenance_integrity_chain.json: SHA-256 Hash Chain"]
    end

    Frontend <-->|REST + JWT Bearer| API
    WorkflowRouter --> AgentWorkflow
    AgentWorkflow --> ProvLogger
    ProvLogger --> LedgerLogs
    ProvLogger --> HashChain
    HashChain --> LedgerChain
    UploadRouter --> SourceTrace
    SourceTrace --> Neo4j
    ProvLogger --> Neo4j
    API --> PG
    TrustEngine --> LedgerLogs
    TrustEngine --> LedgerChain
    ImpactEngine --> Neo4j
```

---

## 2. Core Functional Capabilities

### A. Observable AI-Agent Provenance (`agent_workflow.py`, `provenance_logger.py`, `routers/workflows.py`)
- Executes controlled LangChain workflows integrated with Google Gemini (`gemini-3.5-flash-lite`, `gemini-3.8-flash` with adaptive `thinking_level`).
- Captures **8 observable event types** linked by `workflow_id`, `event_id`, and UTC timestamps (without fabricating hidden chain-of-thought):
  `MODEL_DETAILS` → `LLM_CALL_START` → `TOOL_START` → `TOOL_END` → `EVIDENCE_CAPTURED` → `LLM_CALL_END` → `INTERMEDIATE_DECISION` → `DECISION`.
- **Ledger Rollback Protection:** Pre-execution snapshots restore `provenance_logs.json` if an external API/DNS failure occurs so failed calls never corrupt the hash chain or fabricate a decision.
- **Credential Redaction:** Database connection passwords inside serialized inputs/outputs are redacted before storage.

### B. Universal Data Source Provenance (`source_traceability.py`, `routers/uploads.py`, `UploadCenter.jsx`)
- Tracks datasets across **10 source types**:
  `GITHUB`, `HUGGINGFACE`, `KAGGLE`, `GOOGLE_DRIVE`, `DROPBOX`, `WEBSITE`, `REST_API`, `DATABASE`, `LOCAL_UPLOAD`, `UNKNOWN`.
- Strictly separates **Source Attribution** from **Content Verification** using 7 distinct statuses:
  - `CONTENT MATCHED` / `SOURCE MATCHED`: Exact SHA-256 byte match against independently retrieved remote content.
  - `CONTENT MISMATCH`: Remote bytes retrieved, but SHA-256 differs from uploaded file.
  - `SOURCE VERIFIED`: Source identity/metadata verified via connector or derivation lineage.
  - `SOURCE DECLARED`: User/agent supplied attribution recorded when direct byte matching is unavailable.
  - `SOURCE NOT ACCESSIBLE`: Remote endpoint unreachable (404, auth barrier, timeout).
  - `SOURCE UNKNOWN`: Local upload with no external origin declared.
  - `VERIFICATION NOT SUPPORTED`: Platform/protocol does not support automated byte verification.
- Supports upload-to-upload fingerprint comparison (`IDENTICAL`, `MODIFIED`, `DIFFERENT_FILES`) and derived dataset lineage (`TRANSFORMED_FROM` / `COMBINED_FROM`).

### C. Neo4j Provenance Graph (`neo4j_loader.py`, `main.py`)
- Persists `UserRequest`, `Workflow`, `Agent`, `Model`, `Dataset`, `DataSource`, `Tool`, `Evidence`, `ProvenanceEvent`, and `Decision` nodes via parameterized Cypher `MERGE` queries with uniqueness constraints and strict `user_id` isolation.
- Reports honest synchronization state: when Neo4j is offline or a user's workspace records exist only locally in PostgreSQL/SQLite, `/api/workflow-graph` sets `neo4j_synced=False` (`source="local_storage_offline"` or `"provenance_ledger_local"`) rather than misreporting local data as Neo4j-synced.

### D. SHA-256 Hash-Chain Verification & Isolated Tampering Demo (`provenance_integrity.py`)
- Canonical JSON serialization + SHA-256 sequential linkage: `H(i) = SHA256(sequence || prev_hash || canonical_event)`.
- Includes `POST /api/integrity/simulate-tamper` and UI button **Run Isolated Tampering Demo** in `IntegrityCenter.jsx`, mutating an isolated in-memory copy while leaving production logs untouched.
- **Boundary:** SHA-256 hashing guarantees log immutability relative to the saved chain; it is **not** encryption and does not independently establish factual truth.

### E. BFS Impact Analysis & Explainable Trust Assessment (`impact_analysis.py`, `trust_assessment.py`)
- Directed Breadth-First Search (BFS) traces downstream paths from any `DataSource`, `Agent`, `Tool`, or `Decision` to flag potentially impacted decisions.
- Weighted Trust Formula: **`T = 0.40S + 0.30P + 0.30I`** combining Source Reliability (`S`), Provenance Completeness (`P`), and Integrity Verification (`I`), with a strict security cap (`T <= 59`, `Low`) if integrity fails. Outputs explicit `deduction_reasons` and `limitations`.

---

## 3. Project Structure

```text
ProofMesh/
├── main.py                              # FastAPI application entrypoint & core endpoints
├── agent_workflow.py                    # LangChain + Gemini ReAct/tool workflow
├── provenance_logger.py                 # LangChain BaseCallbackHandler for 8 event types
├── provenance_integrity.py              # SHA-256 hash chain & isolated tampering simulator
├── neo4j_loader.py                      # Parameterized Neo4j PROV-O graph loader
├── impact_analysis.py                   # BFS downstream dependency impact analyzer
├── trust_assessment.py                  # Explainable weighted trust engine (0.40S+0.30P+0.30I)
├── source_traceability.py               # 10-platform universal source provenance connectors
├── requirements.txt                     # Python dependencies
├── Dockerfile                           # Backend container image
├── docker-compose.yml                   # Backend + Frontend Docker orchestration
├── alembic.ini                          # SQLAlchemy Alembic migration configuration
├── .env.example                         # Environment variable template (no secrets)
├── auth/                                # SQLAlchemy models, PostgreSQL/SQLite session, JWT RBAC, Resend email
├── routers/                             # FastAPI routers (workflows, uploads, reports, datasets)
├── datasets_engine/                     # 10-profile synthetic generator, validator, benchmarks
├── alembic/                             # Database schema migrations
├── frontend/                            # React 19 + Vite + @xyflow/react + Recharts dashboard
├── tests/                               # Organized pytest & integration verification suites
├── scripts/                             # Demo runner, benchmarks, Gemini evaluator, packager
├── docs/                                # Focused architecture, demo, module, limitations docs
├── provenance_logs.json                 # Active recorded provenance event ledger
├── provenance_integrity_chain.json      # Active SHA-256 integrity hash chain
├── FINAL_PROJECT_COMPLETION_REPORT.md   # Single consolidated verification & cleanup report
├── FINAL_PROJECT_REPORT_OUTLINE.md      # Academic thesis structure outline
├── FINAL_PRESENTATION_SLIDES_OUTLINE.md # Viva / PPT slide blueprint
└── WEEK_2_TO_12_PROGRESS_REPORT.md      # Week-wise academic progress record
```

---

## 4. Local Setup & Startup

### Backend (FastAPI)
```powershell
cd "c:\Users\BHAWANA SHARMA\OneDrive\Desktop\ProofMesh"
.\.venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (React + Vite)
```powershell
cd "c:\Users\BHAWANA SHARMA\OneDrive\Desktop\ProofMesh\frontend"
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser. API documentation is served at **`http://127.0.0.1:8000/docs`**.

---

## 5. Automated Testing

```powershell
# Complete backend test suite (unit, security, isolation, integrity, trust, impact)
.\.venv\Scripts\python.exe -m pytest tests/ -v

# Frontend lint & production bundle check
npm --prefix frontend run lint
npm --prefix frontend run build

# End-to-end responsive browser suite (Playwright, 6 viewports)
.\.venv\Scripts\python.exe -u scripts\verify_responsive_ui.py
```

---

## 6. Academic Demonstration Procedure & Known Limitations

1. Start the FastAPI backend (`uvicorn main:app --host 127.0.0.1 --port 8000`) and React frontend (`npm --prefix frontend run dev`).
2. Register or sign in on `http://localhost:5173` (verifying an isolated empty workspace for new users).
3. Open **Data Sources** to upload a CSV/JSON dataset and generate its SHA-256 fingerprint and metadata profile.
4. Open **AI Workflows**, execute a workflow task with Gemini + LangChain, and inspect the 8 captured provenance events.
5. Open **Provenance Explorer** to inspect the `Agent`, `Tool`, `DataSource`, `Evidence`, `Workflow`, and `Decision` topology and synchronization badge.
6. Open **Integrity & Trust** to verify the SHA-256 hash chain, run the **Isolated Tampering Demo**, and review the `T = 0.40S + 0.30P + 0.30I` breakdown.
7. Open **Impact Analysis** to run BFS dependency traversal from a compromised/unreliable source, then export verifiable JSON/PDF manifests in **Reports**.

**Known Limitations:**
- ProofMesh records observable LangChain/Gemini events and tool outputs; it does not expose private LLM chain-of-thought or verify factual truth outside cryptographic hash checks.
- A SHA-256 match proves byte-for-byte equality against a reference snapshot, not independent cryptographic publisher identity.
- Weighted Trust (`T = 0.40S + 0.30P + 0.30I`) is a deterministic provenance heuristic rather than a statistical probability of accuracy.
- Live external checks (Google Gemini API, Neo4j AuraDB, PostgreSQL, Resend SMTP/API, live Google OAuth token verification) require active credentials and outbound network connectivity.

---

## 7. Deployment Guide (Render + Vercel + Managed DBs)

1. **PostgreSQL (Render / Supabase):** Provision a managed PostgreSQL database and copy the connection URI into `DATABASE_URL`.
2. **Neo4j AuraDB:** Create an AuraDB instance and configure `NEO4J_URI` (`neo4j+s://...`), `NEO4J_USER`, `NEO4J_PASSWORD`, and `NEO4J_DATABASE=neo4j`.
3. **Google OAuth 2.0, Account Security & Owner Admin RBAC:** Configure an OAuth 2.0 Web Client ID in Google Cloud Console (adding `https://proofmesh-frontend.onrender.com` and `http://localhost:5173` to Authorized JavaScript origins), set `GOOGLE_OAUTH_CLIENT_ID` on the backend (`VITE_GOOGLE_CLIENT_ID` optional on frontend), and set `ADMIN_EMAIL=<owner-email>` so only the verified project owner accesses Admin endpoints. Google Sign-In uses explicit account selection (`select_account`), binds accounts by immutable Google `sub`, supports Google-only accounts without requiring passwords, and exposes Settings -> Account Security (`/api/auth/me/set-password`, `/api/auth/me/change-password`, `/api/auth/me/link-google`, `/api/auth/me/unlink-google`, `/api/auth/logout-all`) while preventing removal of the sole active login method.
4. **Backend on Render:** Deploy root directory using `Dockerfile` (or Build: `pip install -r requirements.txt`, Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`). Set `ENVIRONMENT=production`, `DATABASE_URL`, `JWT_SECRET_KEY` (32+ chars), `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `NEO4J_*`, `ADMIN_EMAIL`, `PROOFMESH_STORAGE_DIR`, `CORS_ORIGINS`, `CORS_ORIGIN_REGEX`, and `FRONTEND_URL`. Verify `/health` returns `200 OK`.
5. **Frontend on Render / Vercel:** Set Root Directory to `frontend`, Build Command `npm install && npm run build`, Output Directory `dist`, and environment variable `VITE_API_BASE_URL=<your-render-backend-url>`.

> **Persistence & Recovery Note:** User accounts, dataset metadata, SHA-256 hashes, workflows, ML runs, and reports persist in PostgreSQL and Neo4j AuraDB. For durable binary file storage across container restarts, mount a Render Persistent Disk and set `PROOFMESH_STORAGE_DIR=/var/data/proofmesh` (or mount at `/app/uploads_storage`). When running on an ephemeral container disk, ProofMesh explicitly flags missing files (`file_available: false`, HTTP `409 Conflict`) and lets users re-upload and verify matching SHA-256 digests cleanly without silent fallback.

---

## 8. License & Academic Submission

Final Year B.Tech CSE Minor/Capstone Project (`COM-711`), MIET (Autonomous), Jammu.
