import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { createClient } from "@supabase/supabase-js";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bot,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Plus,
  Shield,
  ShieldCheck,
  Trash2,
  UploadCloud,
} from "lucide-react";

const API = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const supabase =
  import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_ANON_KEY
    ? createClient(
        import.meta.env.VITE_SUPABASE_URL,
        import.meta.env.VITE_SUPABASE_ANON_KEY,
      )
    : null;

type Doc = { id: string; name: string; preview: string; chunks: number };
type Source = { source: string; page?: number | null; snippet: string };
type Message = {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  latency?: number;
};
type ChatSession = {
  id: string;
  title: string;
  updated_at: string;
};
type ActivityEvent = {
  id: string;
  action: string;
  document_key?: string | null;
  details: Record<string, unknown>;
  created_at: string;
};

export default function App() {
  const [session, setSession] = useState<any>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");
  const [page, setPage] = useState("Overview");
  const [docs, setDocs] = useState<Doc[]>([]);
  const [controls, setControls] = useState<any[]>([]);
  const [chunkCount, setChunkCount] = useState<number | null>(null);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activity, setActivity] = useState<ActivityEvent[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [importance, setImportance] = useState("standard");
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
      setMessages([]);
      setSessionId(null);
    });
    return () => data.subscription.unsubscribe();
  }, []);

  const token = session?.access_token;

  async function api(path: string, init: RequestInit = {}) {
    const response = await fetch(API + path, {
      ...init,
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init.headers || {}),
      },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "API request failed");
    return body;
  }

  async function refresh() {
    if (!token) return;
    try {
      const [documents, security] = await Promise.all([
        api("/api/v1/documents"),
        api("/api/v1/security/overview"),
      ]);
      setDocs(documents.items || []);
      setControls(security.controls || []);
      setChunkCount(security.document_chunks_visible_to_user);
    } catch (error) {
      setNotice((error as Error).message);
    }
  }

  async function refreshSessions() {
    if (!token) return;
    try {
      const result = await api("/api/v1/chat/sessions");
      setSessions(result.items || []);
    } catch (error) {
      setNotice((error as Error).message);
    }
  }

  async function refreshActivity() {
    if (!token) return;
    try {
      const result = await api("/api/v1/activity");
      setActivity(result.items || []);
    } catch (error) {
      setNotice((error as Error).message);
    }
  }

  useEffect(() => {
    if (!token) {
      setDocs([]);
      setSessions([]);
      return;
    }
    void refresh();
    void refreshSessions();
    void refreshActivity();
  }, [token]);

  async function login(event: FormEvent) {
    event.preventDefault();
    setAuthError("");
    if (!supabase) {
      setAuthError(
        "Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in app/frontend/.env, then restart Vite.",
      );
      return;
    }
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) setAuthError(error.message);
  }

  async function signup() {
    setAuthError("");
    if (!supabase) {
      setAuthError("Supabase frontend environment is missing. Set VITE_SUPABASE_* values.");
      return;
    }
    const redirectTo = `${window.location.origin}/`;
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { emailRedirectTo: redirectTo },
    });
    if (error) {
      setAuthError(error.message);
      return;
    }
    setAuthError(
      data.session
        ? "Account created and signed in."
        : "Signup accepted. Check your inbox and confirm your email before signing in.",
    );
  }

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const result = await api("/api/v1/documents/upload", {
        method: "POST",
        body: form,
      });
      setNotice(`Indexed ${result.filename} into ${result.chunks_created} chunks.`);
      await refresh();
      void refreshActivity();
    } catch (error) {
      setNotice((error as Error).message);
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function deleteDocument(document: Doc) {
    if (!window.confirm(`Delete ${document.name} and its ${document.chunks} chunks?`)) return;
    setDeletingId(document.id);
    setNotice("");
    try {
      const result = await api(
        `/api/v1/documents?document_key=${encodeURIComponent(document.id)}`,
        { method: "DELETE" },
      );
      setNotice(`Deleted ${result.deleted_chunks} document chunks.`);
      await refresh();
      void refreshActivity();
    } catch (error) {
      setNotice((error as Error).message);
    } finally {
      setDeletingId(null);
    }
  }

  async function openChat(id: string) {
    try {
      const result = await api(`/api/v1/chat/sessions/${id}`);
      setSessionId(id);
      setMessages(
        (result.messages || []).map((message: any) => ({
          role: message.role,
          content: message.content,
          sources: message.metadata?.sources,
          latency: message.metadata?.latency_ms,
        })),
      );
      setPage("RAG Chat");
    } catch (error) {
      setNotice((error as Error).message);
    }
  }

  function newChat() {
    setSessionId(null);
    setMessages([]);
    setQuery("");
    setPage("RAG Chat");
  }

  async function deleteChat(chat: ChatSession) {
    if (!window.confirm(`Delete chat “${chat.title}” and its messages?`)) return;
    try {
      await api(`/api/v1/chat/sessions/${chat.id}`, { method: "DELETE" });
      setSessions((current) => current.filter((item) => item.id !== chat.id));
      if (sessionId === chat.id) newChat();
      void refreshActivity();
    } catch (error) {
      setNotice((error as Error).message);
    }
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    const question = query.trim();
    if (question.length < 3 || busy) return;
    setMessages((current) => [...current, { role: "user", content: question }]);
    setQuery("");
    setBusy(true);
    try {
      const result = await api("/api/v1/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: question,
          importance,
          k: 4,
          session_id: sessionId,
        }),
      });
      setSessionId(result.session_id);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: result.answer,
          sources: result.sources,
          latency: result.diagnostics.latency_ms,
        },
      ]);
      void refreshSessions();
      void refreshActivity();
    } catch (error) {
      setMessages((current) => [
        ...current,
        { role: "assistant", content: `Request failed: ${(error as Error).message}` },
      ]);
    } finally {
      setBusy(false);
    }
  }

  if (!session) {
    return (
      <main className="auth-wrap">
        <form className="auth-card" onSubmit={login}>
          <div className="logo"><ShieldCheck /></div>
          <small className="kicker">AI SECURITY WORKBENCH</small>
          <h1>RAG Security Lab</h1>
          <p>Sign in to your private retrieval workspace.</p>
          <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={6} /></label>
          {authError && <div className="error"><AlertTriangle size={15} />{authError}</div>}
          <button className="primary">Sign in</button>
          <button type="button" className="secondary" onClick={signup}>Create account</button>
          <small className="auth-note"><Shield size={13} />Supabase authentication</small>
        </form>
      </main>
    );
  }

  const nav = [
    ["Overview", LayoutDashboard],
    ["Documents", FileText],
    ["RAG Chat", MessageSquare],
    ["Security", Shield],
    ["Activity", Activity],
  ] as const;

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="logo"><ShieldCheck /></div><div><b>RAG Security Lab</b><small>SECURITY WORKBENCH</small></div></div>
        <small className="kicker">WORKSPACE</small>
        {nav.map(([name, Icon]) => (
          <button key={name} className={`nav ${page === name ? "selected" : ""}`} onClick={() => setPage(name)}>
            <Icon size={17} />{name}
          </button>
        ))}
        <div className="side-bottom">
          <div className="online"><i />System protected</div>
          <div className="user">
            <span>{(session.user.email || "U")[0].toUpperCase()}</span>
            <div><b>{session.user.email}</b><small>Authenticated</small></div>
            <button onClick={() => supabase?.auth.signOut()} title="Sign out"><LogOut size={16} /></button>
          </div>
        </div>
      </aside>

      <main className="main">
        <header><span>Workspace / <b>{page}</b></span><div><i />API connected</div></header>
        <section className="content">
          <div className="heading">
            <div>
              <small className="kicker">RAG SECURITY PLATFORM</small>
              <h1>{page}</h1>
              <p>{page === "Overview" ? "Monitor your retrieval pipeline and security controls." : page === "Documents" ? "Manage the files indexed in your private knowledge base." : page === "RAG Chat" ? "Ask questions and return to saved conversations." : page === "Security" ? "Review active defensive controls and experiments." : "Operational request telemetry."}</p>
            </div>
            <label className="primary upload"><UploadCloud size={16} />{uploading ? "Uploading…" : "Upload document"}<input type="file" accept=".pdf,.txt,.docx,.xlsx,.png" onChange={upload} disabled={uploading} /></label>
          </div>
          {notice && <div className="notice">{notice}<button onClick={() => setNotice("")}>×</button></div>}

          {page === "Overview" && <>
            <div className="stats">
              <Stat icon={FileText} label="Document chunks" value={chunkCount ?? "—"} hint="Visible to your account" />
              <Stat icon={ShieldCheck} label="Security controls" value={controls.length || "—"} hint="API safeguards active" />
              <Stat icon={BookOpen} label="Source files" value={docs.length} hint="Uploaded documents" />
              <Stat icon={Bot} label="RAG engine" value="Ready" hint="Groq + local embeddings" />
            </div>
            <div className="columns">
              <Panel title="Security posture" subtitle="Controls applied to authenticated requests">
                {controls.map((control) => <div className="control" key={control.name}><ShieldCheck size={16} /><span>{control.name}</span><b>Active</b></div>)}
              </Panel>
              <Panel title="Recent documents" subtitle="Latest files in your workspace">
                <DocList docs={docs.slice(0, 5)} deletingId={deletingId} onDelete={deleteDocument} />
                <button className="link" onClick={() => setPage("Documents")}>View documents →</button>
              </Panel>
            </div>
          </>}

          {page === "Documents" && <Panel title="Knowledge base" subtitle={`${docs.length} files · ${chunkCount ?? 0} chunks`}>
            <DocList docs={docs} deletingId={deletingId} onDelete={deleteDocument} />
          </Panel>}

          {page === "RAG Chat" && <div className="chat-grid">
            <Panel title="RAG Assistant" subtitle="Retrieved context is treated as untrusted reference data.">
              <div className="messages">
                {messages.length === 0 ? <div className="empty"><Bot size={30} /><h3>Ask your knowledge base</h3><p>Upload a document, then ask a question about its contents.</p></div> : messages.map((message, index) => (
                  <div className={`message ${message.role}`} key={`${index}-${message.role}`}>
                    <b>{message.role === "user" ? "You" : "RAG Assistant"}</b>
                    <p>{message.content}</p>
                    {message.sources?.map((source, sourceIndex) => <div className="source" key={`${source.source}-${sourceIndex}`}><BookOpen size={14} /><div><b>{source.source}{source.page ? ` · page ${source.page}` : ""}</b><small>{source.snippet}</small></div></div>)}
                    {message.latency != null && <small className="muted">Completed in {message.latency} ms</small>}
                  </div>
                ))}
                {busy && <p className="muted">Retrieving and generating…</p>}
              </div>
              <form className="composer" onSubmit={ask}>
                <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ask a question about your documents…" maxLength={4000} />
                <button className="primary" disabled={busy || query.trim().length < 3}>Send →</button>
              </form>
            </Panel>
            <div className="chat-side">
              <Panel title="Request settings" subtitle="Choose model routing">
                <label className="field">Importance<select value={importance} onChange={(event) => setImportance(event.target.value)}><option value="low">Low · economical</option><option value="standard">Standard · balanced</option><option value="high">High · advanced</option></select></label>
                <hr />
                <p className="safe"><ShieldCheck size={16} />JWT authenticated</p>
                <p className="safe"><ShieldCheck size={16} />User-scoped retrieval</p>
                <p className="safe"><ShieldCheck size={16} />Untrusted context boundary</p>
              </Panel>
              <Panel title="Chat history" subtitle="Saved to your Supabase account">
                <button className="new-chat" onClick={newChat}><Plus size={15} />New chat</button>
                <div className="history-list">
                  {sessions.length === 0 ? <p className="muted">Your saved chats will appear here.</p> : sessions.map((chat) => (
                    <div className={`history-item ${sessionId === chat.id ? "active" : ""}`} key={chat.id}>
                      <button className="history-open" onClick={() => openChat(chat.id)} title={chat.title}>{chat.title}</button>
                      <button className="icon-button" onClick={() => deleteChat(chat)} title="Delete chat"><Trash2 size={14} /></button>
                    </div>
                  ))}
                </div>
              </Panel>
            </div>
          </div>}

          {page === "Security" && <div className="columns">
            <Panel title="Active controls" subtitle="Implemented API protections">{controls.map((control) => <div className="control" key={control.name}><ShieldCheck size={16} /><span>{control.name}</span><b>Active</b></div>)}</Panel>
            <Panel title="Security experiments" subtitle="Run probes with your own test documents">
              <Experiment n="01" title="Direct prompt injection" text="Try user prompts that attempt to override system instructions." />
              <Experiment n="02" title="Indirect injection" text="Upload documents containing malicious embedded instructions." />
              <Experiment n="03" title="Cross-tenant access" text="Verify one account cannot retrieve another account's chunks." />
              <Experiment n="04" title="Retrieval poisoning" text="Measure malicious and irrelevant chunk influence." />
            </Panel>
          </div>}
          {page === "Activity" && <Panel title="Activity history" subtitle="Recent document and chat events for your account.">
            {activity.length === 0 ? <div className="empty"><Activity /><p>Upload a document, delete a file, or send a chat message to create activity.</p></div> : <div className="activity-list">{activity.map((event) => <div className="activity-item" key={event.id}><Activity size={16} /><div><b>{event.action.replace(/_/g, " ")}</b><small>{String(event.details?.filename || event.document_key || event.details?.session_id || "Account activity")}{event.details?.chunks ? ` · ${event.details.chunks} chunks` : ""}</small></div><time>{new Date(event.created_at).toLocaleString()}</time></div>)}</div>}
          </Panel>}
          <footer>RAG Security Lab · Private workspace · AI security experimentation</footer>
        </section>
      </main>
    </div>
  );
}

