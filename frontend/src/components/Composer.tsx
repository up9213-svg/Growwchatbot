import { Send } from "lucide-react";
import type { FormEvent, KeyboardEvent } from "react";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  disabled?: boolean;
};

export function Composer({ value, onChange, onSend, disabled = false }: Props) {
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

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-2 pt-3 sm:px-6">
      <form
        onSubmit={submit}
        className="flex items-end gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-soft transition focus-within:border-emerald-300 focus-within:ring-2 focus-within:ring-groww-green/15"
      >
        <label htmlFor="question" className="sr-only">
          Ask a factual question about HDFC Mutual Fund schemes
        </label>
        <textarea
          id="question"
          rows={1}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a factual question…"
          maxLength={1000}
          disabled={disabled}
          aria-describedby="composer-note"
          className="max-h-32 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Send question"
          className="mb-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-groww-green text-white transition hover:bg-groww-green-dark focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Send className="h-4 w-4" aria-hidden="true" />
        </button>
      </form>

      <div
        id="composer-note"
        className="mt-2 flex items-center justify-between px-1 text-[10px] text-slate-400"
      >
        <span>Facts-only. No investment advice.</span>
        <span>{value.length}/1000</span>
      </div>
    </div>
  );
}
