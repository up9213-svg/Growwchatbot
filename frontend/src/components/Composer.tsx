import { Send } from "lucide-react";
import { useEffect, useRef } from "react";
import type { FormEvent, KeyboardEvent } from "react";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  disabled?: boolean;
};

const MAX_CHARS = 1000;

export function Composer({ value, onChange, onSend, disabled = false }: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 128)}px`;
  }, [value]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!disabled) onSend();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!disabled) onSend();
    }
  };

  const canSend = !disabled && value.trim().length > 0;
  const remaining = MAX_CHARS - value.length;

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-2 pt-3 sm:px-6">
      <form
        onSubmit={submit}
        className="flex items-end gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-card transition duration-200 focus-within:border-emerald-300 focus-within:ring-4 focus-within:ring-groww-green/10"
      >
        <label htmlFor="question" className="sr-only">
          Ask a factual question about HDFC Mutual Fund schemes
        </label>
        <textarea
          ref={textareaRef}
          id="question"
          rows={1}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a factual question…"
          maxLength={MAX_CHARS}
          disabled={disabled}
          aria-describedby="composer-note"
          className="max-h-32 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm leading-relaxed text-slate-800 placeholder:text-slate-400 focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Send question"
          className="mb-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-groww-green text-white shadow-[0_2px_8px_rgba(0,179,134,0.25)] transition hover:bg-groww-green-dark hover:shadow-[0_4px_12px_rgba(0,179,134,0.3)] focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40 disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
        >
          <Send className="h-4 w-4" aria-hidden="true" />
        </button>
      </form>

      <div
        id="composer-note"
        className="mt-2 flex items-center justify-between gap-3 px-1 text-[10px] text-slate-400"
      >
        <span className="truncate">
          Facts-only. No investment advice.{" "}
          <span className="hidden text-slate-300 sm:inline">·</span>{" "}
          <span className="hidden sm:inline">Enter to send, Shift+Enter for a new line</span>
        </span>
        <span className={remaining < 100 ? "font-semibold text-amber-600" : ""}>
          {value.length}/{MAX_CHARS}
        </span>
      </div>
    </div>
  );
}
