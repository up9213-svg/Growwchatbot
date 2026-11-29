import { ShieldCheck, Sprout } from "lucide-react";

import { formatSourceDate } from "../lib/format";

type Props = {
  sourcesUpdated?: string | null;
};

export function Header({ sourcesUpdated }: Props) {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur">
      <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-2.5">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-groww-green text-white shadow-sm">
            <Sprout className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold tracking-tight text-groww-ink">
                Groww MF FAQ (Demo)
              </span>
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700 ring-1 ring-emerald-600/15">
                Facts-only
              </span>
            </div>
            <p className="text-[11px] text-slate-500">
              HDFC Mutual Fund · Public Groww pages
              {sourcesUpdated ? ` · Sources updated ${formatSourceDate(sourcesUpdated)}` : ""}
            </p>
          </div>
        </div>

        <div className="hidden items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600 sm:flex">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          No investment advice
        </div>
      </div>
    </header>
  );
}
