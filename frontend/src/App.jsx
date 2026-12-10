import { Suspense, lazy, useState, useEffect, useCallback } from "react";
import { Lock } from "lucide-react";
import { ThemeProvider } from "./context/ThemeContext";
import { useTheme } from "./context/useTheme";
import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/useAuth";
import Sidebar from "./components/Sidebar";
import Topbar from "./components/Topbar";
import PublicSite from "./pages/PublicSite";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import LoadingState from "./components/LoadingState";
import dashboardService from "./services/dashboardService";
import "./App.css";

// Lazy-loaded private application pages for fast public landing & smaller initial bundle
const Overview = lazy(() => import("./pages/Overview"));
const DataSourcesWorkspace = lazy(() => import("./pages/DataSourcesWorkspace"));
const WorkflowsWorkspace = lazy(() => import("./pages/WorkflowsWorkspace"));
const WorkflowExplorer = lazy(() => import("./pages/WorkflowExplorer"));
const IntegrityTrustWorkspace = lazy(() => import("./pages/IntegrityTrustWorkspace"));
const ImpactAnalysis = lazy(() => import("./pages/ImpactAnalysis"));
const Reports = lazy(() => import("./pages/Reports"));
const Settings = lazy(() => import("./pages/Settings"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));

const SECTION_ALIASES = {
  overview: { section: "overview" },
  sources: { section: "sources", subTab: "analyzer" },
  analyzer: { section: "sources", subTab: "analyzer" },
  datasets: { section: "sources", subTab: "datasets" },
  upload: { section: "sources", subTab: "upload" },
  workflows: { section: "workflows", subTab: "run" },
  "create-workflow": { section: "workflows", subTab: "run" },
  history: { section: "workflows", subTab: "history" },
  "agent-explorer": { section: "workflows", subTab: "events" },
  workflow: { section: "workflow" },
  "integrity-trust": { section: "integrity-trust", subTab: "integrity" },
  integrity: { section: "integrity-trust", subTab: "integrity" },
  trust: { section: "integrity-trust", subTab: "trust" },
  impact: { section: "impact" },
  reports: { section: "reports" },
  settings: { section: "settings", subTab: "account" },
  health: { section: "settings", subTab: "health" },
  admin: { section: "admin" },
};

function resolvePrivateRoute(rawRoute) {
  const clean = (rawRoute || "").trim().toLowerCase();
  return SECTION_ALIASES[clean] || null;
}

const PUBLIC_PAGES = [
  "home",
  "features",
  "how-it-works",
  "architecture",
  "docs",
  "demo",
  "about",
  "contact",
  "privacy",
  "terms",
];

const PRIVATE_PAGES = Object.keys(SECTION_ALIASES);

const AUTH_PAGES = ["login", "register", "forgot-password", "reset-password"];

function parseHashRoute() {
  return window.location.hash.replace("#/", "").replace("#", "").split("?")[0].trim();
}

