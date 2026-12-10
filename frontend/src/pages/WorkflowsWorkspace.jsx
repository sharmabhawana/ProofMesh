import { PlayCircle, History, Bot } from "lucide-react";
import CreateWorkflow from "./CreateWorkflow";
import WorkflowHistory from "./WorkflowHistory";
import AgentDataExplorer from "./AgentDataExplorer";

const TABS = [
  { id: "run", label: "Execute AI Workflow & ML", icon: PlayCircle },
  { id: "history", label: "Workflow History", icon: History },
  { id: "events", label: "Agent Event Trace", icon: Bot },
];

export default function WorkflowsWorkspace({
  activeTab = "run",
  onTabChange,
  onNavigate,
  initialDatasetId = null,
  onWorkflowComplete,
}) {
  const currentTab = TABS.some((t) => t.id === activeTab) ? activeTab : "run";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      <div
        role="tablist"
        aria-label="AI Workflows sections"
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

      {currentTab === "run" && (
        <CreateWorkflow
          onNavigate={onNavigate}
          initialDatasetId={initialDatasetId}
          onWorkflowComplete={onWorkflowComplete}
        />
      )}

      {currentTab === "history" && <WorkflowHistory onNavigate={onNavigate} />}

      {currentTab === "events" && <AgentDataExplorer />}
    </div>
  );
}
