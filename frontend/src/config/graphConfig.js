import {
  Workflow,
  Sparkles,
  Database,
  Wrench,
  ShieldCheck,
  CheckCircle2,
  Clock,
} from "lucide-react";

export const NODE_CONFIG = {
  Agent: {
    border: "#3b82f6",
    bg: "rgba(59, 130, 246, 0.12)",
    text: "#60a5fa",
    badge: "#2563eb",
    icon: ShieldCheck,
    label: "Agent",
  },
  Tool: {
    border: "#8b5cf6",
    bg: "rgba(139, 92, 246, 0.12)",
    text: "#a78bfa",
    badge: "#7c3aed",
    icon: Wrench,
    label: "Tool",
  },
  DataSource: {
    border: "#10b981",
    bg: "rgba(16, 185, 129, 0.12)",
    text: "#34d399",
    badge: "#059669",
    icon: Database,
    label: "Data Source",
  },
  Decision: {
    border: "#f59e0b",
    bg: "rgba(245, 158, 11, 0.12)",
    text: "#fbbf24",
    badge: "#d97706",
    icon: Sparkles,
    label: "Decision",
  },
  Dataset: {
    border: "#06b6d4",
    bg: "rgba(6, 182, 212, 0.12)",
    text: "#22d3ee",
    badge: "#0891b2",
    icon: Database,
    label: "Dataset",
  },
  Workflow: {
    border: "#ec4899",
    bg: "rgba(236, 72, 153, 0.12)",
    text: "#f472b6",
    badge: "#db2777",
    icon: Workflow,
    label: "Workflow",
  },
  Evidence: {
    border: "#14b8a6",
    bg: "rgba(20, 184, 166, 0.12)",
    text: "#2dd4bf",
    badge: "#0d9488",
    icon: CheckCircle2,
    label: "Evidence",
  },
  Model: {
    border: "#6366f1",
    bg: "rgba(99, 102, 241, 0.12)",
    text: "#818cf8",
    badge: "#4f46e5",
    icon: ShieldCheck,
    label: "Model",
  },
  UserRequest: {
    border: "#64748b",
    bg: "rgba(100, 116, 139, 0.12)",
    text: "#94a3b8",
    badge: "#475569",
    icon: Clock,
    label: "User Request",
  },
  ProvenanceEvent: {
    border: "#475569",
    bg: "rgba(71, 85, 105, 0.12)",
    text: "#94a3b8",
    badge: "#334155",
    icon: Clock,
    label: "Event",
  },
};

export const RELATIONSHIP_CONFIG = {
  USED_TOOL: {
    color: "#8b5cf6",
    label: "USED_TOOL",
  },
  RETRIEVED_FROM: {
    color: "#10b981",
    label: "RETRIEVED_FROM",
  },
  INFLUENCED: {
    color: "#f59e0b",
    label: "INFLUENCED",
  },
  MADE_DECISION: {
    color: "#3b82f6",
    label: "MADE_DECISION",
  },
  USED_DATASET: {
    color: "#06b6d4",
    label: "USED_DATASET",
  },
  ORIGINATED_FROM: {
    color: "#10b981",
    label: "ORIGINATED_FROM",
  },
  PROVIDED_BY: {
    color: "#10b981",
    label: "PROVIDED_BY",
  },
  GENERATED_EVIDENCE: {
    color: "#14b8a6",
    label: "GENERATED_EVIDENCE",
  },
  EXECUTED: {
    color: "#ec4899",
    label: "EXECUTED",
  },
  SUBMITTED: {
    color: "#64748b",
    label: "SUBMITTED",
  },
  FOLLOWED_BY: {
    color: "#475569",
    label: "FOLLOWED_BY",
  },
  TRANSFORMED_FROM: {
    color: "#06b6d4",
    label: "TRANSFORMED_FROM",
  },
};
