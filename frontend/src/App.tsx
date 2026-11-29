import { useState } from "react";

import { Composer } from "./components/Composer";
import { EmptyState } from "./components/EmptyState";
import { Header } from "./components/Header";
import { MessageBubble, type ChatMessage } from "./components/MessageBubble";

const SCAFFOLD_REPLY =
  "The chat API is wired in Phase 5. This shell already has the layout, welcome state, example questions, and the facts-only disclaimer.";

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");

  const send = (text: string) => {
    const value = text.trim();
    if (!value) return;

    setMessages((previous) => [
      ...previous,
      { id: newId(), role: "user", text: value },
      { id: newId(), role: "assistant", text: SCAFFOLD_REPLY, scaffold: true },
    ]);
    setInput("");
  };

  return (
    <div className="flex h-screen flex-col bg-groww-mist">
      <Header />

      <main className="mx-auto w-full max-w-3xl flex-1 overflow-y-auto px-4 sm:px-6">
        <div className="mt-4 rounded-xl border border-amber-200/80 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          Phase 0 scaffold — UI shell is live. Chat wiring arrives in Phase 5–6.
        </div>

        {messages.length === 0 ? (
          <EmptyState onPick={setInput} />
        ) : (
          <div className="space-y-4 py-6" aria-live="polite">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
          </div>
        )}
      </main>

      <div className="border-t border-slate-200/70 bg-groww-mist/95 backdrop-blur">
        <Composer value={input} onChange={setInput} onSend={() => send(input)} />
        <footer className="px-4 pb-3 text-center text-[11px] text-slate-500">
          Demo project. Sources: public Groww pages. Not affiliated with Groww or HDFC AMC.
        </footer>
      </div>
    </div>
  );
}
