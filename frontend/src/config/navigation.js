import {
  LayoutDashboard,
  PlayCircle,
  History,
  UploadCloud,
  GitBranch,
  ShieldCheck,
  Shield,
  Network,
  Activity,
  FileText,
  Settings,
  Users,
  FileSearch,
  Table2,
} from "lucide-react";

export const BASE_NAVIGATION_ITEMS = [
  { id: "overview", label: "Dashboard", icon: LayoutDashboard },
  { id: "analyzer", label: "Provenance Analyzer", icon: FileSearch },
  { id: "create-workflow", label: "AI Workflow & ML", icon: PlayCircle },
  { id: "datasets", label: "Dataset Explorer", icon: Table2 },
  { id: "history", label: "Workflow History", icon: History },
  { id: "workflow", label: "Provenance Graph", icon: GitBranch },
  { id: "integrity", label: "Integrity Verification", icon: ShieldCheck },
  { id: "trust", label: "Trust Assessment", icon: Shield },
  { id: "impact", label: "Impact Analysis", icon: Network },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "upload", label: "Agent Log Uploads", icon: UploadCloud },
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
