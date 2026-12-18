import { useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AUTH_EXPIRED_EVENT, ApiError, api, getAuthToken, type AuthMode } from "@/lib/api";
import { LoginPage } from "./LoginPage";

type GateState = "checking" | "account" | "demo" | "unauthenticated" | "error";

export function AuthGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<GateState>("checking");
  const [message, setMessage] = useState("");
  const [retry, setRetry] = useState(0);
  const queryClient = useQueryClient();

  useEffect(() => {
    let active = true;
    const expire = () => {
      queryClient.clear();
      setState("unauthenticated");
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, expire);

    const check = async () => {
      setState("checking");
      try {
        const status = await api.authStatus();
        if (!status.enabled) {
          if (active) setState("account");
          return;
        }
        if (!getAuthToken()) {
          if (active) setState("unauthenticated");
          return;
        }
        try {
          const user = await api.currentUser();
          if (active) setState(user.mode);
        } catch (error) {
          if (error instanceof ApiError && error.status === 401) {
            if (active) setState("unauthenticated");
            return;
          }
          throw error;
        }
      } catch (error) {
        if (active) {
          setMessage(error instanceof Error ? error.message : "Could not verify the sign-in session.");
          setState("error");
        }
      }
    };
    void check();

    return () => {
      active = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, expire);
    };
  }, [queryClient, retry]);

  if (state === "checking") {
    return <main className="flex min-h-screen items-center justify-center bg-bg text-[13px] text-muted">Checking sign-in…</main>;
  }
  if (state === "error") {
    return (
      <main className="flex min-h-screen items-center justify-center bg-bg px-5">
        <section className="panel max-w-md p-6">
          <h1 className="text-[16px] font-medium text-fg">Could not verify sign-in</h1>
          <p className="mt-2 text-[13px] text-muted">{message}</p>
          <button type="button" onClick={() => setRetry((value) => value + 1)} className="mt-4 text-[13px] text-fg underline underline-offset-4">Retry</button>
        </section>
      </main>
    );
  }
  if (state === "unauthenticated") {
    return <LoginPage onAuthenticated={(mode: AuthMode) => setState(mode)} />;
  }
  return (
    <>
      {state === "demo" && (
        <div className="fixed right-4 top-4 z-[70] rounded-md border border-amber/40 bg-surface px-3 py-2 font-mono text-[10px] tracking-[0.12em] text-amber" data-testid="demo-readonly-badge">
          PUBLIC DEMO · READ-ONLY
        </div>
      )}
      {children}
    </>
  );
}
