import { useState } from "react";
import {
  ShieldCheck,
  ArrowRight,
  Menu,
  X,
  Moon,
  Sun,
  FileSearch,
  LockKeyhole,
  Network,
  Bot,
  FileText,
  Shield,
  BookOpen,
  ExternalLink,
} from "lucide-react";
import { useTheme } from "../context/useTheme";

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

  const go = (targetId) => {
    setMobileMenuOpen(false);
    if (onNavigatePublic) onNavigatePublic(targetId);
  };

  const renderCoreCapabilities = (compact = false) => {
    const items = [
      {
        icon: FileSearch,
        title: "Universal Data Provenance",
        desc: "Verify CSV, JSON, JSONL, TXT, and ZIP files by upload, SSRF-protected source URL, or cryptographic byte comparison against an origin snapshot.",
      },
      {
        icon: Bot,
        title: "Dataset-Aware AI Workflows",
        desc: "Ground Google Gemini reasoning with deterministic Pandas tools (`dataset_analysis_tool`) so quantitative findings reflect computed data, not estimates.",
      },
      {
        icon: LockKeyhole,
        title: "SHA-256 Chain & Tamper Detection",
        desc: "Detect single-byte mutations across datasets and agent execution steps using immutable SHA-256 event hash chains and isolated tamper testing.",
      },
      {
        icon: Network,
        title: "Lineage Graphs & Impact Tracing",
        desc: "Trace upstream datasets, tools, models, and downstream decisions across Neo4j and NetworkX BFS impact analysis when integrity alerts arise.",
      },
      {
        icon: Shield,
        title: "Evidence-Based Trust Scoring",
        desc: "Evaluate source identification, user declaration vs. independent retrieval, hash match status, and downstream workflow integrity transparently.",
      },
      {
        icon: FileText,
        title: "Downloadable Audit Manifests",
        desc: "Export structured JSON and ReportLab PDF provenance reports capturing SHA-256 digests, execution events, trust evidence, and known scope limits.",
      },
    ];

    const list = compact ? items.slice(0, 4) : items;

    return (
      <section className="public-section">
        <div className="public-section-head">
          <span className="badge">{compact ? "Core Capabilities" : "Platform Features"}</span>
          <h2>
            {compact
              ? "Built for End-to-End AI Auditability"
              : "Every Layer Verified from Source Dataset to Final Decision"}
          </h2>
          <p>
            ProofMesh separates dataset storage, AI reasoning, cryptographic integrity verification, and graph lineage into clear, inspectable steps.
          </p>
        </div>
        <div className="public-card-grid">
          {list.map(({ icon: Icon, title, desc }) => (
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
  };

  const renderHowItWorks = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">How ProofMesh Works</span>
        <h2>Four Transparent Stages of Provenance Verification</h2>
        <p>From raw data ingestion to verifiable audit reports, every stage records reproducible evidence.</p>
      </div>

      <div className="public-steps-grid">
        {[
          {
            step: "01",
            title: "Ingest & Hash Any Dataset",
            text: "Upload your own CSV, JSON, JSONL, TXT, or ZIP dataset, fetch a public HTTPS dataset URL safely, or compare your local copy byte-for-byte against an online origin.",
          },
          {
            step: "02",
            title: "Run Grounded AI & Optional ML",
            text: "Select your dataset in an AI workflow so Pandas extracts exact statistics before Gemini reasons—or optionally train a reproducible Random Forest model on compatible numeric CSVs.",
          },
          {
            step: "03",
            title: "Verify Integrity & Lineage",
            text: "Each step logs cryptographic SHA-256 chains and syncs causal entities (DataSource → Dataset → Workflow → Tool → Decision) into PostgreSQL and Neo4j.",
          },
          {
            step: "04",
            title: "Assess Trust & Trace Impact",
            text: "Compute evidence-based confidence scores, run BFS impact propagation if an upstream file is modified, and export audit-ready JSON or PDF manifests.",
          },
        ].map((item) => (
          <div key={item.step} className="panel public-step-card">
            <span className="public-step-num">{item.step}</span>
            <h3>{item.title}</h3>
            <p>{item.text}</p>
          </div>
        ))}
      </div>
    </section>
  );

  const renderDocsPage = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Documentation &amp; Architecture</span>
        <h2>Technical Reference &amp; Verification Methodology</h2>
        <p>Architecture, dataset handling, security guarantees, cryptographic boundaries, and deployment notes.</p>
      </div>

      <div className="public-card-grid">
        <article className="panel public-feature-card">
          <h3>1. Three Provenance Ingestion Modes</h3>
          <p>
            <strong>Method A (File Upload):</strong> Hashes exact file bytes with SHA-256 and classifies origin as <code>SOURCE_NOT_PROVIDED</code> or <code>SOURCE_UNVERIFIED</code> when only user-declared fields exist.
            <br />
            <strong>Method B (Online URL):</strong> Uses SSRF-hardened retrieval (blocking loopback, private CIDRs, and cloud metadata IPs).
            <br />
            <strong>Method C (File + URL Comparison):</strong> Independently retrieves the reference URL and evaluates byte equality (`HASH_MATCH` vs `HASH_MISMATCH`).
          </p>
        </article>

        <article className="panel public-feature-card">
          <h3>2. Strict Conceptual Separation</h3>
          <p>
            <strong>ML Model Training</strong> (optional user-selected Random Forest on compatible tabular CSVs) is completely separate from the <strong>Google Gemini LLM Agent</strong> (workflow reasoning + Pandas tool execution) and from <strong>ProofMesh Provenance Verification</strong> (SHA-256 + Neo4j + Trust + BFS Impact).
          </p>
        </article>

        <article className="panel public-feature-card">
          <h3>3. Honest Cryptographic Scope</h3>
          <p>
            A matching SHA-256 digest proves byte-for-byte equality against the compared snapshot at retrieval time. It does not guarantee publisher identity or factual truth unless accompanied by a trusted digital signature or independent domain audit.
          </p>
        </article>

        <article className="panel public-feature-card">
          <h3>4. Storage Persistence &amp; Recovery</h3>
          <p>
            Metadata, hashes, and verification logs persist in PostgreSQL and Neo4j AuraDB. Raw uploaded files use <code>PROOFMESH_STORAGE_DIR</code>; if an ephemeral host restarts without a mounted persistent disk, ProofMesh detects missing files cleanly and lets you re-upload and re-verify the original SHA-256 digest without silent fallbacks.
          </p>
        </article>

        <article className="panel public-feature-card">
          <h3>5. Authentication &amp; Role Isolation</h3>
          <p>
            Accounts use salted PBKDF2-SHA256 passwords or verified Google OAuth 2.0 ID tokens with server-side JWT revocation. Standard users can only view and manage their own datasets, workflows, and reports; administrative controls remain strictly restricted and hidden from general accounts.
          </p>
        </article>

        <article className="panel public-feature-card">
          <h3>6. Technology Stack</h3>
          <p>
            <strong>Frontend:</strong> React 19, Vite, Lucide Icons, React Flow.
            <br />
            <strong>Backend:</strong> Python, FastAPI, SQLAlchemy, PostgreSQL, Neo4j AuraDB, Pandas, scikit-learn, NetworkX, ReportLab, Google Gemini &amp; LangChain.
          </p>
        </article>
      </div>
    </section>
  );

  const renderAboutPage = () => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">About ProofMesh</span>
        <h2>Why Verifiable Provenance Matters for AI Agents</h2>
        <p>Built as a B.Tech Computer Science Minor Degree Project focused on transparency, reproducibility, and cryptographic accountability.</p>
      </div>
      <div className="panel public-demo-card">
        <h3>Bridging Data Integrity and Autonomous Decisions</h3>
        <p style={{ lineHeight: 1.7, color: "var(--muted)" }}>
          Autonomous AI systems combine external datasets, statistical tools, and language models to produce decisions. Conventional logs rarely prove whether a dataset changed before or after inference, or reveal which downstream outputs depend on altered evidence. ProofMesh binds cryptographic SHA-256 checks, controlled Pandas analytics, PostgreSQL audit records, and Neo4j dependency graphs into one verifiable workspace.
        </p>
        <div className="public-cta-row">
          <button type="button" className="button button-primary" onClick={() => onOpenAuth("register", "overview")}>
            <span>Get Started</span>
            <ArrowRight size={15} />
          </button>
          <a
            href="https://github.com/sharmabhawana/ProofMesh"
            target="_blank"
            rel="noopener noreferrer"
            className="button button-secondary"
          >
            <span>View Source on GitHub</span>
            <ExternalLink size={14} />
          </a>
        </div>
      </div>
    </section>
  );

  const renderLegalPage = (isPrivacy) => (
    <section className="public-section">
      <div className="public-section-head">
        <span className="badge">Governance</span>
        <h2>{isPrivacy ? "Privacy Policy" : "Terms of Use"}</h2>
      </div>
      <div className="panel public-demo-card" style={{ lineHeight: 1.7, color: "var(--muted)", fontSize: "13px" }}>
        {isPrivacy ? (
          <>
            <p><strong>1. Account Information:</strong> ProofMesh stores account usernames, email addresses, PBKDF2-SHA256 password hashes (never plaintext), and session revocation records solely for authentication and tenant isolation.</p>
            <p><strong>2. Workspace Data Isolation:</strong> Uploaded files, workflow logs, and manifests are scoped per authenticated user account and never exposed to public visitors.</p>
            <p><strong>3. External APIs:</strong> AI workflow prompts are sent to Google Gemini only when executed by an authenticated user. Google Sign-In validates standard OAuth 2.0 ID tokens when enabled.</p>
          </>
        ) : (
          <>
            <p><strong>1. Cryptographic Scope:</strong> SHA-256 verification confirms byte-for-byte equality against a reference snapshot and does not assert publisher identity or factual truth without independent validation.</p>
            <p><strong>2. Safe Ingestion:</strong> Source URL fetches enforce SSRF validation blocking private, loopback, and cloud metadata network addresses.</p>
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
            {/* 1. Clean Hero Section */}
            <section className="public-hero">
              <div className="public-hero-copy">
                <span className="badge">AI Provenance &amp; Integrity Framework</span>
                <h1>Establish Trust. Verify Provenance. Understand Every AI Decision.</h1>
                <p>
                  ProofMesh gives engineers and researchers a transparent workspace to fingerprint datasets with SHA-256, ground AI agent execution in deterministic evidence, and trace downstream impact.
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
                    onClick={() => go("how-it-works")}
                  >
                    <span>How It Works</span>
                  </button>
                </div>
              </div>

              {/* Clean Conceptual Workflow Visual */}
              <div className="panel public-hero-preview">
                <div className="eyebrow">PROVENANCE VERIFICATION PIPELINE</div>
                <div className="public-preview-rows">
                  <div className="public-preview-row">
                    <span>1. Data Ingestion</span>
                    <strong>User File / Source URL</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>2. Cryptographic Check</span>
                    <strong>SHA-256 Digest &amp; Comparison</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>3. Grounded Reasoning</span>
                    <strong>Gemini + Deterministic Pandas</strong>
                  </div>
                  <div className="public-preview-row">
                    <span>4. Lineage &amp; Trust</span>
                    <strong>Neo4j Graph &amp; BFS Impact</strong>
                  </div>
                </div>
              </div>
            </section>

            {/* 2. Why Integrity Matters + 3. Core Capabilities */}
            {renderCoreCapabilities(true)}
            {renderHowItWorks()}

            {/* 4. Final CTA Banner */}
            <section className="panel public-cta-banner">
              <div>
                <h2>Ready to Audit Your Datasets &amp; AI Workflows?</h2>
                <p>Sign in with your email or Google account to upload files, verify integrity, run workflows, and export PDF/JSON manifests.</p>
              </div>
              <div className="public-cta-row">
                <button type="button" className="button button-primary" onClick={() => onOpenAuth("register", "overview")}>
                  <span>Get Started</span>
                  <ArrowRight size={15} />
                </button>
                <button type="button" className="button button-secondary" onClick={() => go("docs")}>
                  <BookOpen size={15} />
                  <span>Documentation</span>
                </button>
              </div>
            </section>
          </>
        )}

        {page === "features" && renderCoreCapabilities(false)}
        {(page === "how-it-works" || page === "architecture" || page === "demo") && renderHowItWorks()}
        {page === "docs" && renderDocsPage()}
        {(page === "about" || page === "contact") && renderAboutPage()}
        {page === "privacy" && renderLegalPage(true)}
        {page === "terms" && renderLegalPage(false)}
      </main>

      {/* Clean Public Footer */}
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
              <button type="button" onClick={() => go("home")}>Home</button>
              <button type="button" onClick={() => go("features")}>Features</button>
              <button type="button" onClick={() => go("how-it-works")}>How It Works</button>
            </div>
            <div>
              <strong>Resources</strong>
              <button type="button" onClick={() => go("docs")}>Documentation</button>
              <button type="button" onClick={() => go("about")}>About</button>
            </div>
            <div>
              <strong>Access &amp; Legal</strong>
              <button type="button" onClick={() => go("privacy")}>Privacy Policy</button>
              <button type="button" onClick={() => go("terms")}>Terms of Use</button>
              <button type="button" onClick={() => onOpenAuth("login", "overview")}>Login</button>
              <button type="button" onClick={() => onOpenAuth("register", "overview")}>Get Started</button>
            </div>
          </div>
        </div>
        <div className="public-footer-bottom">
          <span>© 2026 ProofMesh · B.Tech Minor Degree Project</span>
          <span>Cryptographic Verification &amp; Lineage Transparency</span>
        </div>
      </footer>
    </div>
  );
}
