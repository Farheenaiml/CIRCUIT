import { NavLink } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Boxes, ChevronsLeft, FileText, FlaskConical, FolderSearch, LayoutDashboard, LogOut, Settings, UploadCloud, type LucideIcon,
} from "lucide-react";
import { useUI } from "@/store/ui";
import { cn } from "@/lib/utils";
import { getAuthMode, getAuthToken, signOut } from "@/lib/api";

interface NavItem { to: string; label: string; icon: LucideIcon; phase?: number }

const GROUPS: { title: string; items: NavItem[] }[] = [
  { title: "Operate", items: [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/assets", label: "Assets", icon: Boxes },
    { to: "/upload", label: "Ingestion", icon: UploadCloud },
  ] },
  { title: "Investigate", items: [
    { to: "/investigations", label: "Investigations", icon: FolderSearch },
    { to: "/benchmark", label: "Fault Injection Lab", icon: FlaskConical, phase: 8 },
    { to: "/reports", label: "Reports", icon: FileText, phase: 8 },
  ] },
  { title: "System", items: [{ to: "/settings", label: "Settings", icon: Settings }] },
];

export function Logo({ collapsed = false }: { collapsed?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="6" fill="#1C1C1F" stroke="#303034" />
        <path d="M4 17h6l3-8 5 15 3-7h7" fill="none" stroke="#F5F5F4" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {!collapsed && <span className="font-mono text-[13px] font-semibold tracking-[0.28em] text-fg">CIRCUIT</span>}
    </span>
  );
}

export function Sidebar() {
  const collapsed = useUI((s) => s.sidebarCollapsed);
  const toggle = useUI((s) => s.toggleSidebar);
  const hasSession = Boolean(getAuthToken());
  return (
    <motion.aside
      data-testid="sidebar"
      animate={{ width: collapsed ? 64 : 240 }}
      transition={{ type: "spring", stiffness: 380, damping: 38 }}
      className="sticky top-0 z-30 flex h-screen shrink-0 flex-col border-r border-line bg-surface"
    >
      <div className="flex h-14 items-center border-b border-line px-4">
        <NavLink to="/" data-testid="sidebar-logo-link" aria-label="CIRCUIT home"><Logo collapsed={collapsed} /></NavLink>
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto overflow-x-hidden px-2.5 py-5" aria-label="Primary">
        {GROUPS.map((g) => (
          <div key={g.title}>
            {!collapsed && <div className="eyebrow mb-2 px-2.5">{g.title}</div>}
            <ul className="space-y-0.5">
              {g.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    title={collapsed ? item.label : undefined}
                    data-testid={`nav-${item.to.slice(1)}`}
                    className={({ isActive }) => cn(
                      "relative flex h-9 items-center gap-3 rounded-md px-2.5 text-[13.5px] transition-colors",
                      isActive ? "text-fg" : "text-fg2 hover:bg-card hover:text-fg",
                    )}
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && <motion.span layoutId="nav-active" className="absolute inset-0 rounded-md bg-elevated" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
                        <item.icon className="relative h-4 w-4 shrink-0" />
                        {!collapsed && <span className="relative flex-1 truncate">{item.label}</span>}
                        {!collapsed && item.phase && <span className="relative font-mono text-[10px] text-muted">P{item.phase}</span>}
                      </>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="border-t border-line p-2.5">
        {hasSession && <button
          type="button"
          onClick={signOut}
          title={collapsed ? (getAuthMode() === "demo" ? "Exit demo" : "Sign out") : undefined}
          aria-label={getAuthMode() === "demo" ? "Exit demo" : "Sign out"}
          data-testid="sign-out-button"
          className="mb-1 flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[13px] text-muted hover:bg-card hover:text-fg"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && (getAuthMode() === "demo" ? "Exit demo" : "Sign out")}
        </button>}
        <button
          type="button"
          onClick={toggle}
          data-testid="sidebar-collapse-toggle"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[13px] text-muted hover:bg-card hover:text-fg"
        >
          <motion.span animate={{ rotate: collapsed ? 180 : 0 }}><ChevronsLeft className="h-4 w-4" /></motion.span>
          {!collapsed && "Collapse"}
        </button>
      </div>
    </motion.aside>
  );
}
