# ProofMesh: Limitations, Threat Model & Future Scope

Technical reflection on the engineering boundaries, assumptions, and future enhancements of ProofMesh.

---

## 1. Threat Model & Scope of Guarantees

ProofMesh provides rigorous cryptographic guarantees within an explicitly defined threat model:

### What ProofMesh Guarantees:
1. **Tamper Evidence Over Stored Provenance:** Any modification, deletion, reordering, or injection of events in `provenance_logs.json` will break the SHA-256 hash chain and trigger an alert.
2. **Byte-Level Ingestion Integrity:** Ingested datasets and log snapshots are hashed upon arrival; any alteration of the stored file is detected.
3. **Causal Graph Determinism:** Relationships in Neo4j deterministically reflect the recorded agent execution steps.
4. **Explainable Scoring:** The composite trust score is strictly governed by the formula $T = 0.40S + 0.30P + 0.30I$ with dynamic security capping.

### What ProofMesh Does Not Claim (Non-Goals):
1. **Unobservable Internal LLM Reasoning:** ProofMesh tracks *observable events* (prompts, tool calls, model outputs, tool return values). It does not claim access to proprietary internal weights, hidden attention layers, or unreleased chain-of-thought activations inside closed-source LLMs.
2. **Pre-Ingestion Historical Truth:** If a third party uploads a dataset that was tampered with *before* uploading to ProofMesh, ingestion snapshot hashing guarantees that ProofMesh preserved what was uploaded, but cannot magically know the historical reality unless an external cryptographic signature or Git commit reference is supplied.

---

## 2. Technical Limitations

1. **Storage Scaling with Long-Running Agents:**
   - Because every event generates a canonical JSON representation and hash block, workflows with millions of high-frequency tool invocations require ledger sharding or Merkle tree aggregation to maintain sub-second graph traversal times.
2. **Graph Database Overhead:**
   - Writing each agent step synchronously to Neo4j introduces minor latency (10–30 ms per step). While negligible for standard conversational and reasoning agents, batch insertion or asynchronous event streaming is recommended for high-throughput robotics.
3. **External Network Availability for Remote APIs:**
   - When verifying public GitHub repositories or querying external LLMs, intermittent DNS or network outages can occur. ProofMesh mitigates this via transaction rollback and offline fallback, but cannot verify remote repositories when completely disconnected.

---

## 3. Future Scope

1. **Zero-Knowledge Provenance Proofs (zk-SNARKs):**
   - Enabling an agent to prove that it executed a private tool workflow adhering to compliance policies without revealing the confidential input data in the proof.
2. **Decentralized Anchoring:**
   - Periodically anchoring the root hash of the hash chain onto an Ethereum or Polygon smart contract for public non-repudiation.
3. **Multi-Modal Event Ingestion:**
   - Expanding event capture to audio and visual agent perception streams via perceptual hashing (pHash).
