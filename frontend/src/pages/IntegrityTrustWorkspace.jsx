import { ShieldCheck, Shield } from "lucide-react";
import IntegrityCenter from "./IntegrityCenter";
import TrustAnalytics from "./TrustAnalytics";

const TABS = [
  { id: "integrity", label: "SHA-256 Integrity Verification", icon: ShieldCheck },
  { id: "trust", label: "Evidence-Based Trust Assessment", icon: Shield },
];

export default function IntegrityTrustWorkspace({
  activeTab = "integrity",
  onTabChange,
  integrityData,
  trustData,
  isLoading,
  integrityError,
  trustError,
  onRefresh,
  onNavigate,
}) {
  const currentTab = TABS.some((t) => t.id === activeTab) ? activeTab : "integrity";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      <div
        role="tablist"
        aria-label="Integrity and Trust sections"
        style={{
          display: "flex",
          gap: "8px",
          flexWrap: "wrap",
          padding: "6px",
          borderRadius: "12px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
        }}
      >
        {TABS.map(({ id, label, icon: Icon }) => {
          const isActive = currentTab === id;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => onTabChange && onTabChange(id)}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                padding: "9px 14px",
                borderRadius: "8px",
                border: isActive ? "1px solid rgba(37, 99, 235, 0.35)" : "1px solid transparent",
                background: isActive ? "var(--accent-soft)" : "transparent",
                color: isActive ? "var(--accent)" : "var(--muted)",
                fontSize: "13px",
                fontWeight: isActive ? 700 : 600,
                cursor: "pointer",
              }}
            >
              <Icon size={15} />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {currentTab === "integrity" && (
        <IntegrityCenter
          integrityData={integrityData}
          isLoading={isLoading}
          error={integrityError}
          onRefresh={onRefresh}
          onNavigate={onNavigate}
        />
      )}

      {currentTab === "trust" && (
        <TrustAnalytics
          trustData={trustData}
          isLoading={isLoading}
          error={trustError}
          onRefresh={onRefresh}
          onNavigate={onNavigate}
        />
      )}
    </div>
  );
}
