import { Menu, Moon, Sun, RefreshCw, ShieldCheck } from "lucide-react";
import { useTheme } from "../context/useTheme";
import { useAuth } from "../context/useAuth";
import { NAVIGATION_ITEMS } from "../config/navigation";

export default function Topbar({
  activePage,
  onOpenSidebar,
  onRefresh,
  isLoading,
  backendConnected = true,
  lastSynced = null,
}) {
  const { theme, toggleTheme } = useTheme();
  const { user } = useAuth();

  const currentNav =
    NAVIGATION_ITEMS.find((item) => item.id === activePage) || {
      label: "Dashboard",
    };

  // Pages that manage their own dedicated directory/table refresh controls
  const hasDedicatedRefresh = ["admin", "upload", "history", "reports", "agent-explorer", "workflow"].includes(activePage);

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          className="icon-button mobile-menu"
          onClick={onOpenSidebar}
          aria-label="Open navigation menu"
        >
          <Menu size={20} />
        </button>
        <div>
          <div className="breadcrumb">
            <span>ProofMesh</span>
            <span style={{ margin: "0 6px", color: "var(--subtle)" }}>/</span>
            <span style={{ color: "var(--accent)", fontWeight: 600 }}>
              {currentNav.label}
            </span>
          </div>
          <h2 style={{ fontSize: "19px", fontWeight: 700, margin: 0 }}>
            {currentNav.label}
          </h2>
        </div>
      </div>

      <div className="topbar-actions">
        {/* Backend Connectivity Status */}
        <div
          className={`connection-pill ${
            !backendConnected ? "has-error" : ""
          }`}
          title={
            backendConnected
              ? "FastAPI backend connected"
              : "Backend unavailable"
          }
        >
          <span
            className={`mini-dot ${
              isLoading
                ? "warning"
                : backendConnected
                ? "online"
                : "warning"
            }`}
          />
          <span>
            {isLoading
              ? "Syncing"
              : backendConnected
              ? "API Connected"
              : "API Disconnected"}
          </span>
        </div>

        {/* Theme Toggle */}
        <button
          className="icon-button theme-button"
          onClick={toggleTheme}
          title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          aria-label="Toggle theme"
        >
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>

        {/* Refresh Telemetry Button (hidden on views with dedicated Refresh controls) */}
        {!hasDedicatedRefresh && (
          <button
            className="refresh-button"
            onClick={onRefresh}
            disabled={isLoading}
            title={
              lastSynced
                ? `Sync provenance telemetry (Last synced: ${lastSynced.toLocaleTimeString()})`
                : "Sync provenance telemetry from backend"
            }
          >
            <RefreshCw size={16} className={isLoading ? "spin" : ""} />
            <span>{isLoading ? "Syncing..." : "Sync Telemetry"}</span>
          </button>
        )}

        {/* User Badge */}
        {user && (
          <div
            className="user-badge-top"
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              padding: "6px 12px",
              borderRadius: "20px",
              background: "var(--panel-soft)",
              border: "1px solid var(--border)",
              fontSize: "12px",
              fontWeight: 600,
            }}
          >
            <ShieldCheck size={16} style={{ color: "var(--accent)" }} />
            <span>{user.username}</span>
          </div>
        )}
      </div>
    </header>
  );
}