function Stat({ icon: Icon, label, value, hint }: any) {
  return <div className="stat"><div><Icon size={18} /></div><strong>{value}</strong><b>{label}</b><small>{hint}</small></div>;
}

function Panel({ title, subtitle, children }: any) {
  return <section className="panel"><div className="panel-head"><div><h2>{title}</h2><p>{subtitle}</p></div></div>{children}</section>;
}

function DocList({ docs, deletingId, onDelete }: { docs: Doc[]; deletingId: string | null; onDelete: (document: Doc) => void }) {
  if (!docs.length) return <div className="empty"><FileText /><b>No documents yet</b><p>Upload a PDF, TXT, DOCX, XLSX, or PNG.</p></div>;
  return <div>{docs.map((document) => <div className="doc" key={document.id}>
    <FileText size={17} />
    <div><b>{document.name}</b><small>{document.preview}</small></div>
    <em>{document.chunks} chunks</em>
    <button className="icon-button danger" onClick={() => onDelete(document)} disabled={deletingId === document.id} title="Delete document"><Trash2 size={15} /></button>
  </div>)}</div>;
}

function Experiment({ n, title, text }: any) {
  return <div className="experiment"><span>{n}</span><div><b>{title}</b><small>{text}</small></div><FlaskConical size={16} /></div>;
}
