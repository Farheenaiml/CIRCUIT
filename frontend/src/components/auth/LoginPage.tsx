import { useState, type FormEvent } from "react";
import { Activity, LockKeyhole, Play } from "lucide-react";
import { api, type AuthMode } from "@/lib/api";
import { Button } from "@/components/ui/button";

type FormMode = "signin" | "signup";

export function LoginPage({ onAuthenticated }: { onAuthenticated: (mode: AuthMode) => void }) {
  const [formMode, setFormMode] = useState<FormMode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const session = formMode === "signup"
        ? await api.signUp(email, password)
        : await api.login(email, password);
      onAuthenticated(session.mode);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign-in failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const continueWithDemo = async () => {
    setError("");
    setDemoLoading(true);
    try {
      const session = await api.continueWithDemo();
      onAuthenticated(session.mode);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not open the demo. Please try again.");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-bg px-5 py-10">
      <form onSubmit={submit} className="panel w-full max-w-sm p-6" data-testid="login-form">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-md border border-line bg-elevated">
            <Activity className="h-5 w-5 text-fg" />
          </span>
          <div>
            <h1 className="font-mono text-[14px] font-semibold tracking-[0.24em] text-fg">CIRCUIT</h1>
            <p className="mt-1 text-[12px] text-muted">{formMode === "signup" ? "Create your private workspace" : "Sign in to your workspace"}</p>
          </div>
        </div>

        <label className="mb-4 block">
          <span className="mb-1.5 block text-[12px] text-fg2">Email</span>
          <input
            type="email"
            autoComplete="email"
            autoFocus
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="h-10 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60"
            data-testid="login-email"
          />
        </label>

        <label className="mb-5 block">
          <span className="mb-1.5 flex justify-between text-[12px] text-fg2">
            <span>Password</span>
            {formMode === "signup" && <span className="text-muted">12 characters minimum</span>}
          </span>
          <span className="relative block">
            <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="password"
              minLength={formMode === "signup" ? 12 : 1}
              autoComplete={formMode === "signup" ? "new-password" : "current-password"}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="h-10 w-full rounded-md border border-line bg-surface py-2 pl-9 pr-3 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60"
              data-testid="login-password"
            />
          </span>
        </label>

        {error && <p role="alert" className="mb-4 rounded-md border border-crit/40 bg-crit-bg px-3 py-2 text-[12.5px] text-crit" data-testid="login-error">{error}</p>}

        <Button type="submit" variant="primary" className="w-full" disabled={submitting} data-testid="login-submit">
          {submitting ? (formMode === "signup" ? "Creating account…" : "Signing in…") : (formMode === "signup" ? "Create account" : "Sign in")}
        </Button>

        <button
          type="button"
          onClick={() => { setError(""); setFormMode(formMode === "signin" ? "signup" : "signin"); }}
          className="mt-4 w-full text-center text-[12.5px] text-fg2 underline-offset-4 hover:text-fg hover:underline"
          data-testid="login-mode-toggle"
        >
          {formMode === "signin" ? "Create an account" : "Already have an account? Sign in"}
        </button>

        <div className="my-5 flex items-center gap-3 text-[10px] uppercase tracking-[0.14em] text-muted">
          <span className="h-px flex-1 bg-line" /><span>or explore</span><span className="h-px flex-1 bg-line" />
        </div>
        <Button type="button" variant="secondary" className="w-full" onClick={continueWithDemo} disabled={demoLoading || submitting} data-testid="continue-demo-button">
          <Play />{demoLoading ? "Opening demo…" : "Continue with demo"}
        </Button>
        <p className="mt-3 text-center text-[11px] leading-relaxed text-muted">
          Demo data is public and read-only. Sign up to upload or change data.
        </p>
      </form>
    </main>
  );
}
