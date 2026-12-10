import {
  LayoutDashboard,
  PlayCircle,
  GitBranch,
  ShieldCheck,
  Network,
  Database,
  FileText,
  Settings,
  Users,
} from "lucide-react";

export const BASE_NAVIGATION_ITEMS = [
  { id: "overview", label: "Dashboard", icon: LayoutDashboard },
  { id: "sources", label: "Data Sources", icon: Database },
  { id: "workflows", label: "AI Workflows", icon: PlayCircle },
  { id: "workflow", label: "Provenance Explorer", icon: GitBranch },
  { id: "integrity-trust", label: "Integrity & Trust", icon: ShieldCheck },
  { id: "impact", label: "Impact Analysis", icon: Network },
  { id: "reports", label: "Reports", icon: FileText },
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
