import { Suspense, lazy, type FormEvent } from "react";
import { AlertTriangle, Shield, ShieldCheck } from "lucide-react";

const GlassScene = lazy(() => import("../GlassScene"));

type AuthGateProps = {
  email: string;
  password: string;
  error: string;
  onEmailChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onSignIn: (event: FormEvent<HTMLFormElement>) => void;
  onSignUp: () => void;
};

export default function AuthGate({ email, password, error, onEmailChange, onPasswordChange, onSignIn, onSignUp }: AuthGateProps) {
  return (
    <main className="auth-wrap">
      <form className="auth-card" onSubmit={onSignIn}>
        <section className="auth-art" aria-label="RAG Security Lab">
          <Suspense fallback={<div className="auth-glass-fallback" />}><GlassScene /></Suspense>
          <div className="auth-intro">
            <span className="auth-mark"><ShieldCheck size={17} /> RAG / SECURITY LAB</span>
            <h2>Knowledge,<br /><em>with boundaries.</em></h2>
            <p>Explore retrieval, prompt safety, and document controls in one private workspace.</p>
            <span className="auth-caption">PRIVATE RETRIEVAL · SECURITY TESTING · TRACEABLE ANSWERS</span>
          </div>
        </section>
        <section className="auth-card-wrap">
          <div className="logo"><ShieldCheck /></div>
          <small className="kicker">SECURE WORKSPACE</small>
          <h1>Sign in</h1>
          <p>Continue to your RAG Security Lab.</p>
          <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => onEmailChange(event.target.value)} required /></label>
          <label>Password<input type="password" autoComplete="current-password" value={password} onChange={(event) => onPasswordChange(event.target.value)} required minLength={6} /></label>
          {error && <div className="error" role="status"><AlertTriangle size={15} />{error}</div>}
          <button className="primary" type="submit">Sign in</button>
          <button type="button" className="secondary" onClick={onSignUp}>Create account</button>
          <small className="auth-note"><Shield size={13} />Supabase authentication</small>
        </section>
      </form>
    </main>
  );
}
