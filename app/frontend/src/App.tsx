import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { createClient } from "@supabase/supabase-js";
import {
  Activity,
  FlaskConical,
  FileText,
  LayoutDashboard,
  MessageSquare,
  Shield,
} from "lucide-react";
import AuthGate from "./components/AuthGate";
import WorkspaceHeader from "./components/WorkspaceHeader";
import WorkspaceSidebar, { type WorkspaceNavItem, type WorkspacePage } from "./components/WorkspaceSidebar";
import type { DocumentItem } from "./components/WorkspaceUI";
import { ActivityView, ChatView, DocumentsView, EvaluationView, OverviewView, SecurityView, type ActivityEvent, type ChatSession, type RagMessage, type SecurityControl, type SecurityExperimentKey, type SecurityExperimentResult } from "./components/WorkspaceViews";

const API = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const supabase =
  import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_ANON_KEY
    ? createClient(
        import.meta.env.VITE_SUPABASE_URL,
        import.meta.env.VITE_SUPABASE_ANON_KEY,
      )
    : null;

type Doc = DocumentItem;

export default function App() {
  const [session, setSession] = useState<any>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");
  const [page, setPage] = useState<WorkspacePage>("Overview");
  const [apiState, setApiState] = useState<"idle" | "online" | "offline">("idle");
  const [docs, setDocs] = useState<Doc[]>([]);
  const [controls, setControls] = useState<SecurityControl[]>([]);
  const [chunkCount, setChunkCount] = useState<number | null>(null);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activity, setActivity] = useState<ActivityEvent[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [importance, setImportance] = useState("standard");
  const [messages, setMessages] = useState<RagMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [experimentResults, setExperimentResults] = useState<Partial<Record<SecurityExperimentKey, SecurityExperimentResult>>>({});
  const [runningExperiment, setRunningExperiment] = useState<SecurityExperimentKey | null>(null);
  const [otherDocumentId, setOtherDocumentId] = useState("");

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
    let response: Response;
    try {
      response = await fetch(API + path, {
        ...init,
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(init.headers || {}),
        },
      });
    } catch (error) {
      setApiState("offline");
      throw error;
    }
    setApiState("online");
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json") ? await response.json().catch(() => ({})) : await response.text();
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
    if (!window.confirm(`Delete chat â€œ${chat.title}â€ and its messages?`)) return;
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

  async function runExperiment(experiment: SecurityExperimentKey) {
    setRunningExperiment(experiment);
    try {
      const result = await api("/api/v1/security/experiments/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          experiment,
          ...(experiment === "cross_account_access" ? { document_id: otherDocumentId.trim() } : {}),
        }),
      });
      setExperimentResults((current) => ({ ...current, [experiment]: result }));
    } catch (error) {
      setExperimentResults((current) => ({
        ...current,
        [experiment]: { experiment, status: "error", summary: (error as Error).message },
      }));
    } finally {
      setRunningExperiment(null);
    }
  }

  if (!session) return <AuthGate email={email} password={password} error={authError} onEmailChange={setEmail} onPasswordChange={setPassword} onSignIn={login} onSignUp={signup} />;

  const nav: WorkspaceNavItem[] = [
    { name: "Overview", icon: LayoutDashboard },
    { name: "Documents", icon: FileText },
    { name: "RAG Chat", icon: MessageSquare },
    { name: "Security", icon: Shield },
    { name: "Evaluation", icon: FlaskConical },
    { name: "Activity", icon: Activity },
  ];

  return (
    <div className="shell">
      <WorkspaceSidebar items={nav} page={page} email={session.user.email || ""} controlCount={controls.length} onNavigate={setPage} onSignOut={() => void supabase?.auth.signOut()} />

      <main className="main">
        <section className="content">
          <WorkspaceHeader page={page} apiState={apiState} uploading={uploading} onUpload={upload} />
          {notice && <div className="notice">{notice}<button onClick={() => setNotice("")}>Ã—</button></div>}

          {page === "Overview" && <OverviewView chunkCount={chunkCount} controls={controls} docs={docs} apiState={apiState} deletingId={deletingId} onDeleteDocument={deleteDocument} onOpenDocuments={() => setPage("Documents")} />}
          {page === "Documents" && <DocumentsView docs={docs} chunkCount={chunkCount} deletingId={deletingId} onDeleteDocument={deleteDocument} />}
          {page === "RAG Chat" && <ChatView messages={messages} busy={busy} query={query} importance={importance} sessions={sessions} sessionId={sessionId} onQueryChange={setQuery} onImportanceChange={setImportance} onAsk={ask} onNewChat={newChat} onOpenChat={openChat} onDeleteChat={deleteChat} />}
          {page === "Security" && <SecurityView controls={controls} results={experimentResults} running={runningExperiment} documentId={otherDocumentId} onDocumentIdChange={setOtherDocumentId} onRun={runExperiment} />}
          {page === "Evaluation" && <EvaluationView api={api} />}
          {page === "Activity" && <ActivityView activity={activity} />}
          <footer>RAG Security Lab · Private workspace · AI security experimentation</footer>
        </section>
      </main>
    </div>
  );
}
