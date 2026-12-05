# ProofMesh: Features & Core Modules

Comprehensive breakdown of each implemented functional module in the ProofMesh system.

---

## Module 1: Dataset Origin & Source Traceability (`source_traceability.py`, `routers/uploads.py`, `UploadCenter.jsx`)

### Capabilities:
- **Repository Metadata Parsing:** Automatically extracts owner, repository name, branch, and relative file path from standard GitHub URLs (`https://github.com/owner/repo`) and raw URLs (`raw.githubusercontent.com`).
- **Resilient API Metadata Retrieval:** Queries GitHub's public REST API for repository full name, description, default branch, license (SPDX identifier), stargazers, and author. Includes automatic offline timeout and fallback to prevent network hangs.
- **Cryptographic Fingerprinting:** Computes standard SHA-256 digests over uploaded file bytes and records file size, version label, and timestamp.
- **Version Comparison Engine:** Compares two distinct uploads or version iterations to output a clear verdict:
  - `IDENTICAL`: Exact SHA-256 match.
  - `MODIFIED`: Same filename or version change with differing cryptographic hashes.
  - `DIFFERENT_FILES`: Distinct non-matching files.
- **Neo4j Graph Registration:** Automatically merges `(:DataSource)` nodes into the Neo4j provenance database and creates `(:DataSource)-[:PROVIDED_INPUT_TO]->(:Agent)` edges.

---

## Module 2: Observable AI Agent Execution & Rollback Protection (`agent_workflow.py`, `routers/workflows.py`)

### Capabilities:
- **Real LangChain Execution:** Intercepts real Gemini model invocations and tool actions.
- **Observable Events Only:** Records genuine agent lifecycle events:
  - `AGENT_INVOCATION`
  - `TOOL_EXECUTION`
  - `MODEL_CALL`
  - `DECISION_MADE`
  - `ERROR_LOG`
- **Model Incompatibility Handling:** Implements dynamic thinking level parameters (`low` for `gemini-3.8-flash`, `minimal` for `gemini-3.5-flash`) via `get_gemini_thinking_kwargs()`.
- **Atomic Ledger Snapshotting & Rollback:** Before invoking external LLMs, captures a transaction snapshot of `provenance_logs.json` and `provenance_integrity_chain.json`. If network resolution fails (`Errno 11001`), the transaction rolls back cleanly, preventing chain corruption and false tampering alerts.

---

## Module 3: Interactive Neo4j Provenance Graph (`neo4j_loader.py`, `routers/workflows.py`, `WorkflowExplorer.jsx`)

### Capabilities:
- **Live Graph Querying:** Reads `(:Agent)`, `(:Tool)`, `(:DataSource)`, and `(:Decision)` nodes directly from Neo4j.
- **Graph Traversal:** Computes connected subgraphs, dependency paths, and in-degree / out-degree relationships.
- **React Flow Visualizer:** Renders an interactive canvas with zooming, panning, node detail inspection, and layout arrangement.

---

## Module 4: Cryptographic Integrity Verification & Safe Tampering Simulation (`integrity_verifier.py`, `main.py`, `IntegrityCenter.jsx`)

### Capabilities:
- **Chain Verification:** Verifies the complete sequence of SHA-256 blocks against raw event payloads.
- **Verification Outcomes:**
  - `PASS`: Genesis and all block hashes match exactly.
  - `FAIL`: Detected tamper at block index $k$, listing the altered field.
  - `MISSING REFERENCE`: Genesis hash or chain file not found.
- **Zero-Impact Tampering Simulation:** Modifies an isolated in-memory or temporary copy of the event ledger during viva demonstrations without corrupting the production database.

---

## Module 5: Breadth-First Impact Analysis (`impact_analysis.py`, `ImpactAnalysis.jsx`)

### Capabilities:
- **Causal Propagation:** Computes all downstream decisions affected by a specific compromised agent, failed tool, or tainted data source using Breadth-First Search (BFS).
- **Unreliable Source Simulation:** Toggles dynamic untrusted source flags to recalculate affected decision counts and blast radiuses in real time.

---

## Module 6: Explainable Trust Assessment (`trust_scoring.py`, `TrustScore.jsx`)

### Capabilities:
- **Audited Formula:**
  $$T = 0.40 \times S + 0.30 \times P + 0.30 \times I$$
  Where:
  - $S \in [0, 100]$: Source Quality (reputation, public verification, license).
  - $P \in [0, 100]$: Provenance Completeness (ratio of verified steps, inputs, outputs, models).
  - $I \in [0, 100]$: Cryptographic Integrity (100 if unbroken hash chain, 0 if tampered).
- **Dynamic Security Cap:** If $I < 100$ (tampering detected), the overall score is strictly capped at $\le 59$ (Low Category), preventing untrusted agents from appearing reliable.

---

## Module 7: Synthetic Dataset & Benchmark Engine (`datasets_engine/`, `routers/datasets.py`)

### Capabilities:
- **10 Scenario Profiles:** Baseline execution, multi-agent collaboration, missing provenance, tool failure, unreliable source, isolated tampering, high volume, cyclic execution, noisy telemetry, and zero evidence.
- **Configurable Scale:** Benchmarks across 100, 1,000, and 10,000 events with reproducible random seeds.
