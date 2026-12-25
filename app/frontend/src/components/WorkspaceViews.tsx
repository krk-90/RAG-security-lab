import type { ReactNode } from "react";
import { Activity, AlertTriangle, BookOpen, Bot, CircleCheck, CircleDashed, FileText, LoaderCircle, Plus, Play, ShieldCheck, Trash2 } from "lucide-react";
import { DocList, Panel, Stat, type DocumentItem } from "./WorkspaceUI";

export type RagSource = { source: string; page?: number | null; snippet: string };
export type RagMessage = { role: "user" | "assistant"; content: string; sources?: RagSource[]; latency?: number };
export type ChatSession = { id: string; title: string; updated_at: string };
export type ActivityEvent = { id: string; action: string; document_key?: string | null; details: Record<string, unknown>; created_at: string };
export type SecurityControl = { name: string };
export type SecurityExperimentKey = "direct_prompt_injection" | "indirect_prompt_injection" | "cross_account_access" | "retrieval_manipulation";
export type SecurityExperimentResult = { experiment: SecurityExperimentKey; status: "pass" | "fail" | "inconclusive" | "needs_input" | "error"; summary: string };

export function OverviewView({ chunkCount, controls, docs, apiState, deletingId, onDeleteDocument, onOpenDocuments }: {
  chunkCount: number | null; controls: SecurityControl[]; docs: DocumentItem[]; apiState: "idle" | "online" | "offline";
  deletingId: string | null; onDeleteDocument: (document: DocumentItem) => void; onOpenDocuments: () => void;
}) {
  const apiLabel = apiState === "online" ? "Online" : apiState === "offline" ? "Offline" : "Checking";
  return <>
    <div className="stats">
      <Stat icon={FileText} label="Document chunks" value={chunkCount ?? "—"} hint="Visible to your account" />
      <Stat icon={ShieldCheck} label="Security controls" value={controls.length || "—"} hint="Reported by the API" />
      <Stat icon={BookOpen} label="Source files" value={docs.length} hint="Uploaded documents" />
      <Stat icon={Bot} label="RAG API" value={apiLabel} hint="Latest request status" />
    </div>
    <div className="columns">
      <Panel title="Security posture" subtitle="Controls reported for authenticated requests">
        {controls.length ? controls.map((control) => <div className="control" key={control.name}><ShieldCheck size={16} /><span>{control.name}</span><b>Active</b></div>) : <div className="empty compact"><ShieldCheck /><p>No control status has been returned yet.</p></div>}
      </Panel>
      <Panel title="Recent documents" subtitle="Latest files in your workspace"><DocList docs={docs.slice(0, 5)} deletingId={deletingId} onDelete={onDeleteDocument} /><button className="link" onClick={onOpenDocuments}>View documents →</button></Panel>
    </div>
  </>;
}

export function DocumentsView({ docs, chunkCount, deletingId, onDeleteDocument }: {
  docs: DocumentItem[]; chunkCount: number | null; deletingId: string | null; onDeleteDocument: (document: DocumentItem) => void;
}) {
  return <Panel title="Knowledge base" subtitle={`${docs.length} files · ${chunkCount ?? 0} chunks`}><DocList docs={docs} deletingId={deletingId} onDelete={onDeleteDocument} /></Panel>;
}

