import { FileSearch, Table2, UploadCloud, Database } from "lucide-react";
import ProvenanceAnalyzer from "./ProvenanceAnalyzer";
import DatasetExplorer from "./DatasetExplorer";
import UploadCenter from "./UploadCenter";
import DataSources from "./DataSources";

const TABS = [
  { id: "analyzer", label: "Analyze & Upload", icon: FileSearch },
  { id: "datasets", label: "Datasets", icon: Table2 },
  { id: "upload", label: "Upload Logs & Compare", icon: UploadCloud },
  { id: "entities", label: "Graph Registry", icon: Database },
];

export default function DataSourcesWorkspace({
  activeTab = "analyzer",
  onTabChange,
  workflowData,
  integrityData,
  isLoading,
  error,
  onRefresh,
  onNavigate,
  onImpactWithDataset,
  onRunWorkflowWithDataset,
}) {
  const currentTab = TABS.some((t) => t.id === activeTab) ? activeTab : "analyzer";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      <div
        role="tablist"
        aria-label="Data Sources sections"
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

      {currentTab === "analyzer" && (
        <ProvenanceAnalyzer
          onNavigate={onNavigate}
          onImpactWithDataset={onImpactWithDataset}
          onRunWorkflowWithDataset={onRunWorkflowWithDataset}
        />
      )}

      {currentTab === "datasets" && (
        <DatasetExplorer
          onNavigate={onNavigate}
          onImpactWithDataset={onImpactWithDataset}
          onRunWorkflowWithDataset={onRunWorkflowWithDataset}
        />
      )}

      {currentTab === "upload" && (
        <UploadCenter
          onNavigate={onNavigate}
          onSelectUploadForGraph={() => onNavigate && onNavigate("workflow")}
        />
      )}

      {currentTab === "entities" && (
        <DataSources
          workflowData={workflowData}
          integrityData={integrityData}
          isLoading={isLoading}
          error={error}
          onRefresh={onRefresh}
        />
      )}
    </div>
  );
}
