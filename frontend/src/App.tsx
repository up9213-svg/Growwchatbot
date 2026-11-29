import { useCallback, useEffect, useRef, useState } from "react";

import { Composer } from "./components/Composer";
import { EmptyState } from "./components/EmptyState";
import { Header } from "./components/Header";
import { MessageBubble } from "./components/MessageBubble";
import { getHealth, postChat } from "./lib/api";
import type { ChatMessage } from "./lib/types";

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sourcesUpdated, setSourcesUpdated] = useState<string | null>(null);
  const scrollRef = useRef<HTMLElement | null>(null);
  const stickToBottom = useRef(true);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let mounted = true;
    void getHealth().then((health) => {
      if (mounted) setSourcesUpdated(health?.last_ingested ?? null);
    });
    return () => {
      mounted = false;
      abortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (stickToBottom.current && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setMessages([]);
    setInput("");
    setLoading(false);
    stickToBottom.current = true;
  }, []);

  const send = useCallback(
    async (text: string) => {
      const value = text.trim();
      if (!value || loading) return;

      const loadingId = newId();
      setMessages((previous) => [
        ...previous,
        { id: newId(), role: "user", text: value },
        { id: loadingId, role: "assistant", state: "loading" },
      ]);
      setInput("");
      setLoading(true);
      stickToBottom.current = true;

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const response = await postChat(value, controller.signal);
        setMessages((previous) =>
          previous.map((message) =>
            message.id === loadingId
              ? { id: loadingId, role: "assistant", state: "success", response }
              : message,
          ),
        );
      } catch (error) {
        if (controller.signal.aborted) return;
        const text =
          error instanceof Error
            ? error.message
            : "I'm temporarily unable to answer. Please try again in a moment.";
        setMessages((previous) =>
          previous.map((message) =>
            message.id === loadingId
              ? { id: loadingId, role: "assistant", state: "error", text, retry: value }
              : message,
          ),
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [loading],
  );

  const retry = useCallback(
    (question: string) => {
      setMessages((previous) => {
        const last = previous[previous.length - 1];
        if (!last || last.role !== "assistant" || last.state !== "error" || last.retry !== question) {
          return previous;
        }
        const withoutError = previous.slice(0, -1);
        const preceding = withoutError[withoutError.length - 1];
        if (preceding?.role === "user" && preceding.text === question) {
          return withoutError.slice(0, -1);
        }
        return withoutError;
      });
      void send(question);
    },
    [send],
  );

  const handleScroll = () => {
    const element = scrollRef.current;
    if (!element) return;
    stickToBottom.current =
      element.scrollHeight - element.scrollTop - element.clientHeight < 120;
  };

  return (
    <div className="app-shell flex h-[100dvh] flex-col">
      <Header sourcesUpdated={sourcesUpdated} hasMessages={messages.length > 0} onReset={reset} />

      <main
        ref={scrollRef}
        onScroll={handleScroll}
        className="mx-auto min-h-0 w-full max-w-3xl flex-1 overflow-y-auto px-4 sm:px-6"
      >
        {messages.length === 0 ? (
          <EmptyState onPick={(question) => void send(question)} disabled={loading} />
        ) : (
          <div className="space-y-4 py-6" aria-live="polite" aria-relevant="additions">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} onRetry={retry} />
            ))}
          </div>
        )}
      </main>

      <div className="border-t border-slate-200/70 bg-white/75 backdrop-blur-xl">
        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send(input)}
          disabled={loading}
        />
        <footer className="px-4 pb-3 text-center text-[10px] text-slate-400">
          Demo project · Five frozen public Groww pages · Not affiliated with Groww or HDFC AMC
        </footer>
      </div>
    </div>
  );
}