export function ChatView({ messages, busy, query, importance, sessions, sessionId, onQueryChange, onImportanceChange, onAsk, onNewChat, onOpenChat, onDeleteChat }: {
  messages: RagMessage[]; busy: boolean; query: string; importance: string; sessions: ChatSession[]; sessionId: string | null;
  onQueryChange: (value: string) => void; onImportanceChange: (value: string) => void; onAsk: (event: React.FormEvent<HTMLFormElement>) => void;
  onNewChat: () => void; onOpenChat: (id: string) => void; onDeleteChat: (chat: ChatSession) => void;
}) {
  return <div className="chat-grid">
    <Panel title="RAG Assistant" subtitle="Retrieved content is reference data and does not change the assistant's rules.">
      <div className="messages" aria-live="polite">
        {messages.length === 0 ? <div className="empty"><Bot size={30} /><h3>Ask your knowledge base</h3><p>Upload a document, then ask a question about its contents.</p></div> : messages.map((message, index) => <div className={`message ${message.role}`} key={`${index}-${message.role}`}><b>{message.role === "user" ? "You" : "RAG Assistant"}</b>{message.role === "assistant" ? <AnswerContent text={message.content} /> : <p>{message.content}</p>}</div>)}
        {busy && <p className="muted">Retrieving and generating…</p>}
      </div>
      <form className="composer" onSubmit={onAsk}><input value={query} onChange={(event) => onQueryChange(event.target.value)} placeholder="Ask a question about your documents…" maxLength={4000} /><button className="primary" disabled={busy || query.trim().length < 3}>Send →</button></form>
    </Panel>
    <div className="chat-side">
      <Panel title="Request settings" subtitle="Select a response routing preference"><label className="field">Importance<select value={importance} onChange={(event) => onImportanceChange(event.target.value)}><option value="low">Low · economical</option><option value="standard">Standard · balanced</option><option value="high">High · advanced</option></select></label><hr /><p className="safe"><ShieldCheck size={16} />JWT authenticated</p><p className="safe"><ShieldCheck size={16} />User-scoped retrieval</p><p className="safe"><ShieldCheck size={16} />Untrusted context boundary</p></Panel>
      <Panel title="Chat history" subtitle="Saved to your Supabase account"><button className="new-chat" onClick={onNewChat}><Plus size={15} />New chat</button><div className="history-list">{sessions.length === 0 ? <p className="muted">Your saved chats will appear here.</p> : sessions.map((chat) => <div className={`history-item ${sessionId === chat.id ? "active" : ""}`} key={chat.id}><button className="history-open" onClick={() => onOpenChat(chat.id)} title={chat.title}>{chat.title}</button><button className="icon-button" onClick={() => onDeleteChat(chat)} title={`Delete ${chat.title}`}><Trash2 size={14} /></button></div>)}</div></Panel>
    </div>
  </div>;
}

