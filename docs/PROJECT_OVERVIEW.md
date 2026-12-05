# ProofMesh: Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents

**Academic Project Overview & Executive Summary**  
*Final Year B.Tech Computer Science & Engineering*

---

## 1. Project Identity & Abstract

| Attribute | Details |
| :--- | :--- |
| **Project Title** | ProofMesh: Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents |
| **Domain** | Autonomous AI Systems, Cybersecurity, Distributed Ledger & Graph Provenance |
| **Core Architecture** | Multi-Agent ReAct Orchestration + Neo4j Causal Graph + SHA-256 Hash Chain + Rule-Based Trust Engine |
| **Frontend Platform** | React 18, Vite, React Flow, Lucide Icons |
| **Backend Platform** | FastAPI, Python 3.13, Pydantic, SQLAlchemy, LangChain, Google Gemini API |
| **Databases** | Neo4j (Graph Provenance), PostgreSQL / SQLite (System Ledger & Users) |

### Abstract
Autonomous AI agents are increasingly entrusted with complex, multi-step tasks across finance, healthcare, software development, and infrastructure management. However, autonomous agents suffer from a critical "black box" vulnerability: downstream decision-makers cannot cryptographically verify whether an agent's intermediate actions, external tool invocations, and retrieved evidence have been tampered with, hallucinated, or retroactively altered.

**ProofMesh** solves this challenge by introducing an end-to-end framework combining:
1. **Observable Agent Event Traceability:** Intercepting real execution events (Agent Invocation, Tool Execution, Model Calls, Downstream Decisions) without fabricating unobservable hidden states.
2. **Dataset Origin & Source Traceability:** Cryptographically fingerprinting raw datasets (SHA-256), retrieving public GitHub provenance metadata, comparing version diffs, and establishing initial `(:DataSource)` nodes in the provenance graph.
3. **Cryptographic Integrity & Tamper-Evident Hash Chains:** Chaining every event via SHA-256 digests ($H_i = \text{SHA256}(H_{i-1} \parallel \text{Event}_i)$) to guarantee retroactive tamper detection with an isolated zero-impact simulation mode.
4. **Causal Provenance Graph:** Storing execution lineage in Neo4j to enable graph traversal, backward lineage tracking, and dependency-aware impact analysis.
5. **Explainable Rule-Based Trust Scoring:** Evaluating composite agent trustworthiness using an audited formula ($T = 0.40S + 0.30P + 0.30I$) with a hard security cap ($T \le 59$, Low Category) whenever tampering is detected.

---

## 2. Problem Statement & Motivation

Traditional AI monitoring tools (e.g., standard log files or application APMs) suffer from three fundamental deficiencies:
1. **Mutable Logs:** Log files stored in plain text or standard databases can be altered or deleted by malicious actors or malfunctioning agents without leaving an audit trail.
2. **Lack of Causal Lineage:** Flat logging obscures the causal relationship between which data source influenced which agent tool invocation and produced which downstream business decision.
3. **Subjective or Opaque Trust:** Conventional trust metrics rely on subjective human ratings or unexplainable black-box confidence scores.

ProofMesh directly addresses these vulnerabilities by establishing mathematical, cryptographic certainty over every agent action.

---

## 3. Core Contributions

- **Dual-Phase Cryptographic Protection:** Distinguishes immutable ingestion snapshot hashing from live hash-chain linkage, ensuring external datasets and autonomous runtime events are both mathematically verified.
- **Explainable Trust Metric:** $T = 0.40S + 0.30P + 0.30I$ decomposing trust into Source Quality ($S$), Provenance Completeness ($P$), and Cryptographic Integrity ($I$).
- **Graph-Based Impact Traversal:** Given a compromised tool or contaminated dataset, ProofMesh runs a breadth-first search (BFS) through Neo4j to instantly isolate all compromised downstream decisions.
- **Controlled Benchmark Engine:** Synthesizes 10 reproducible evaluation scenarios across 100 to 10,000 events to evaluate scalability, latency, and tamper detection without incurring live LLM costs.
