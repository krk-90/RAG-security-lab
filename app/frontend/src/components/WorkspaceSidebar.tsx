import type { LucideIcon } from "lucide-react";
import { LogOut, ShieldCheck } from "lucide-react";

export type WorkspacePage = "Overview" | "Documents" | "RAG Chat" | "Security" | "Evaluation" | "Activity";
export type WorkspaceNavItem = { name: WorkspacePage; icon: LucideIcon };

type WorkspaceSidebarProps = {
  items: WorkspaceNavItem[];
  page: WorkspacePage;
  email: string;
  controlCount: number;
  onNavigate: (page: WorkspacePage) => void;
  onSignOut: () => void;
};

export default function WorkspaceSidebar({ items, page, email, controlCount, onNavigate, onSignOut }: WorkspaceSidebarProps) {
  return (
    <aside className="sidebar" aria-label="Workspace navigation">
      <div className="brand"><div className="logo"><ShieldCheck /></div><div><b>RAG Security Lab</b><small>SECURITY WORKBENCH</small></div></div>
      <small className="kicker">WORKSPACE</small>
      {items.map(({ name, icon: Icon }) => (
        <button key={name} className={`nav ${page === name ? "selected" : ""}`} onClick={() => onNavigate(name)} aria-current={page === name ? "page" : undefined}>
          <Icon size={17} />{name}
        </button>
      ))}
      <div className="side-bottom">
        <div className="online"><i />{controlCount ? `${controlCount} API controls reported` : "Security status not loaded"}</div>
        <div className="user">
          <span>{(email || "U")[0].toUpperCase()}</span>
          <div><b>{email}</b><small>Authenticated account</small></div>
          <button onClick={onSignOut} title="Sign out" aria-label="Sign out"><LogOut size={16} /></button>
        </div>
      </div>
    </aside>
  );
}
