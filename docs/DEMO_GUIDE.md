# ProofMesh: Academic Viva Voce Demonstration Guide

This guide provides step-by-step instructions for demonstrating the ProofMesh system to project evaluators and external examiners.

---

## Pre-Demonstration Setup

1. **Verify Backend Status:**
   ```bash
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Verify Frontend Status:**
   ```bash
   cd frontend
   npm run dev
   ```
3. Open browser at `http://localhost:5173`.
4. Log in with existing credentials.

---

## Demonstration 1: Executive Overview & Real-Time KPIs
- **Objective:** Demonstrate live observability and explainable metrics.
- **Steps:**
  1. Navigate to **Overview**.
  2. Point to the **Overall Trust Score** ($T = 0.40S + 0.30P + 0.30I$) and explain the three weighted components: Source Quality, Completeness, Integrity.
  3. Show the **SHA-256 Integrity status** (Verified).
  4. Show the **API Connected & Synced** badge.
  5. Click on **Workflow Graph Nodes** to demonstrate dynamic count reflecting the Neo4j database.

---

## Demonstration 2: Dataset Origin & Source Traceability (New Core Module)
- **Objective:** Show how external datasets are tracked to their GitHub origin, fingerprinted with SHA-256, and linked into the graph.
- **Steps:**
  1. Navigate to **Upload Center**.
  2. Select an input dataset (e.g. JSON or CSV).
  3. Enter GitHub Repository URL: `https://github.com/sharmabhawana/ProofMesh`.
  4. Enter Version: `v1.0.0`.
  5. Click **Upload & Register Origin**.
  6. Observe success alert: displays the computed SHA-256 dataset fingerprint and the verified `VERIFIED_GITHUB` badge.
  7. Click **Inspect** on the uploaded record:
     - Show the **Dataset Origin & Source Traceability** card: Platform (GitHub), Owner, License, Version, and SHA-256 Fingerprint.
     - Click **Register to Neo4j Graph**: confirms `(:DataSource)` node creation.

---

## Demonstration 3: Fingerprint Version Comparison
- **Objective:** Prove cryptographic detection of dataset modification across versions.
- **Steps:**
  1. In **Upload Center**, click the **Fingerprint Version Comparison** tab.
  2. Select **Upload A** (e.g. base dataset) and **Upload B** (e.g. updated version).
  3. Click **Compare SHA-256 Fingerprints**.
  4. Explain the output:
     - If digests match: `IDENTICAL` (same byte content verified).
     - If digests differ: `MODIFIED` or `DIFFERENT_FILES`, displaying both SHA-256 digests and pinpointing that records were changed.

---

## Demonstration 4: Live AI Agent Workflow Execution & Rollback Protection
- **Objective:** Demonstrate real multi-step autonomous agent execution with LangChain and Google Gemini.
- **Steps:**
  1. Navigate to **Run Workflow**.
  2. Select model (e.g., `gemini-3.8-flash` or `gemini-3.5-flash-lite`).
  3. Enter a task description: e.g., *"Analyze market volatility risk for portfolio Q4 and synthesize audit recommendation"*.
  4. Click **Execute Autonomous Workflow**.
  5. Explain the event stream as events appear:
     - `AGENT_INVOCATION`: Agent initializes with prompt.
     - `TOOL_EXECUTION`: Tool queried.
     - `MODEL_CALL`: LLM response generated.
     - `DECISION_MADE`: Recommendation synthesized.
  6. Point out that transaction snapshotting protects the ledger against network interruption.

---

## Demonstration 5: Interactive Provenance Graph & Lineage Traversal
- **Objective:** Inspect the causal lineage: `DataSource -> Agent -> Tool -> Decision`.
- **Steps:**
  1. Navigate to **Workflow Explorer**.
  2. View the full graph.
  3. Click on a `(:DataSource)` node: view origin repository, fingerprint, and license in details panel.
  4. Click on an `(:Agent)` node: view model name and role.
  5. Click on a `(:Decision)` node: view output recommendation and influencing sources.

---

## Demonstration 6: Cryptographic Tamper Detection & Security Cap
- **Objective:** Prove mathematical tamper detection and dynamic trust score penalty.
- **Steps:**
  1. Navigate to **Integrity Center**.
  2. Show the unbroken hash chain: all blocks green, verification status `PASS`.
  3. Click **Simulate Tampering** (Isolated Zero-Impact Demo Mode).
  4. The system simulates an alteration in event payload at block index $k$.
  5. Click **Verify Hash Chain**:
     - System flags **TAMPERING DETECTED**.
     - Pinpoints exact altered block and mismatched digest.
  6. Navigate to **Trust Score**:
     - Point out that the Integrity score $I$ dropped to 0.
     - Show that the overall Trust Score is capped at $\le 59$ (Low Category), proving that tampered agents cannot achieve high trust ratings.
  7. Click **Reset Simulation** to return to pristine verified state.

---

## Demonstration 7: Downloadable Audit Reports
- **Objective:** Demonstrate regulatory compliance and export capability.
- **Steps:**
  1. Navigate to **Reports**.
  2. Locate the latest run report or upload validation report.
  3. Click **Download Report** (JSON / Markdown).
  4. Open the downloaded file to show complete provenance metadata, cryptographic digests, and evaluator audit summaries.
