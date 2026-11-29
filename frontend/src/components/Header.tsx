import { RotateCcw, ShieldCheck, Sprout } from "lucide-react";

import { formatSourceDate } from "../lib/format";

type Props = {
  sourcesUpdated?: string | null;
  hasMessages: boolean;
  onReset: () => void;
};

export function Header({ sourcesUpdated, hasMessages, onReset }: Props) {
  return (
    <header className="sticky top-0 z-20 border-b border-white/70 bg-white/80 shadow-[0_1px_0_rgba(14,42,34,0.03)] backdrop-blur-xl">
      <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3 sm:px-6">
        <div className="relative grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-groww-green to-emerald-600 text-white shadow-card">
          <Sprout className="h-5 w-5" aria-hidden="true" />
          <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-white ring-2 ring-groww-green" />
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="truncate text-sm font-semibold tracking-tight text-groww-ink">
              Groww MF FAQ
              <span className="ml-1.5 font-normal text-slate-400">Demo</span>
            </span>
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700 ring-1 ring-emerald-600/15">
              Facts-only
            </span>
          </div>
          <p className="mt-0.5 truncate text-[11px] text-slate-500">
            HDFC Mutual Fund · 5 public Groww pages
            {sourcesUpdated ? ` · Updated ${formatSourceDate(sourcesUpdated)}` : ""}
          </p>
        </div>

        <div className="hidden items-center gap-1.5 rounded-full border border-slate-200 bg-white/90 px-3 py-1.5 text-xs font-medium text-slate-600 sm:flex">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          No investment advice
        </div>

        {hasMessages && (
          <button
            type="button"
            onClick={onReset}
            aria-label="Start a new chat"
            title="Start a new chat"
            className="grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-slate-200 bg-white/90 text-slate-500 transition hover:border-emerald-300 hover:text-groww-green focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>
    </header>
  );
}
