import { UploadCloud } from "lucide-react";
import type { WorkspacePage } from "./WorkspaceSidebar";

const descriptions: Record<WorkspacePage, string> = {
  Overview: "Monitor your retrieval pipeline and security controls.",
  Documents: "Manage the files indexed in your private knowledge base.",
  "RAG Chat": "Ask questions and return to saved conversations.",
  Security: "Review active defensive controls and experiments.",
  Evaluation: "Measure retrieval, answer behavior, and security outcomes.",
  Activity: "Review document and chat events for your account.",
};

type WorkspaceHeaderProps = {
  page: WorkspacePage;
  apiState: "idle" | "online" | "offline";
  uploading: boolean;
  onUpload: (event: React.ChangeEvent<HTMLInputElement>) => void;
};

export default function WorkspaceHeader({ page, apiState, uploading, onUpload }: WorkspaceHeaderProps) {
  const connectionLabel = apiState === "online" ? "API responding" : apiState === "offline" ? "API unavailable" : "API not checked";
  return (
    <>
      <header className="workspace-header"><span>Workspace / <b>{page}</b></span><div className={`workspace-status ${apiState}`}><i />{connectionLabel}</div></header>
      <div className="heading">
        <div><small className="kicker">RAG SECURITY PLATFORM</small><h1>{page}</h1><p>{descriptions[page]}</p></div>
        <label className="primary upload"><UploadCloud size={16} />{uploading ? "Uploading…" : "Upload document"}<input type="file" accept=".pdf,.txt,.docx,.xlsx,.png" onChange={onUpload} disabled={uploading} /></label>
      </div>
    </>
  );
}