function MainDashboard() {
  const { theme } = useTheme();
  const { isAuthenticated, isLoading: authLoading, user } = useAuth();

  // Public or auth screen view when unauthenticated
  const [unauthRoute, setUnauthRoute] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("token")) return "reset-password";
    const h = parseHashRoute();
    if (AUTH_PAGES.includes(h)) return h;
    if (PUBLIC_PAGES.includes(h)) return h;
    if (PRIVATE_PAGES.includes(h)) return "login";
    return "home";
  });

  const [intendedPage, setIntendedPage] = useState(() => {
    const h = parseHashRoute();
    return PRIVATE_PAGES.includes(h) ? h : "overview";
  });

  const [protectedNotice, setProtectedNotice] = useState(() => {
    const h = parseHashRoute();
    if (!PRIVATE_PAGES.includes(h) || h === "admin") return null;
    return `Sign in required to access your ProofMesh workspace.`;
  });

  const [authRecoveryMode, setAuthRecoveryMode] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("mode") === "admin" ? "admin" : "user";
  });

  // Active private workspace page state with hash support
  const [activePage, setActivePage] = useState(() => {
    const resolved = resolvePrivateRoute(parseHashRoute());
    return resolved ? resolved.section : "overview";
  });
  const [subTabs, setSubTabs] = useState(() => {
    const resolved = resolvePrivateRoute(parseHashRoute());
    return {
      sources: resolved?.section === "sources" && resolved.subTab ? resolved.subTab : "analyzer",
      workflows: resolved?.section === "workflows" && resolved.subTab ? resolved.subTab : "run",
      "integrity-trust":
        resolved?.section === "integrity-trust" && resolved.subTab ? resolved.subTab : "integrity",
      settings: resolved?.section === "settings" && resolved.subTab ? resolved.subTab : "account",
    };
  });

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [impactPreset, setImpactPreset] = useState(null);
  const [workflowDatasetId, setWorkflowDatasetId] = useState(null);

  const [dashboardData, setDashboardData] = useState({
    trust: null,
    integrity: null,
    workflow: null,
    impact: null,
    health: null,
  });

  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState([]);
  const [backendConnected, setBackendConnected] = useState(false);
  const [lastSynced, setLastSynced] = useState(null);

  // Sync browser hash navigation (supports direct URL entry & legacy deep-links cleanly)
  useEffect(() => {
    const handleHashChange = () => {
      const h = parseHashRoute();
      if (!h) return;
      if (isAuthenticated) {
        const resolved = resolvePrivateRoute(h);
        if (resolved) {
          setActivePage(resolved.section);
          if (resolved.subTab) {
            setSubTabs((prev) => ({ ...prev, [resolved.section]: resolved.subTab }));
          }
        }
      } else {
        if (PUBLIC_PAGES.includes(h) || AUTH_PAGES.includes(h)) {
          setUnauthRoute(h);
          setProtectedNotice(null);
        } else if (PRIVATE_PAGES.includes(h)) {
          setIntendedPage(h === "admin" ? "overview" : h);
          setProtectedNotice("Please sign in to access your ProofMesh workspace.");
          setUnauthRoute("login");
        }
      }
    };
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, [isAuthenticated]);

  const handleNavigate = (pageId, explicitSubTab = null) => {
    const resolved = resolvePrivateRoute(pageId) || { section: "overview" };
    const nextSection = resolved.section;
    const nextTab = explicitSubTab || resolved.subTab;
    setActivePage(nextSection);
    if (nextTab) {
      setSubTabs((prev) => ({ ...prev, [nextSection]: nextTab }));
    }
    window.location.hash = `#/${pageId}`;
    setSidebarOpen(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleNavigatePublic = (pageId) => {
    setProtectedNotice(null);
    setUnauthRoute(pageId);
    window.location.hash = `#/${pageId}`;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleOpenAuth = (authScreen = "login", targetPrivatePage = "overview") => {
    setIntendedPage(targetPrivatePage || "overview");
    setProtectedNotice(null);
    setUnauthRoute(authScreen);
    window.location.hash = `#/${authScreen}`;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const navigateToImpactWithPreset = (preset) => {
    setImpactPreset(preset);
    handleNavigate("impact");
  };

  const navigateToWorkflowWithDataset = (datasetId) => {
    setWorkflowDatasetId(datasetId);
    handleNavigate("create-workflow");
  };

  const loadDashboardPayload = useCallback(async () => {
    const failed = [];
    const updated = {};

    const [trustRes, integRes, workflowRes, healthRes] =
      await Promise.allSettled([
        dashboardService.getTrustScore(),
        dashboardService.getIntegrityStatus(),
        dashboardService.getWorkflowGraph(),
        dashboardService.getHealth(),
      ]);

    if (trustRes.status === "fulfilled") updated.trust = trustRes.value;
    else failed.push("Trust score");

    if (integRes.status === "fulfilled") updated.integrity = integRes.value;
    else failed.push("Integrity status");

    if (workflowRes.status === "fulfilled")
      updated.workflow = workflowRes.value;
    else failed.push("Workflow graph");

    const isHealthOk =
      healthRes.status === "fulfilled" && healthRes.value?.status === "healthy";
    if (isHealthOk) {
      updated.health = healthRes.value;
    } else {
      failed.push("System health");
    }

    let impactValue = { is_empty: true, affected_decisions: [], affected_decision_count: 0 };
    const graphNodes = workflowRes.status === "fulfilled" ? workflowRes.value?.nodes || [] : [];
    if (graphNodes.length > 0) {
      const preferredNode =
        graphNodes.find((n) => n.type === "DataSource") ||
        graphNodes.find((n) => n.type === "Dataset") ||
        graphNodes[0];
      const pProps = preferredNode?.properties || {};
      const targetId =
        pProps.source_id ||
        pProps.dataset_id ||
        pProps.workflow_id ||
        pProps.name ||
        preferredNode?.id;
      if (targetId && preferredNode?.type) {
        try {
          impactValue = await dashboardService.getImpactAnalysis({
            node_type: preferredNode.type,
            node_id: String(targetId),
            unreliable: false,
            check_integrity: true,
          });
        } catch {
          // Non-fatal: workspace may contain custom node types without downstream decisions yet
        }
      }
    }
    updated.impact = impactValue;

    return { updated, failed, isHealthOk };
  }, []);

  const fetchAllData = useCallback(async () => {
    setLoading(true);
    try {
      const { updated, failed, isHealthOk } = await loadDashboardPayload();
      setDashboardData((prev) => ({ ...prev, ...updated }));
      setErrors(failed);
      setBackendConnected(isHealthOk);
      if (isHealthOk) setLastSynced(new Date());
    } catch (globalErr) {
      console.error("Dashboard fetch error:", globalErr);
      setBackendConnected(false);
    } finally {
      setLoading(false);
    }
  }, [loadDashboardPayload]);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    loadDashboardPayload()
      .then(({ updated, failed, isHealthOk }) => {
        if (!active) return;
        setDashboardData({
          trust: null,
          integrity: null,
          workflow: null,
          impact: null,
          health: null,
          ...updated,
        });
        setErrors(failed);
        setBackendConnected(isHealthOk);
        if (isHealthOk) setLastSynced(new Date());
      })
      .catch((globalErr) => {
        if (!active) return;
        console.error("Dashboard fetch error:", globalErr);
        setBackendConnected(false);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, user?.id, loadDashboardPayload]);

  if (authLoading) {
    return (
      <div
        className="app-shell"
        data-theme={theme}
        style={{
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          background: "var(--bg)",
        }}
      >
        <LoadingState message="Initializing ProofMesh Security Context..." />
      </div>
    );
  }

  // Public SaaS website & authentication screens when unauthenticated
  if (!isAuthenticated) {
    if (PUBLIC_PAGES.includes(unauthRoute)) {
      return (
        <PublicSite
          page={unauthRoute}
          onNavigatePublic={handleNavigatePublic}
          onOpenAuth={handleOpenAuth}
          protectedNotice={protectedNotice}
        />
      );
    }

    return (
      <div className="app-shell auth-shell" data-theme={theme}>
        {unauthRoute === "login" ? (
          <Login
            defaultMode={authRecoveryMode}
            onSwitchToRegister={() => handleNavigatePublic("register")}
            onBackHome={() => handleNavigatePublic("home")}
            onLoginSuccess={(target) => {
              const dest =
                target === "admin"
                  ? "admin"
                  : PRIVATE_PAGES.includes(intendedPage)
                  ? intendedPage
                  : target || "overview";
              handleNavigate(dest);
            }}
            onForgotPassword={(mode) => {
              setAuthRecoveryMode(mode || "user");
              handleNavigatePublic("forgot-password");
            }}
          />
        ) : unauthRoute === "register" ? (
          <Register
            onSwitchToLogin={() => handleNavigatePublic("login")}
            onBackHome={() => handleNavigatePublic("home")}
            onLoginSuccess={(target) => {
              const dest =
                target === "admin"
                  ? "admin"
                  : PRIVATE_PAGES.includes(intendedPage)
                  ? intendedPage
                  : target || "overview";
              handleNavigate(dest);
            }}
          />
        ) : unauthRoute === "forgot-password" ? (
          <ForgotPassword
            mode={authRecoveryMode}
            onBackHome={() => handleNavigatePublic("home")}
            onBackToLogin={(mode) => {
              if (mode) setAuthRecoveryMode(mode);
              handleNavigatePublic("login");
            }}
          />
        ) : (
          <ResetPassword
            defaultMode={authRecoveryMode}
            onBackHome={() => handleNavigatePublic("home")}
            onBackToLogin={(mode) => {
              if (mode) setAuthRecoveryMode(mode);
              handleNavigatePublic("login");
            }}
          />
        )}
      </div>
    );
  }

  // Protected authenticated workspace renderer
  const renderActivePage = () => {
    switch (activePage) {
      case "overview":
        return (
          <Overview
            dashboardData={dashboardData}
            isLoading={loading}
            error={errors.length > 0 ? `Failed components: ${errors.join(", ")}` : null}
            onRefresh={fetchAllData}
            onNavigate={handleNavigate}
          />
        );

      case "sources":
        return (
          <DataSourcesWorkspace
            activeTab={subTabs.sources}
            onTabChange={(nextTab) =>
              setSubTabs((prev) => ({ ...prev, sources: nextTab }))
            }
            workflowData={dashboardData.workflow}
            integrityData={dashboardData.integrity}
            isLoading={loading}
            error={errors.includes("Workflow graph") ? "Data sources unavailable." : null}
            onRefresh={fetchAllData}
            onNavigate={handleNavigate}
            onImpactWithDataset={navigateToImpactWithPreset}
            onRunWorkflowWithDataset={navigateToWorkflowWithDataset}
          />
        );

      case "workflows":
        return (
          <WorkflowsWorkspace
            activeTab={subTabs.workflows}
            onTabChange={(nextTab) =>
              setSubTabs((prev) => ({ ...prev, workflows: nextTab }))
            }
            onNavigate={handleNavigate}
            initialDatasetId={workflowDatasetId}
            onWorkflowComplete={() => fetchAllData()}
          />
        );

      case "workflow":
        return (
          <WorkflowExplorer
            workflowData={dashboardData.workflow}
            isLoading={loading}
            error={errors.includes("Workflow graph") ? "Workflow graph API offline." : null}
            onRefresh={fetchAllData}
            onNavigateToImpact={navigateToImpactWithPreset}
            onNavigate={handleNavigate}
          />
        );

      case "integrity-trust":
        return (
          <IntegrityTrustWorkspace
            activeTab={subTabs["integrity-trust"]}
            onTabChange={(nextTab) =>
              setSubTabs((prev) => ({ ...prev, "integrity-trust": nextTab }))
            }
            integrityData={dashboardData.integrity}
            trustData={dashboardData.trust}
            isLoading={loading}
            integrityError={errors.includes("Integrity status") ? "Integrity endpoint error." : null}
            trustError={errors.includes("Trust score") ? "Trust scoring engine error." : null}
            onRefresh={fetchAllData}
            onNavigate={handleNavigate}
          />
        );

      case "impact":
        return (
          <ImpactAnalysis
            key={impactPreset ? `${impactPreset.node_type}_${impactPreset.node_id}` : "default"}
            workflowData={dashboardData.workflow}
            initialSelection={impactPreset}
          />
        );

      case "settings":
        return (
          <Settings
            activeTab={subTabs.settings}
            onTabChange={(nextTab) =>
              setSubTabs((prev) => ({ ...prev, settings: nextTab }))
            }
            healthData={dashboardData.health}
            workflowData={dashboardData.workflow}
            integrityData={dashboardData.integrity}
            onRefreshHealth={fetchAllData}
          />
        );

      case "admin":
        if (user?.role !== "admin") {
          return (
            <div className="page-container" style={{ textAlign: "center", padding: "64px 20px" }}>
              <div
                style={{
                  width: 56,
                  height: 56,
                  borderRadius: "50%",
                  background: "rgba(239, 68, 68, 0.12)",
                  color: "#ef4444",
                  display: "grid",
                  placeItems: "center",
                  margin: "0 auto 16px",
                }}
              >
                <Lock size={28} />
              </div>
              <h2 style={{ fontSize: "20px", fontWeight: 750, color: "var(--text)", margin: 0 }}>
                Administrator Privileges Required (HTTP 403)
              </h2>
              <p style={{ color: "var(--muted)", maxWidth: 460, margin: "8px auto 20px", fontSize: "13px" }}>
                Your account ({user?.username || "Guest"}) possesses standard operator privileges and is not authorized to access the Owner Admin Console.
              </p>
              <button
                type="button"
                className="button button-primary"
                onClick={() => handleNavigate("overview")}
              >
                Return to Overview
              </button>
            </div>
          );
        }
        return <AdminDashboard />;

      case "reports":
        return <Reports onNavigate={handleNavigate} />;

      default:
        return (
          <Overview
            dashboardData={dashboardData}
            isLoading={loading}
            onRefresh={fetchAllData}
            onNavigate={handleNavigate}
          />
        );
    }
  };

  return (
    <div className="app-shell" data-theme={theme}>
      <Sidebar
        activePage={activePage}
        onNavigate={handleNavigate}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        backendConnected={backendConnected}
      />

      <main className="main-area">
        <Topbar
          activePage={activePage}
          onOpenSidebar={() => setSidebarOpen(true)}
          onRefresh={fetchAllData}
          isLoading={loading}
          backendConnected={backendConnected}
          lastSynced={lastSynced}
        />

        <div className="page-content">
          <Suspense fallback={<LoadingState message="Loading ProofMesh workspace module..." />}>
            {renderActivePage()}
          </Suspense>

          <footer
            className="app-footer"
            style={{
              marginTop: "56px",
              paddingTop: "24px",
              borderTop: "1px solid var(--border)",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "12px",
              fontSize: "12px",
              color: "var(--subtle)",
            }}
          >
            <span>ProofMesh · Cryptographically Verifiable AI Agent Provenance Framework</span>
            <span>Enterprise Security Dashboard · 2026</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <MainDashboard />
      </AuthProvider>
    </ThemeProvider>
  );
}
