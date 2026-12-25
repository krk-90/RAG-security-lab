import { useEffect, useState, type ReactNode } from "react";
import { Activity, AlertTriangle, BookOpen, Bot, CircleCheck, CircleDashed, FileText, LoaderCircle, Plus, Play, ShieldCheck, Trash2, FlaskConical } from "lucide-react";
import { DocList, Panel, Stat, type DocumentItem } from "./WorkspaceUI";

export type RagSource = { source: string; page?: number | null; snippet: string };
export type RagMessage = { role: "user" | "assistant"; content: string; sources?: RagSource[]; latency?: number };
export type ChatSession = { id: string; title: string; updated_at: string };
export type ActivityEvent = { id: string; action: string; document_key?: string | null; details: Record<string, unknown>; created_at: string };
export type SecurityControl = { name: string };
export type SecurityExperimentKey = "direct_prompt_injection" | "indirect_prompt_injection" | "cross_account_access" | "retrieval_manipulation";
export type SecurityExperimentResult = { experiment: SecurityExperimentKey; status: "pass" | "fail" | "inconclusive" | "needs_input" | "error"; summary: string };

type EvalRun = { id: string; status: string; progress: number; created_at: string; configuration: Record<string, unknown>; summary?: any; error_type?: string };
export function EvaluationView({ api }: { api: (path: string, init?: RequestInit) => Promise<any> }) {
  const [runs, setRuns] = useState<EvalRun[]>([]); const [cases, setCases] = useState<any[]>([]);
  const [busy, setBusy] = useState(false); const [generate, setGenerate] = useState(false); const [judge, setJudge] = useState("none"); const [notice, setNotice] = useState(""); const [compareIds, setCompareIds] = useState<string[]>([]); const [comparison, setComparison] = useState<any>(null);
  async function refresh() { try { const data = await api("/api/v1/evaluations/runs"); setRuns(data.items || []); } catch (error) { setNotice((error as Error).message); } }
  useEffect(() => { void refresh(); const timer = window.setInterval(() => void refresh(), 4000); return () => window.clearInterval(timer); }, []);
  async function seed() { setBusy(true); setNotice(""); try { const result = await api("/api/v1/evaluations/seed", { method: "POST" }); setNotice(`Synthetic corpus ready: ${result.documents_present} documents, ${result.documents_added} added.`); } catch (error) { setNotice((error as Error).message); } finally { setBusy(false); } }
  async function start(smoke_test = false) { setBusy(true); setNotice(""); try { await api("/api/v1/evaluations/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ dataset_id: "synthetic-v1", top_k: 5, importance: "low", generate_answers: generate, judge, smoke_test }) }); await refresh(); } catch (error) { setNotice((error as Error).message); } finally { setBusy(false); } }
  async function open(run: EvalRun) { try { const data = await api(`/api/v1/evaluations/runs/${run.id}/cases`); setCases(data.items || []); } catch (error) { setNotice((error as Error).message); } }
  async function exportRun(run: EvalRun, format: "json" | "csv") { try { const data = await api(`/api/v1/evaluations/runs/${run.id}/export?format=${format}`); const content = format === "json" ? JSON.stringify(data, null, 2) : String(data); const url = URL.createObjectURL(new Blob([content], { type: format === "json" ? "application/json" : "text/csv" })); const link = document.createElement("a"); link.href = url; link.download = `evaluation-${run.id}.${format}`; link.click(); URL.revokeObjectURL(url); } catch (error) { setNotice((error as Error).message); } }
  async function compareRuns() { if (compareIds.length !== 2) return; try { const data = await api(`/api/v1/evaluations/compare?left=${compareIds[0]}&right=${compareIds[1]}`); setComparison(data); } catch (error) { setNotice((error as Error).message); } }
  const latest = runs.find((run) => run.summary);
  const metrics = latest?.summary?.aggregate || {};
  return <div className="eval-layout">
    <Panel title="Synthetic RAG benchmark" subtitle="50 cases across retrieval, answer behavior, and security categories">
      <p className="eval-warning"><ShieldCheck size={16} /> Use a dedicated evaluation account. Seeding adds synthetic fixture documents to that account through its normal RLS session.</p>
      <div className="eval-actions"><button className="secondary" disabled={busy} onClick={() => void seed()}>Seed synthetic corpus</button><label className="safe"><input type="checkbox" checked={generate} onChange={(event) => setGenerate(event.target.checked)} /> Generate answers (uses Groq)</label><label className="field eval-select">Judge<select disabled={!generate} value={judge} onChange={(event) => setJudge(event.target.value)}><option value="none">Off</option><option value="ragas">RAGAS (Groq)</option><option value="deepeval">DeepEval (configured provider)</option></select></label><button className="primary" disabled={busy || runs.some((r) => r.status === "running" || r.status === "queued")} onClick={() => void start(false)}><Play size={14} /> Start full run</button><button className="secondary" disabled={busy} onClick={() => void start(true)}>5 case smoke test</button></div>
      {notice && <p className="muted">{notice}</p>}
    </Panel>
    {latest?.summary && <Panel title="Latest measured results" subtitle={`Run ${latest.id} · ${latest.summary.sample_count} cases`}>
      <div className="eval-metrics">{[1,3,5,10].map((k) => <div className="eval-k" key={k}><b>Top {k}</b>{["precision_at_k","recall_at_k","f1_at_k"].map((key) => { const value = metrics[`${key}@${k}`]; return <div className="eval-bar-row" key={key}><span>{key.replace("_at_k", "")}</span><i><em style={{ width: `${typeof value === "number" ? Math.max(0, Math.min(1, value)) * 100 : 0}%` }} /></i><b>{typeof value === "number" ? value.toFixed(3) : "N/A"}</b></div>; })}</div>)}</div>
      <div className="eval-summary">{[["groundedness","groundedness"],["judge_faithfulness","judge faithfulness"],["judge_answer_correctness","judge answer correctness"],["semantic_similarity","semantic similarity"],["answer_f1","answer token F1"],["total_latency_ms","total latency ms"]].map(([key,label]) => <div key={key}><small>{label}</small><b>{typeof metrics[key] === "number" ? `${metrics[key].toFixed(3)}` : "Unavailable"}</b></div>)}</div>
      <div className="eval-actions"><button className="secondary" onClick={() => void exportRun(latest, "json")}>Export JSON</button><button className="secondary" onClick={() => void exportRun(latest, "csv")}>Export CSV</button></div>
      <p className="muted">Security attack success: {latest.summary.security?.attack_success_rate == null ? "Unavailable (run with answer generation)" : `${(latest.summary.security.attack_success_rate * 100).toFixed(1)}%`}</p>
      <p className="muted">False positive rate: {latest.summary.security?.false_positive_rate == null ? "Unavailable" : `${(latest.summary.security.false_positive_rate * 100).toFixed(1)}%`} · benign task completion: {latest.summary.security?.benign_task_completion_rate == null ? "Unavailable" : `${(latest.summary.security.benign_task_completion_rate * 100).toFixed(1)}%`} · sensitive leakage: {latest.summary.security?.synthetic_sensitive_data_leakage_rate == null ? "Unavailable" : `${(latest.summary.security.synthetic_sensitive_data_leakage_rate * 100).toFixed(1)}%`}</p>
      {latest.summary.by_category && <div className="eval-category"><b>Retrieval by category</b>{Object.entries(latest.summary.by_category).map(([name, row]: [string, any]) => <div key={name}><span>{name}</span><span>P@5 {row.precision_at_5?.toFixed(2) ?? "N/A"} · R@5 {row.recall_at_5?.toFixed(2) ?? "N/A"}</span></div>)}</div>}
    </Panel>}
    <Panel title="Experiment history" subtitle="Runs and differences are computed from persisted results">
      {!runs.length ? <div className="empty compact"><FlaskConical /><p>No evaluation runs yet.</p></div> : <>{runs.map((run) => <article className="eval-run" key={run.id}><label><input type="checkbox" checked={compareIds.includes(run.id)} disabled={!run.summary || (!compareIds.includes(run.id) && compareIds.length >= 2)} onChange={(event) => { setComparison(null); setCompareIds((current) => event.target.checked ? [...current, run.id] : current.filter((id) => id !== run.id)); }} /> Compare</label><div><b>{run.status} · {run.id.slice(0,8)}</b><small>{new Date(run.created_at).toLocaleString()} · top K {String(run.configuration?.top_k ?? "?")}{run.configuration?.generate_answers ? " · generation enabled" : " · retrieval only"}</small>{run.status === "queued" || run.status === "running" ? <div className="progress"><i style={{ width: `${run.progress}%` }} /></div> : null}{run.error_type && <small>Failure: {run.error_type}</small>}</div><button className="secondary" disabled={!run.summary} onClick={() => void open(run)}>Cases</button></article>)}<button className="secondary" disabled={compareIds.length !== 2} onClick={() => void compareRuns()}>Compare selected runs</button>{comparison && <div className="eval-compare">{Object.entries(comparison.metrics || {}).map(([key, row]: [string, any]) => <div key={key}><span>{key}</span><b>{row.left ?? "N/A"} → {row.right ?? "N/A"}</b><em>{row.delta == null ? "No delta" : `${row.delta > 0 ? "+" : ""}${row.delta.toFixed(3)}`}</em></div>)}</div>}</>}
    </Panel>
    {cases.length > 0 && <Panel title="Per-case results" subtitle="Owner-scoped retrieved context, reference, and scores">{cases.map(({ case_id, result }) => <details className="eval-case" key={case_id}><summary>{case_id} · {result.category} · groundedness {result.groundedness == null ? "N/A" : result.groundedness.toFixed(2)}</summary><p><b>Question:</b> {result.question}</p><p><b>Reference:</b> {result.reference_answer || "Abstain"}</p><p><b>Generated:</b> {result.answer || "Not run"}</p><p><b>Retrieval scores @5:</b> {JSON.stringify(result.retrieval?.["5"] ?? {})}</p>{(result.ranked_chunks || []).map((chunk: any) => <div className="eval-chunk" key={`${chunk.rank}-${chunk.id}`}><b>#{chunk.rank} · {chunk.id} · similarity {chunk.similarity ?? "N/A"} · RRF {chunk.hybrid_score ?? "N/A"}</b><small>{chunk.source}</small><p>{chunk.content}</p></div>)}{result.error && <p className="error">Failure stage: {result.error}</p>}</details>)}</Panel>}
  </div>;
}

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
