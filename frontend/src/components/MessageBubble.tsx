import { AlertCircle, BookOpen, Clock3, RotateCcw } from "lucide-react";

import { formatSourceDate } from "../lib/format";
import type { AnswerKind, ChatMessage } from "../lib/types";
import { CitationCard } from "./CitationCard";

const KIND_LABEL: Record<AnswerKind, string> = {
  fact: "Fact",
  not_found: "Not found",
  clarify: "Clarify",
  refusal: "Can't help with that",
  performance: "Can't help with that",
  pii: "Can't help with that",
};

const KIND_TONE: Record<AnswerKind, string> = {
  fact: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  not_found: "bg-slate-100 text-slate-600 ring-slate-500/15",
  clarify: "bg-slate-100 text-slate-600 ring-slate-500/15",
  refusal: "bg-amber-50 text-amber-700 ring-amber-600/15",
  performance: "bg-amber-50 text-amber-700 ring-amber-600/15",
  pii: "bg-amber-50 text-amber-700 ring-amber-600/15",
};

type Props = {
  message: ChatMessage;
  onRetry: (question: string) => void;
};

function TypingIndicator() {
  return (
    <div
      className="flex items-center gap-1.5 py-1"
      role="status"
      aria-label="Assistant is writing a reply"
    >
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-slate-400" />
    </div>
  );
}

function AssistantAvatar() {
  return (
    <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg border border-emerald-100 bg-white text-emerald-600 shadow-[0_1px_2px_rgba(14,42,34,0.05)]">
      <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
    </span>
  );
}

export function MessageBubble({ message, onRetry }: Props) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end animate-fade-in">
        <div className="max-w-[88%] break-words rounded-2xl rounded-br-md bg-gradient-to-br from-groww-green to-groww-green-dark px-4 py-3 text-sm leading-relaxed text-white shadow-card sm:max-w-[75%]">
          {message.text}
        </div>
      </div>
    );
  }

  if (message.state === "loading") {
    return (
      <div className="flex items-start gap-2.5 animate-fade-in">
        <AssistantAvatar />
        <div className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 shadow-[0_1px_2px_rgba(14,42,34,0.04)]">
          <TypingIndicator />
        </div>
      </div>
    );
  }

  if (message.state === "error") {
    return (
      <div className="flex items-start gap-2.5 animate-fade-in">
        <AssistantAvatar />
        <div className="max-w-[88%] rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 shadow-card sm:max-w-[80%]">
          <div className="flex items-start gap-2 text-sm text-slate-600">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
            <div>
              <p className="break-words">{message.text}</p>
              <button
                type="button"
                onClick={() => onRetry(message.retry)}
                className="mt-2 inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Retry
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const { response } = message;
  return (
    <div className="flex items-start gap-2.5 animate-fade-in">
      <AssistantAvatar />
      <div className="max-w-[88%] rounded-2xl rounded-tl-md border border-slate-200/90 bg-white px-4 py-3 shadow-card sm:max-w-[80%]">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ring-1 ${KIND_TONE[response.kind]}`}
        >
          <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
          {KIND_LABEL[response.kind]}
        </span>
        <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-700">
          {response.answer}
        </p>
        <CitationCard citation={response.citation} />
        <p className="mt-2.5 flex items-center gap-1.5 text-[11px] text-slate-400">
          <Clock3 className="h-3 w-3" aria-hidden="true" />
          Last updated from sources: {formatSourceDate(response.last_updated)}
        </p>
      </div>
    </div>
  );
}
