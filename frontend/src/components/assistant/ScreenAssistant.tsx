import { FormEvent, useEffect, useRef, useState } from "react";
import { Bot, MessageCircle, Send, X } from "lucide-react";
import { useLocation } from "react-router-dom";
import { ApiError, api } from "@/lib/api";
import type { ChatTurn } from "@/lib/types";
import { cn } from "@/lib/utils";

type Message = ChatTurn & { id: number; model?: string };

function visiblePageText(): string {
  const page = document.querySelector<HTMLElement>("#main") ?? document.querySelector<HTMLElement>("main");
  return (page?.innerText ?? "").replace(/\n{3,}/g, "\n\n").trim().slice(0, 12_000);
}

export function ScreenAssistant() {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, pending, open]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const message = draft.trim();
    if (!message || pending) return;

    const history = messages.slice(-8).map(({ role, content }) => ({ role, content }));
    setMessages((items) => [...items, { id: Date.now(), role: "user", content: message }]);
    setDraft("");
    setError("");
    setPending(true);
    try {
      const result = await api.chat({
        message,
        history,
        page_path: location.pathname,
        screen_context: visiblePageText(),
      });
      setMessages((items) => [...items, {
        id: Date.now() + 1,
        role: "assistant",
        content: result.answer,
        model: result.model,
      }]);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "The assistant could not answer. Please retry.");
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {open && (
        <section aria-label="CIRCUIT AI assistant" className="mb-3 flex h-[min(70vh,560px)] w-[min(92vw,390px)] flex-col overflow-hidden rounded-lg border border-line bg-card shadow-2xl">
          <header className="flex items-center justify-between border-b border-line p-3.5">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-md bg-elevated text-fg2"><Bot className="h-4 w-4" /></span>
              <div>
                <h2 className="text-[13px] font-medium text-fg">CIRCUIT assistant</h2>
                <p className="text-[10.5px] text-muted">Groq · active page context</p>
              </div>
            </div>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close assistant" className="rounded p-1 text-muted hover:text-fg"><X className="h-4 w-4" /></button>
          </header>
          <div className="border-b border-line-soft bg-surface px-3.5 py-2 text-[10.5px] leading-relaxed text-muted">
            When you ask a question, this page’s visible text and route are sent to Groq with your message. Images and chart pixels are not read.
          </div>
          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-3.5" aria-live="polite">
            {!messages.length && (
              <p className="rounded-md border border-line-soft bg-surface p-3 text-[12px] leading-relaxed text-fg2">
                Ask about the current page, uploaded data, detection results, or how to use CIRCUIT.
              </p>
            )}
            {messages.map((item) => (
              <div key={item.id} className={cn("max-w-[92%] rounded-md px-3 py-2.5 text-[12px] leading-relaxed", item.role === "user" ? "ml-auto bg-elevated text-fg" : "border border-line-soft bg-surface text-fg2")}>
                <p className="whitespace-pre-wrap break-words">{item.content}</p>
                {item.model && <p className="mt-1.5 font-mono text-[9px] text-muted">{item.model}</p>}
              </div>
            ))}
            {pending && <p className="text-[11px] text-muted" role="status">Thinking…</p>}
            {error && <p role="alert" className="rounded-md border border-crit/30 bg-crit-bg px-3 py-2 text-[11px] text-crit">{error}</p>}
          </div>
          <form onSubmit={submit} className="flex items-end gap-2 border-t border-line p-3">
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              maxLength={3000}
              rows={2}
              placeholder="Ask a question…"
              aria-label="Ask the CIRCUIT assistant"
              className="max-h-28 min-h-10 flex-1 resize-y rounded-md border border-line bg-surface px-2.5 py-2 text-[12px] text-fg outline-none placeholder:text-muted focus:border-fg2/60"
            />
            <button type="submit" disabled={!draft.trim() || pending} aria-label="Send question" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-fg text-bg transition-opacity disabled:opacity-40"><Send className="h-4 w-4" /></button>
          </form>
        </section>
      )}
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label={open ? "Close CIRCUIT assistant" : "Open CIRCUIT assistant"}
        aria-expanded={open}
        className="ml-auto flex h-12 w-12 items-center justify-center rounded-full border border-line bg-fg text-bg shadow-lg transition-transform hover:scale-105"
      >
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-5 w-5" />}
      </button>
    </div>
  );
}