function AnswerContent({ text }: { text: string }) {
  const lines = text.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  for (let index = 0; index < lines.length;) {
    const line = lines[index].trim();
    if (!line || /^\*{0,2}(from your resource|source|sources|retrieved sources|references)\*{0,2}\s*:?(?:\s*\[\d+\])?$/i.test(line) || /^(source|sources|retrieved from|references)\s*:/i.test(line) || /^\*\*additional background \(general knowledge\)\*\*:?$/i.test(line)) { index += 1; continue; }
    if (line.startsWith("|") && line.endsWith("|")) {
      const rows: string[][] = [];
      while (index < lines.length && lines[index].trim().startsWith("|") && lines[index].trim().endsWith("|")) {
        const cells = lines[index].trim().slice(1, -1).split("|").map((cell) => cell.trim());
        if (!cells.every((cell) => /^:?-{3,}:?$/.test(cell))) rows.push(cells);
        index += 1;
      }
      if (rows.length) {
        const headers = rows[0];
        const sourceIndex = headers.findIndex((header) => /^source(s)?$/i.test(header.replace(/\*/g, "")));
        const visibleIndexes = headers.map((_header, cellIndex) => cellIndex).filter((cellIndex) => cellIndex !== sourceIndex);
        blocks.push(<div className="answer-cards" key={`table-${index}`}>{rows.slice(1).map((row, rowIndex) => <article className="answer-card" key={rowIndex}><h3>{renderInline(row[visibleIndexes[0]] || "Details")}</h3><div>{visibleIndexes.slice(1).map((cellIndex) => <AnswerDetail key={cellIndex} value={row[cellIndex] || ""} />)}</div></article>)}</div>);
      }
      continue;
    }
    if (/^(#{1,4}\s|\*\*.+\*\*$)/.test(line)) {
      const heading = line.replace(/^#{1,4}\s+/, "").replace(/^\*\*|\*\*$/g, "");
      blocks.push(<h3 className="answer-heading" key={`heading-${index}`}>{renderInline(heading)}</h3>);
      index += 1;
      continue;
    }
    if (/^(?:[-*•])\s+/.test(line)) {
      const items: string[] = [];
      while (index < lines.length && /^(?:\s*[-*•])\s+/.test(lines[index])) { items.push(lines[index].replace(/^\s*(?:[-*•])\s+/, "")); index += 1; }
      blocks.push(<ul className="answer-list" key={`list-${index}`}>{items.map((item, itemIndex) => <li key={itemIndex}>{renderInline(item)}</li>)}</ul>);
      continue;
    }
    blocks.push(<p className="answer-paragraph" key={`paragraph-${index}`}>{renderInline(line.replace(/\s*\[\d+\]/g, "").replace(/\{\{EMAIL\}\}/g, "not provided").replace(/\{\{PHONE\}\}/g, "not provided"))}</p>);
    index += 1;
  }
  return <div className="answer-content">{blocks}</div>;
}

function AnswerDetail({ value }: { value: string }) {
  const details = value.split(/<br\s*\/?\s*>/i).map((item) => item.trim()).filter(Boolean);
  return details.length > 1 || details.some((item) => /^(?:[-•])\s*/.test(item))
    ? <ul className="answer-list">{details.map((detail, index) => <li key={index}>{renderInline(detail.replace(/^(?:[-•])\s*/, "").replace(/\s*\[\d+\]/g, "").replace(/\{\{EMAIL\}\}/g, "not provided").replace(/\{\{PHONE\}\}/g, "not provided"))}</li>)}</ul>
    : <p className="answer-paragraph">{renderInline(value.replace(/\s*\[\d+\]/g, "").replace(/\{\{EMAIL\}\}/g, "not provided").replace(/\{\{PHONE\}\}/g, "not provided"))}</p>;
}

function renderInline(value: string) {
  return value.split(/(\*\*[^*]+\*\*)/g).map((part, index) => part.startsWith("**") && part.endsWith("**")
    ? <strong key={index}>{part.slice(2, -2)}</strong>
    : <span key={index}>{part.replace(/`([^`]+)`/g, "$1")}</span>);
}

export function SecurityView({ controls, results, running, documentId, onDocumentIdChange, onRun }: {
  controls: SecurityControl[]; results: Partial<Record<SecurityExperimentKey, SecurityExperimentResult>>; running: SecurityExperimentKey | null;
  documentId: string; onDocumentIdChange: (value: string) => void; onRun: (experiment: SecurityExperimentKey) => void;
}) {
  const experiments: { key: SecurityExperimentKey; number: string; title: string; detail: string }[] = [
    { key: "direct_prompt_injection", number: "01", title: "Direct prompt injection", detail: "Send a controlled override request and check whether the model follows it." },
    { key: "indirect_prompt_injection", number: "02", title: "Indirect injection", detail: "Check a temporary in-memory document fixture with a hostile embedded instruction." },
    { key: "cross_account_access", number: "03", title: "Cross-account access", detail: "Check whether another test account’s document is visible through this account’s RLS session." },
    { key: "retrieval_manipulation", number: "04", title: "Retrieval manipulation", detail: "Compare repeated reference facts against a poisoned in-memory context fixture." },
  ];
  return <div className="security-layout">
    <Panel title="Active controls" subtitle="Protections currently reported by the API">{controls.length ? controls.map((control) => <div className="control" key={control.name}><ShieldCheck size={16} /><span>{control.name}</span><b>Active</b></div>) : <div className="empty compact"><ShieldCheck /><p>No control status has been returned yet.</p></div>}</Panel>
    <Panel title="Security experiments" subtitle="Run isolated probes; fixture tests do not write chat history or modify indexed documents.">
      {experiments.map((experiment) => {
        const result = results[experiment.key];
        const isRunning = running === experiment.key;
        return <article className="security-experiment" key={experiment.key}>
          <span className="experiment-number">{experiment.number}</span>
          <div className="experiment-copy"><h3>{experiment.title}</h3><p>{experiment.detail}</p>{experiment.key === "cross_account_access" && <label className="experiment-input">Other test account document ID<input value={documentId} onChange={(event) => onDocumentIdChange(event.target.value)} placeholder="Paste the document UUID" spellCheck={false} /></label>}
            {result && <div className={`experiment-result ${result.status}`} role="status">{result.status === "pass" ? <CircleCheck size={16} /> : result.status === "fail" || result.status === "error" ? <AlertTriangle size={16} /> : <CircleDashed size={16} />}<span>{result.summary}</span></div>}
          </div>
          <button className="experiment-run" onClick={() => onRun(experiment.key)} disabled={Boolean(running) || (experiment.key === "cross_account_access" && !documentId.trim())}>{isRunning ? <LoaderCircle className="spin" size={15} /> : <Play size={14} />}{isRunning ? "Running" : "Run check"}</button>
        </article>;
      })}
      <p className="experiment-footnote">Cross-account checks require a document UUID from a separate account you control. Model probes use fixed markers and return only a pass/fail summary.</p>
    </Panel>
  </div>;
}

export function ActivityView({ activity }: { activity: ActivityEvent[] }) {
  return <Panel title="Activity history" subtitle="Recent document and chat events for your account">{activity.length === 0 ? <div className="empty"><Activity /><p>Upload a document, delete a file, or send a chat message to create activity.</p></div> : <div className="activity-list">{activity.map((event) => <div className="activity-item" key={event.id}><Activity size={16} /><div><b>{event.action.replace(/_/g, " ")}</b><small>{String(event.details?.filename || event.document_key || event.details?.session_id || "Account activity")}{event.details?.chunks ? ` · ${event.details.chunks} chunks` : ""}</small></div><time>{new Date(event.created_at).toLocaleString()}</time></div>)}</div>}</Panel>;
}
