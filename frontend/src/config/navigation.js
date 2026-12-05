import {
  LayoutDashboard,
  PlayCircle,
  History,
  UploadCloud,
  Bot,
  GitBranch,
  ShieldCheck,
  Shield,
  Network,
  Database,
  Activity,
  FileText,
  Settings,
  Users,
} from "lucide-react";

export const BASE_NAVIGATION_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "create-workflow", label: "Run Workflow", icon: PlayCircle },
  { id: "history", label: "Workflow History", icon: History },
  { id: "upload", label: "Upload Center", icon: UploadCloud },
  { id: "agent-explorer", label: "Agent Explorer", icon: Bot },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "workflow", label: "Workflow Explorer", icon: GitBranch },
  { id: "integrity", label: "Integrity Center", icon: ShieldCheck },
  { id: "trust", label: "Trust Analytics", icon: Shield },
  { id: "impact", label: "Impact Analysis", icon: Network },
  { id: "sources", label: "Data Sources", icon: Database },
  { id: "health", label: "System Health", icon: Activity },
  { id: "settings", label: "Settings", icon: Settings },
];

export const ADMIN_NAVIGATION_ITEM = {
  id: "admin",
  label: "Admin Console",
  icon: Users,
  badge: "Admin",
};

export const NAVIGATION_ITEMS = [
  ...BASE_NAVIGATION_ITEMS,
  ADMIN_NAVIGATION_ITEM,
];
