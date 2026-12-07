import { useState, useEffect } from "react";
import {
  ShieldCheck,
  ArrowRight,
  Menu,
  X,
  Moon,
  Sun,
  FileSearch,
  LockKeyhole,
  GitBranch,
  Network,
  Bot,
  FileText,
  CheckCircle2,
  Database,
  Shield,
  BookOpen,
  Mail,
  ExternalLink,
} from "lucide-react";
import { useTheme } from "../context/useTheme";
import dashboardService from "../services/dashboardService";

const PUBLIC_NAV_LINKS = [
  { id: "home", label: "Home" },
  { id: "features", label: "Features" },
  { id: "how-it-works", label: "How It Works" },
  { id: "docs", label: "Documentation" },
  { id: "about", label: "About" },
];

export default function PublicSite({
  page = "home",
  onNavigatePublic,
  onOpenAuth,
  protectedNotice = null,
}) {
  const { theme, toggleTheme } = useTheme();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [publicOverview, setPublicOverview] = useState(null);
  const [contactSubmitted, setContactSubmitted] = useState(false);
  const [contactForm, setContactForm] = useState({ name: "", email: "", message: "" });

  useEffect(() => {
    let active = true;
    dashboardService
      .getPublicOverview()
      .then((data) => {
        if (active) setPublicOverview(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const go = (targetId) => {
    setMobileMenuOpen(false);
    if (onNavigatePublic) onNavigatePublic(targetId);
  };

  const renderFeaturesSection = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Implemented Platform Capabilities</span>
        <h2>End-to-End Provenance, Integrity &amp; Decision Accountability</h2>
        <p>
          Every capability listed below runs directly against FastAPI, PostgreSQL, Neo4j AuraDB, Google Gemini + LangChain, Pandas, and SHA-256 cryptography.
        </p>
      </div>
      <div className="public-card-grid">
        {[
          {
            icon: FileSearch,
            title: "Universal Data Provenance Analyzer",
            desc: "Ingest CSV, JSON, JSONL, TXT, and ZIP datasets up to 25 MB via upload, SSRF-protected URL, or file-vs-source comparison. Strictly separates user-declared metadata from independently observed cryptographic evidence.",
          },
          {
            icon: LockKeyhole,
            title: "SHA-256 Integrity & Tamper Detection",
            desc: "Computes deterministic SHA-256 digests on file bytes and links agent events into a tamper-evident hash chain. Clearly demonstrates byte-for-byte HASH_MATCH and HASH_MISMATCH states.",
          },
          {
            icon: Bot,
            title: "Dataset-Aware Gemini + Pandas Agent",
            desc: "Grounds Google Gemini reasoning with a deterministic Pandas tool (`dataset_analysis_tool`) and LangChain callbacks so quantitative answers come from verified dataset calculations, not hallucinated estimates.",
          },
          {
            icon: GitBranch,
            title: "Neo4j Lineage & Provenance Graph",
            desc: "Persists DataSource → Dataset → DatasetFile → SHA256Hash → VerificationEvent and Dataset → Workflow → Tool → Evidence → Decision relationships for full causal exploration.",
          },
          {
            icon: Shield,
            title: "Evidence-Based Trust Assessment",
            desc: "Scores provenance using six documented factors—never opaque heuristics—distinguishing source identification, declaration, independent retrieval, hash match, mismatch, and unknown authenticity.",
          },
          {
            icon: Network,
            title: "BFS Dependency Impact Analysis",
            desc: "Traverses directed Neo4j and database lineage using breadth-first search to flag downstream workflows and decisions as INTEGRITY_REVIEW_REQUIRED whenever an upstream dataset is compromised.",
          },
          {
            icon: Database,
            title: "Reproducible ML Experiment",
            desc: "Optional Random Forest Regressor on the UCI Bike Sharing Dataset (`hour.csv`) binding dataset SHA-256, leakage prevention, fixed `random_state=42`, MAE, RMSE, and R² to Neo4j.",
          },
          {
            icon: FileText,
            title: "Downloadable PDF & JSON Manifests",
            desc: "Exports complete academic and audit manifests containing UCI DOI citation, license, SHA-256 verification, workflow outputs, trust breakdown, impact summary, and scope limitations.",
          },
        ].map(({ icon: Icon, title, desc }) => (
          <article key={title} className="panel public-feature-card">
            <div className="public-icon-box">
              <Icon size={20} />
            </div>
            <h3>{title}</h3>
            <p>{desc}</p>
          </article>
        ))}
      </div>
    </section>
  );

  const renderHowItWorksAndArchitecture = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Workflow &amp; Architecture</span>
        <h2>How ProofMesh Captures Verifiable AI Provenance</h2>
        <p>Four auditable stages connect source datasets, AI reasoning, cryptographic verification, and downstream impact.</p>
      </div>

      <div className="public-steps-grid">
        {[
          {
            step: "01",
            title: "Ingest & Fingerprint Dataset",
            text: "Upload a file or fetch from a validated HTTPS URL (or one-click UCI Bike Sharing import). ProofMesh extracts dimensions, computes SHA-256 over exact bytes, and logs independent vs. declared metadata.",
          },
          {
            step: "02",
            title: "Execute Grounded AI Workflow",
            text: "LangChain callbacks capture MODEL_DETAILS, LLM_CALL_START, DATASET_USED, TOOL_START/END, EVIDENCE_CAPTURED, LLM_CALL_END, INTERMEDIATE_DECISION, and DECISION events.",
          },
          {
            step: "03",
            title: "Verify Chain & Sync Neo4j",
            text: "Events link sequentially into `provenance_integrity_chain.json` via SHA-256 while `Neo4jProvenanceLoader` merges graph nodes and PostgreSQL stores user-owned execution history.",
          },
          {
            step: "04",
            title: "Assess Trust, Impact & Export",
            text: "Evaluate evidence-based confidence, run BFS impact traversal when tampering occurs, and generate signed-ready JSON & ReportLab PDF provenance manifests.",
          },
        ].map((item) => (
          <div key={item.step} className="panel public-step-card">
            <span className="public-step-num">{item.step}</span>
            <h3>{item.title}</h3>
            <p>{item.text}</p>
          </div>
        ))}
      </div>

      {/* Clean Architecture Visualization */}
      <div className="panel public-arch-card">
        <div className="public-arch-header">
          <div>
            <div className="eyebrow">SYSTEM ARCHITECTURE</div>
            <h3>Layered Cryptographic &amp; Graph Pipeline</h3>
          </div>
          <button type="button" className="button button-secondary" onClick={() => go("docs")}>
            <BookOpen size={15} />
            <span>Read Architecture Docs</span>
          </button>
        </div>
        <div className="public-arch-diagram">
          <div className="arch-tier">
            <strong>Presentation Tier</strong>
            <span>React 19 + Vite SaaS UI · Public Portal · Auth · 9 Workspace Views · React Flow</span>
          </div>
          <div className="arch-arrow">↓ HTTPS + Bearer JWT + CORS</div>
          <div className="arch-tier">
            <strong>Application &amp; AI Orchestration Tier (FastAPI)</strong>
            <span>Auth/RBAC · SSRF URL Validator · Universal Analyzer · Gemini + Pandas Tool · Random Forest</span>
          </div>
          <div className="arch-arrow">↓ Transactional Persistence &amp; Graph Sync</div>
          <div className="arch-tier-split">
            <div className="arch-tier">
              <strong>PostgreSQL (Relational)</strong>
              <span>Users, Workflows, Datasets, Verification Events, ML Runs, Reports, Audit Logs</span>
            </div>
            <div className="arch-tier">
              <strong>Neo4j AuraDB (Graph)</strong>
              <span>Source → Dataset → File → SHA-256 → Event &amp; Dataset → Workflow → Tool → Decision</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );

  const renderSampleDemo = () => {
    const bench = publicOverview?.benchmark_dataset;
    const sample = publicOverview?.sample_telemetry;
    return (
      <section className="public-section">
        <div className="public-section-head">
          <span className="badge">Live Read-Only Telemetry Preview</span>
          <h2>Public Provenance Sample Demonstration</h2>
          <p>
            Sanitized metadata fetched directly from <code>/api/public/overview</code> without exposing private user workflows or credentials.
          </p>
        </div>
        <div className="public-split-2">
          <div className="panel public-demo-card">
            <h3>Official Benchmark: {bench?.name || "Bike Sharing Dataset"}</h3>
            <p className="public-muted">
              Repository: <strong>{bench?.repository || "UCI Machine Learning Repository"}</strong> · DOI:{" "}
              <code>{bench?.doi || "10.24432/C5W894"}</code> · License:{" "}
              <strong>{bench?.license || "CC BY 4.0"}</strong>
            </p>
            <ul className="public-list">
              <li>
                <CheckCircle2 size={15} /> Primary hourly dataset: <code>{bench?.primary_file || "hour.csv"}</code>
              </li>
              <li>
                <CheckCircle2 size={15} /> Baseline SHA-256 chain status:{" "}
                <strong>{sample ? (sample.integrity_chain_verified ? "VERIFIED PASS" : "CHECK REQUIRED") : "Loading..."}</strong>{" "}
                ({sample?.integrity_chain_records ?? 0} linked ledger events)
              </li>
              <li>
                <CheckCircle2 size={15} /> Sample provenance graph entities: <strong>{sample?.sample_graph_nodes ?? 0} nodes</strong>,{" "}
                <strong>{sample?.sample_graph_relationships ?? 0} edges</strong>
              </li>
            </ul>
            <div className="public-cta-row">
              <button type="button" className="button button-primary" onClick={() => onOpenAuth("register", "analyzer")}>
                <span>Sign In to Run Full Interactive Demo</span>
                <ArrowRight size={15} />
              </button>
              {bench?.official_url && (
                <a
                  href={bench.official_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="button button-secondary"
                >
                  <span>UCI Official Page</span>
                  <ExternalLink size={14} />
                </a>
              )}
            </div>
          </div>

          <div className="panel public-demo-card">
            <h3>Security &amp; Transparency Guarantees</h3>
            <ul className="public-list">
              <li>
                <ShieldCheck size={15} /> <strong>Honest Cryptography:</strong> SHA-256 proves byte-for-byte equality against a compared reference, not cryptographic publisher identity.
              </li>
              <li>
                <ShieldCheck size={15} /> <strong>SSRF Prevention:</strong> Rejects loopback, private IPs, cloud metadata endpoints, unsafe redirects, and path-traversal ZIP entries.
              </li>
              <li>
                <ShieldCheck size={15} /> <strong>Zero Model Hallucination on Numbers:</strong> Numerical Bike Sharing metrics are computed deterministically via Pandas before Gemini summarizes findings.
              </li>
              <li>
                <ShieldCheck size={15} /> <strong>Strict Tenant &amp; Admin Isolation:</strong> Private user datasets and admin endpoints enforce JWT + database role + owner <code>ADMIN_EMAIL</code> checks on the backend.
              </li>
            </ul>
          </div>
        </div>
      </section>
    );
  };

  const renderDocsPage = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Documentation &amp; Getting Started</span>
        <h2>Getting Started with ProofMesh</h2>
        <p>Step-by-step guide for evaluating dataset provenance, AI workflows, Neo4j lineage, and integrity impact.</p>
      </div>
      <div className="public-card-grid">
        <article className="panel public-feature-card">
          <h3>1. Create Your Account</h3>
          <p>Register with email/password or Google Sign-In. All new registrations receive standard user access scoped strictly to their own datasets, workflows, and reports.</p>
        </article>
        <article className="panel public-feature-card">
          <h3>2. Import or Upload a Dataset</h3>
          <p>Open <strong>Provenance Analyzer</strong> and click <strong>Import UCI hour.csv</strong> or upload CSV/JSON/JSONL/TXT/ZIP files with optional online source comparison.</p>
        </article>
        <article className="panel public-feature-card">
          <h3>3. Execute Dataset-Aware AI Workflows</h3>
          <p>Select your ingested dataset in <strong>AI Workflow &amp; ML</strong>, ask natural-language demand questions, and inspect exact Pandas evidence and 8+ cryptographic provenance events.</p>
        </article>
        <article className="panel public-feature-card">
          <h3>4. Simulate Tampering &amp; Trace Impact</h3>
          <p>Click <strong>Run Tampering Demo</strong> to create an isolated modified copy (`HASH_MISMATCH`), inspect the confidence drop in <strong>Trust Assessment</strong>, and trace dependent decisions in <strong>Impact Analysis</strong>.</p>
        </article>
      </div>
    </section>
  );

  const renderAboutPage = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Academic Research &amp; Engineering</span>
        <h2>About ProofMesh</h2>
        <p>Built as a B.Tech Minor Degree Project addressing transparency, reproducibility, and cryptographic accountability in autonomous AI systems.</p>
      </div>
      <div className="panel public-demo-card">
        <h3>Why ProofMesh Exists</h3>
        <p style={{ lineHeight: 1.7, color: "var(--muted)" }}>
          Modern LLM agents combine external data retrieval, code/data analysis tools, and autonomous decision-making. Yet traditional application logs cannot prove whether a source CSV was altered before or after inference, nor trace which downstream decisions depended on corrupted evidence. ProofMesh unites cryptographic SHA-256 verification, LangChain tool instrumentation, Neo4j causal graphs, PostgreSQL persistence, and BFS impact traversal into one cohesive, auditable framework.
        </p>
        <div className="public-cta-row">
          <button type="button" className="button button-primary" onClick={() => onOpenAuth("register", "overview")}>
            <span>Get Started</span>
            <ArrowRight size={15} />
          </button>
          <button type="button" className="button button-secondary" onClick={() => go("contact")}>
            <span>Contact Project Team</span>
          </button>
        </div>
      </div>
    </section>
  );

  const renderContactPage = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Contact &amp; Repository</span>
        <h2>Get in Touch</h2>
        <p>Questions about ProofMesh architecture, evaluation, or academic collaboration?</p>
      </div>
      <div className="public-split-2">
        <div className="panel public-demo-card">
          <h3>Send a Message</h3>
          {contactSubmitted ? (
            <div style={{ padding: "16px", borderRadius: "8px", background: "rgba(16, 185, 129, 0.12)", color: "#10b981", fontSize: "13px" }}>
              Thank you! Your inquiry note has been recorded locally in your browser session. For repository issues or direct feedback, please reach out via GitHub below.
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setContactSubmitted(true);
              }}
              style={{ display: "flex", flexDirection: "column", gap: "12px" }}
            >
              <input
                type="text"
                placeholder="Your Name"
                value={contactForm.name}
                onChange={(e) => setContactForm({ ...contactForm, name: e.target.value })}
                required
              />
              <input
                type="email"
                placeholder="Your Email"
                value={contactForm.email}
                onChange={(e) => setContactForm({ ...contactForm, email: e.target.value })}
                required
              />
              <textarea
                rows={4}
                placeholder="How can we help?"
                value={contactForm.message}
                onChange={(e) => setContactForm({ ...contactForm, message: e.target.value })}
                required
              />
              <button type="submit" className="button button-primary">
                <Mail size={15} />
                <span>Submit Inquiry</span>
              </button>
            </form>
          )}
        </div>
        <div className="panel public-demo-card">
          <h3>Project Links</h3>
          <ul className="public-list">
            <li>
              <ExternalLink size={15} />{" "}
              <a href="https://github.com/sharmabhawana/ProofMesh" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent)" }}>
                GitHub Repository (sharmabhawana/ProofMesh)
              </a>
            </li>
            <li>
              <ExternalLink size={15} />{" "}
              <a href="https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset" target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent)" }}>
                UCI Bike Sharing Benchmark (DOI: 10.24432/C5W894)
              </a>
            </li>
          </ul>
        </div>
      </div>
    </section>
  );

  const renderLegalPage = (isPrivacy) => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Legal &amp; Governance</span>
        <h2>{isPrivacy ? "Privacy Policy" : "Terms and Conditions"}</h2>
      </div>
      <div className="panel public-demo-card" style={{ lineHeight: 1.7, color: "var(--muted)", fontSize: "13px" }}>
        {isPrivacy ? (
          <>
            <p><strong>1. Account &amp; Authentication Data:</strong> ProofMesh stores account usernames, email addresses, PBKDF2-SHA256 password hashes (never plaintext), and session revocation records strictly to enforce authentication and tenant data isolation.</p>
            <p><strong>2. Uploaded Datasets &amp; Workflows:</strong> Datasets and workflow histories uploaded by authenticated users are isolated by user ID in PostgreSQL and accessible only to the owning user or an explicitly authorized owner administrator (`ADMIN_EMAIL`).</p>
            <p><strong>3. Third-Party Services:</strong> AI workflow prompts and summarized evidence are transmitted to Google Gemini API only when executing workflows; optional password reset emails use Resend API; Google OAuth verifies signed ID tokens via Google Identity Services.</p>
          </>
        ) : (
          <>
            <p><strong>1. Academic &amp; Audit Scope:</strong> ProofMesh provides cryptographic integrity checks (SHA-256) and provenance traceability for AI-agent workflows. SHA-256 verification confirms byte-for-byte equality against a reference snapshot and does not assert publisher identity or factual truth without external verification.</p>
            <p><strong>2. Responsible Usage:</strong> Users must not upload private credentials, secrets, or unauthorized data. Source URL ingestion enforces SSRF blocks against private, loopback, and cloud metadata networks.</p>
            <p><strong>3. Dataset Licensing:</strong> The integrated UCI Bike Sharing Dataset benchmark is credited to Hadi Fanaee-T under Creative Commons Attribution 4.0 International (CC BY 4.0).</p>
          </>
        )}
      </div>
    </section>
  );

  return (
    <div className="public-site-shell" data-theme={theme}>
      {/* Responsive Public Navbar */}
      <header className="public-navbar">
        <div className="public-navbar-inner">
          <button type="button" className="public-brand" onClick={() => go("home")}>
            <span className="brand-mark">
              <ShieldCheck size={22} />
            </span>
            <span className="public-brand-text">
              <strong>ProofMesh</strong>
              <small>AI Trust &amp; Provenance</small>
            </span>
          </button>

          <nav className="public-nav-desktop" aria-label="Public navigation">
            {PUBLIC_NAV_LINKS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`public-nav-link ${page === item.id ? "active" : ""}`}
                onClick={() => go(item.id)}
              >
                {item.label}
              </button>
            ))}
          </nav>

          <div className="public-nav-actions">
            <button
              type="button"
              className="icon-button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </button>
            <button
              type="button"
              className="button button-secondary public-desktop-only"
              onClick={() => onOpenAuth("login", "overview")}
            >
              Login
            </button>
            <button
              type="button"
              className="button button-primary public-desktop-only"
              onClick={() => onOpenAuth("register", "overview")}
            >
              Get Started
            </button>
            <button
              type="button"
              className="icon-button public-mobile-toggle"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>

        {/* Collapsible Mobile Drawer Menu */}
        {mobileMenuOpen && (
          <div className="public-mobile-drawer">
            {PUBLIC_NAV_LINKS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`public-mobile-link ${page === item.id ? "active" : ""}`}
                onClick={() => go(item.id)}
              >
                {item.label}
              </button>
            ))}
            <button type="button" className="public-mobile-link" onClick={() => go("architecture")}>
              Architecture
            </button>
            <button type="button" className="public-mobile-link" onClick={() => go("demo")}>
              Sample Demo
            </button>
            <div className="public-mobile-cta">
              <button
                type="button"
                className="button button-secondary"
                style={{ width: "100%" }}
                onClick={() => {
                  setMobileMenuOpen(false);
                  onOpenAuth("login", "overview");
                }}
              >
                Login
              </button>
              <button
                type="button"
                className="button button-primary"
                style={{ width: "100%" }}
                onClick={() => {
                  setMobileMenuOpen(false);
                  onOpenAuth("register", "overview");
                }}
              >
                Get Started
              </button>
            </div>
          </div>
        )}
      </header>

      {protectedNotice && (
        <div className="public-container" style={{ paddingTop: "16px" }}>
          <div className="error-banner" style={{ background: "rgba(59, 130, 246, 0.1)", borderColor: "rgba(59, 130, 246, 0.3)", color: "var(--accent)" }}>
            {protectedNotice}
          </div>
        </div>
      )}

      <main className="public-container">
        {page === "home" && (
          <>
            {/* Hero Section */}
            <section className="public-hero">
              <div className="public-hero-copy">
                <span className="badge">Cryptographically Verifiable AI Provenance</span>
                <h1>Establish Trust. Verify Provenance. Understand Every AI Decision.</h1>
                <p>
                  ProofMesh provides transparent, cryptographically verifiable provenance for AI-agent workflows, helping users trace data sources, verify integrity, inspect evidence and understand downstream decision dependencies.
                </p>
                <div className="public-cta-row">
                  <button
                    type="button"
                    className="button button-primary public-cta-btn"
                    onClick={() => onOpenAuth("register", "overview")}
                  >
                    <span>Get Started</span>
                    <ArrowRight size={16} />
                  </button>
                  <button
                    type="button"
                    className="button button-secondary public-cta-btn"
                    onClick={() => go("features")}
                  >
                    <span>Explore Features</span>
                  </button>
                  <button
                    type="button"
                    className="button button-secondary public-cta-btn"
                    onClick={() => go("demo")}
                  >
                    <span>Sample Demo</span>
                  </button>
                </div>
              </div>

              {/* Authentic Product Telemetry Preview Card */}
              <div className="panel public-hero-preview">
                <div className="eyebrow">AUTHENTIC PROVENANCE TELEMETRY PREVIEW</div>
                <div className="public-preview-rows">
                  <div className="public-preview-row">
                    <span>Fixed Benchmark</span>
                    <strong>UCI Bike Sharing (hour.csv)</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>Cryptographic Standard</span>
                    <strong>SHA-256 Digest &amp; Event Chain</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>Ledger Status</span>
                    <strong style={{ color: "#10b981" }}>
                      {publicOverview?.sample_telemetry?.integrity_chain_verified ? "PASS · Tamper-Evident" : "Active Verification Engine"}
                    </strong>
                  </div>
                  <div className="public-preview-row">
                    <span>Provenance Graph Nodes</span>
                    <strong>{publicOverview?.sample_telemetry?.sample_graph_nodes ?? "Live Neo4j"} Nodes</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>AI Grounding</span>
                    <strong>Google Gemini + Controlled Pandas</strong>
                  </div>
                </div>
              </div>
            </section>

            {renderFeaturesSection()}
            {renderHowItWorksAndArchitecture()}
            {renderSampleDemo()}

            {/* Final CTA Banner */}
            <section className="panel public-cta-banner">
              <div>
                <h2>Ready to Audit Every Dataset &amp; AI Workflow Decision?</h2>
                <p>Sign in with your email or Google account to upload datasets, verify SHA-256 integrity, run grounded AI workflows, and export PDF provenance manifests.</p>
              </div>
              <div className="public-cta-row">
                <button type="button" className="button button-primary" onClick={() => onOpenAuth("register", "overview")}>
                  <span>Create Free Account</span>
                  <ArrowRight size={15} />
                </button>
                <button type="button" className="button button-secondary" onClick={() => onOpenAuth("login", "overview")}>
                  <span>Sign In</span>
                </button>
              </div>
            </section>
          </>
        )}

        {page === "features" && renderFeaturesSection()}
        {(page === "how-it-works" || page === "architecture") && renderHowItWorksAndArchitecture()}
        {page === "demo" && renderSampleDemo()}
        {page === "docs" && renderDocsPage()}
        {page === "about" && renderAboutPage()}
        {page === "contact" && renderContactPage()}
        {page === "privacy" && renderLegalPage(true)}
        {page === "terms" && renderLegalPage(false)}
      </main>

      {/* Public Footer */}
      <footer className="public-footer">
        <div className="public-footer-inner">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "15px" }}>
              <ShieldCheck size={18} style={{ color: "var(--accent)" }} />
              <span>ProofMesh</span>
            </div>
            <p style={{ fontSize: "12px", color: "var(--muted)", marginTop: "6px", maxWidth: "340px" }}>
              Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents.
            </p>
          </div>
          <div className="public-footer-links">
            <div>
              <strong>Product</strong>
              <button type="button" onClick={() => go("features")}>Features</button>
              <button type="button" onClick={() => go("how-it-works")}>How It Works</button>
              <button type="button" onClick={() => go("architecture")}>Architecture</button>
              <button type="button" onClick={() => go("demo")}>Sample Demo</button>
            </div>
            <div>
              <strong>Resources</strong>
              <button type="button" onClick={() => go("docs")}>Documentation</button>
              <button type="button" onClick={() => go("about")}>About ProofMesh</button>
              <button type="button" onClick={() => go("contact")}>Contact</button>
            </div>
            <div>
              <strong>Legal &amp; Access</strong>
              <button type="button" onClick={() => go("privacy")}>Privacy Policy</button>
              <button type="button" onClick={() => go("terms")}>Terms &amp; Conditions</button>
              <button type="button" onClick={() => onOpenAuth("login", "overview")}>Login</button>
              <button type="button" onClick={() => onOpenAuth("register", "overview")}>Register</button>
            </div>
          </div>
        </div>
        <div className="public-footer-bottom">
          <span>© 2026 ProofMesh · B.Tech Minor Degree Project</span>
          <span>Benchmark Attribution: UCI Bike Sharing Dataset (CC BY 4.0 · DOI 10.24432/C5W894)</span>
        </div>
      </footer>
    </div>
  );
}
