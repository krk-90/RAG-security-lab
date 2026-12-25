import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { FileText, Trash2 } from "lucide-react";

export type DocumentItem = { id: string; name: string; preview: string; chunks: number };

export function Stat({ icon: Icon, label, value, hint }: { icon: LucideIcon; label: string; value: ReactNode; hint: string }) {
  return <div className="stat"><div><Icon size={18} /></div><strong>{value}</strong><b>{label}</b><small>{hint}</small></div>;
}

export function Panel({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return <section className="panel"><div className="panel-head"><div><h2>{title}</h2><p>{subtitle}</p></div></div>{children}</section>;
}

export function DocList({ docs, deletingId, onDelete }: { docs: DocumentItem[]; deletingId: string | null; onDelete: (document: DocumentItem) => void }) {
  if (!docs.length) return <div className="empty"><FileText /><b>No documents yet</b><p>Upload a PDF, TXT, DOCX, XLSX, or PNG.</p></div>;
  return <div>{docs.map((document) => <div className="doc" key={document.id}>
    <FileText size={17} /><div><b>{document.name}</b><small>{document.preview}</small></div><em>{document.chunks} chunks</em>
    <button className="icon-button danger" onClick={() => onDelete(document)} disabled={deletingId === document.id} title={`Delete ${document.name}`}><Trash2 size={15} /></button>
  </div>)}</div>;
}

